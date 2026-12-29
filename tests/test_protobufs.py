"""The package in protobufs/, which generates meshtastic.protobuf when pip installs it."""

import importlib.util
import io
import ssl
import subprocess
import sys
import tarfile
import types
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from importlib.metadata import version
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

ROOT = Path(__file__).parent.parent
FILES = {"nanopb.proto": b"a", "meshtastic/mesh.proto": b"b"}

spec = importlib.util.spec_from_file_location("sources", ROOT / "protobufs" / "sources.py")
sources = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sources)


def _archive(names):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as archive:
        for name in names:
            info = tarfile.TarInfo(name)
            info.size = len(name)
            archive.addfile(info, io.BytesIO(name.encode()))
    return data.getvalue()


def _certificate(path, name):
    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    return str(path)


def test_the_checksum_covers_names_and_contents():
    first = sources.digest(FILES)
    assert sources.digest(dict(reversed(FILES.items()))) == first
    assert sources.digest(FILES | {"nanopb.proto": b"x"}) != first
    assert sources.digest(FILES | {"meshtastic/new.proto": b""}) != first


def test_a_wrong_checksum_stops_the_install():
    pin = sources.read_pin()
    with pytest.raises(SystemExit) as error:
        sources.check(FILES, pin)
    for part in (pin["tag"], pin["sha256"], sources.digest(FILES)):
        assert part in str(error.value)


def test_the_right_checksum_passes():
    sources.check(FILES, sources.read_pin() | {"sha256": sources.digest(FILES)})


def test_only_proto_files_are_taken_from_the_download(monkeypatch):
    names = ["nanopb.proto", "meshtastic/a.proto", "tools/b.proto", "README.md", "../evil.proto"]
    data = _archive(f"root/{name}" for name in names)
    monkeypatch.setattr(urllib.request, "urlopen", lambda *args, **kwargs: io.BytesIO(data))
    files = sources.download("0" * 40)
    assert set(files) == {"nanopb.proto", "meshtastic/a.proto"}
    assert files["meshtastic/a.proto"] == b"root/meshtastic/a.proto"


@pytest.mark.parametrize("answer", ["no connection", "a login page"])
def test_a_failed_download_is_one_clear_line(monkeypatch, answer):
    def urlopen(*args, **kwargs):
        if answer == "no connection":
            raise urllib.error.URLError("Name or service not known")
        return io.BytesIO(b"<html>Log in first</html>")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(SystemExit) as error:
        sources.download("0" * 40)
    message = str(error.value)
    assert "https://github.com/meshtastic/protobufs" in message
    assert "needs access to github.com" in message
    assert "\n" not in message


def test_a_refused_certificate_names_the_setting(monkeypatch):
    """pip can know the certificate of a proxy from places that the download does not look in."""

    def urlopen(*args, **kwargs):
        raise urllib.error.URLError(ssl.SSLCertVerificationError(1, "certificate verify failed"))

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(SystemExit) as error:
        sources.download("0" * 40)
    message = str(error.value)
    assert "certificate verify failed" in message
    assert "PIP_CERT" in message and "docs/Updating-Protobufs.md" in message
    assert "needs access" not in message
    assert "\n" not in message


@pytest.mark.parametrize("variable", ["PIP_CERT", "REQUESTS_CA_BUNDLE"])
@pytest.mark.parametrize("content", [None, "not a certificate"])
def test_an_unreadable_certificate_file_is_named(monkeypatch, tmp_path, variable, content):
    path = tmp_path / "proxy.pem"
    if content is not None:
        path.write_text(content)
    monkeypatch.delenv("PIP_CERT", raising=False)
    monkeypatch.setenv(variable, str(path))
    with pytest.raises(SystemExit) as error:
        sources.download("0" * 40)
    message = str(error.value)
    assert variable in message and str(path) in message
    assert "github.com" not in message
    assert "\n" not in message


def test_a_failed_generation_is_one_clear_line(tmp_path):
    """These files are no valid protobufs. Without grpcio-tools, as in env/, it fails as well."""
    with pytest.raises(SystemExit, match="^Could not generate .*$"):
        sources.generate(FILES, tmp_path)


@pytest.mark.parametrize("variable", ["PIP_CERT", "REQUESTS_CA_BUNDLE"])
def test_the_download_trusts_the_certificates_of_certifi_and_of_a_proxy(
    monkeypatch, tmp_path, variable
):
    """Python on macOS can come without any certificates, and a company proxy has its own."""
    monkeypatch.delenv("PIP_CERT", raising=False)
    monkeypatch.setenv("SSL_CERT_FILE", _certificate(tmp_path / "system.pem", "system"))
    monkeypatch.setenv(variable, _certificate(tmp_path / "proxy.pem", "proxy"))
    certifi = types.SimpleNamespace(where=lambda: _certificate(tmp_path / "c.pem", "certifi"))
    monkeypatch.setitem(sys.modules, "certifi", certifi)

    context = sources.tls_context()

    names = {dict(part[0] for part in ca["subject"])["commonName"] for ca in context.get_ca_certs()}
    assert {"system", "proxy", "certifi"} <= names
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname


def test_the_installed_package_is_the_pinned_one():
    assert version("meshview-protobufs") == sources.read_pin()["tag"].removeprefix("v")


@pytest.mark.parametrize("installed", [None, "2.8.3"])
def test_an_old_or_missing_package_stops_with_the_command(installed):
    code = f"""
import importlib.metadata

def version(name):
    if {installed!r} is None:
        raise importlib.metadata.PackageNotFoundError(name)
    return {installed!r}

importlib.metadata.version = version
import meshview
"""
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60
    )
    stderr = result.stderr
    assert result.returncode == 1
    assert sources.read_pin()["tag"].removeprefix("v") in stderr
    assert "pip install -r requirements.txt" in stderr and "Traceback" not in stderr
