"""Stop with the command to run when the installed protobufs are not the ones in protobufs/."""

import json
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


def _check_protobufs():
    pin_file = Path(__file__).parent.parent / "protobufs" / "pin.json"
    needed = json.loads(pin_file.read_text(encoding="utf-8"))["tag"].removeprefix("v")
    try:
        installed = version("meshview-protobufs")
    except PackageNotFoundError:
        installed = None
    if installed != needed:
        raise SystemExit(
            f"Meshview needs the Meshtastic protobufs {needed}. Run this in the Meshview folder, "
            "then start again: ./env/bin/pip install -r requirements.txt"
        )


_check_protobufs()
