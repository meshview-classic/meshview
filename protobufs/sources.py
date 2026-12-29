"""Download, check and generate the Meshtastic protobufs that pin.json names.

setup.py uses this while pip builds the package, and scripts/update_meshtastic_protobufs.py to
write pin.json. Only the standard library is sure to be there.
"""

import hashlib
import http.client
import io
import json
import os
import re
import ssl
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
import zlib
from pathlib import Path

PIN_FILE = Path(__file__).resolve().parent / "pin.json"
WANTED = re.compile(r"nanopb\.proto|meshtastic/[^/\\]+\.proto")


def read_pin() -> dict:
    """Return the tag, the commit and the checksum of the .proto files to install."""
    return json.loads(PIN_FILE.read_text(encoding="utf-8"))


def tls_context() -> ssl.SSLContext:
    """Trust what the system trusts, and what pip was told to trust."""
    context = ssl.create_default_context()
    # Python from python.org has no certificates on macOS
    try:
        import certifi
    except ImportError:
        pass
    else:
        context.load_verify_locations(certifi.where())
    # A proxy with a certificate of its own: whoever set this for pip needs it here too. Like pip,
    # use only the first one that is set.
    for variable in ("PIP_CERT", "REQUESTS_CA_BUNDLE"):
        if path := os.environ.get(variable):
            try:
                if os.path.isdir(path):
                    context.load_verify_locations(capath=path)
                else:
                    context.load_verify_locations(path)
            except OSError as error:
                raise SystemExit(
                    f"Could not read the certificates in {path}, which the variable {variable} "
                    f"names ({error})."
                ) from None
            break
    return context


def download(commit: str) -> dict[str, bytes]:
    """Return the .proto files of a commit by their path. Nothing is unpacked to disk."""
    url = f"https://github.com/meshtastic/protobufs/archive/{commit}.tar.gz"
    files = {}
    try:
        with urllib.request.urlopen(url, timeout=60, context=tls_context()) as response:
            archive_bytes = io.BytesIO(response.read())
        with tarfile.open(fileobj=archive_bytes, mode="r:gz") as archive:
            for member in archive:
                name = member.name.partition("/")[2]
                if member.isfile() and WANTED.fullmatch(name):
                    files[name] = archive.extractfile(member).read()
    except (OSError, EOFError, http.client.HTTPException, tarfile.TarError, zlib.error) as error:
        cause = error.reason if isinstance(error, urllib.error.URLError) else error
        if isinstance(cause, ssl.SSLCertVerificationError):
            # pip can know the certificate from its own settings or the macOS keychain
            advice = (
                "If a proxy has a certificate of its own, set the variable PIP_CERT to its file, "
                "also when pip itself works without it. See docs/Updating-Protobufs.md."
            )
        else:
            advice = "Installing Meshview needs access to github.com and codeload.github.com."
        raise SystemExit(f"Could not download {url} ({error}). {advice}") from None
    return files


def digest(files: dict[str, bytes]) -> str:
    """Return a checksum of the names and contents.

    Not of the archive: GitHub does not promise that its bytes stay the same.
    """
    total = hashlib.sha256()
    for name, content in sorted(files.items()):
        total.update(name.encode() + b"\0" + hashlib.sha256(content).digest())
    return total.hexdigest()


def check(files: dict[str, bytes], pin: dict) -> None:
    """Stop if the files are not the pinned ones."""
    found = digest(files)
    if found != pin["sha256"]:
        raise SystemExit(
            f"The Meshtastic protobufs {pin['tag']} are not the expected ones, so they are not "
            f"installed. Expected checksum: {pin['sha256']}, found: {found}"
        )


def generate(files: dict[str, bytes], out: Path) -> None:
    """Write the Python package meshtastic.protobuf to a folder."""
    package = "meshtastic/protobuf"
    (out / package).mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="meshview-protobufs-") as staged:
        (Path(staged) / package).mkdir(parents=True)
        protos = []
        for name, content in sorted(files.items()):
            proto = f"{package}/{name.rpartition('/')[2]}"
            if name != "nanopb.proto":
                content = _move_to_our_package(content.decode("utf-8")).encode("utf-8")
            (Path(staged) / proto).write_bytes(content)
            protos.append(proto)

        command = [
            sys.executable,
            "-m",
            "grpc_tools.protoc",
            f"-I{staged}",
            f"--python_out={out}",
            f"--pyi_out={out}",
            *protos,
        ]
        code = subprocess.run(command).returncode
        if code != 0:
            raise SystemExit(
                f"Could not generate the Meshtastic protobufs: protoc ended with exit code {code}. "
                "Its own message is above."
            )

    # Without these, a meshtastic folder left behind in the Meshview folder could come first
    for folder in (out / "meshtastic", out / package):
        (folder / "__init__.py").touch()


def _move_to_our_package(text: str) -> str:
    """Upstream uses the package meshtastic, Meshview meshtastic.protobuf."""
    text = text.replace('import "meshtastic/', 'import "meshtastic/protobuf/')
    text = text.replace('import "nanopb.proto"', 'import "meshtastic/protobuf/nanopb.proto"')
    text = text.replace("package meshtastic;", "package meshtastic.protobuf;")
    # Custom options are qualified with the upstream package name too.
    text = text.replace("(meshtastic.", "(meshtastic.protobuf.")
    # A leading dot makes a name absolute.
    return text.replace(" .meshtastic.", " .meshtastic.protobuf.")
