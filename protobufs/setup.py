import shutil
import sys
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

# pip does not put the folder of setup.py on the path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sources  # noqa: E402


class GenerateProtobufs(build_py):
    """Generate the modules instead of copying them from this folder, which has none."""

    def get_source_files(self):
        return []

    def run(self):
        # pip builds in this folder and leaves the result here. A module that a later version no
        # longer has would be installed again.
        out = Path(self.build_lib)
        if out.exists():
            shutil.rmtree(out)

        pin = sources.read_pin()
        files = sources.download(pin["commit"])
        sources.check(files, pin)
        sources.generate(files, out)


setup(
    version=sources.read_pin()["tag"].removeprefix("v"),
    packages=["meshtastic", "meshtastic.protobuf"],
    cmdclass={"build_py": GenerateProtobufs},
)
