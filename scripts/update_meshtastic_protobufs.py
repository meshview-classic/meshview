#!/usr/bin/env python3
"""Pin the Meshtastic protobufs of a release. See docs/Updating-Protobufs.md."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "protobufs"))
import sources  # noqa: E402

REPO = "https://github.com/meshtastic/protobufs.git"


def release_tag(value):
    if not re.fullmatch(r"v\d+\.\d+\.\d+", value):
        raise argparse.ArgumentTypeError("use a release tag, such as v2.8.4")
    return value


def find_commit(tag):
    """Return the commit of a tag, or None if there is no such tag."""
    ref = f"refs/tags/{tag}"
    # An annotated tag has an ID of its own. The commit is then on the line that ends with ^{}.
    output = subprocess.check_output(["git", "ls-remote", REPO, ref, f"{ref}^{{}}"], text=True)
    commits = {name: commit for commit, name in (line.split() for line in output.splitlines())}
    return commits.get(f"{ref}^{{}}", commits.get(ref))


def main():
    parser = argparse.ArgumentParser(description="Pin the Meshtastic protobufs of a release")
    parser.add_argument("--ref", required=True, type=release_tag, metavar="TAG", help="vX.Y.Z")
    parser.add_argument(
        "--check",
        action="store_true",
        help="only say whether this release is the pinned one: exit code 0 if it is, 1 if not",
    )
    args = parser.parse_args()

    try:
        commit = find_commit(args.ref)
    except subprocess.CalledProcessError:
        return "Could not read the tags of meshtastic/protobufs, see the message of git above."
    if commit is None:
        return f"meshtastic/protobufs has no tag {args.ref}."

    if args.check:
        pin = sources.read_pin()
        if pin["commit"] == commit:
            print(f"Up to date: {args.ref} ({commit})")
            return 0
        print(f"Pinned: {pin['tag']} ({pin['commit']}). {args.ref} is {commit}")
        return 1

    files = sources.download(commit)
    if "meshtastic/mesh.proto" not in files:
        return f"{args.ref} has no meshtastic/mesh.proto. Were the files moved?"
    pin = {"tag": args.ref, "commit": commit, "sha256": sources.digest(files)}
    sources.PIN_FILE.write_text(json.dumps(pin, indent=2) + "\n", encoding="utf-8")
    print(f"Pinned {args.ref} ({commit}), {len(files)} files.")
    print("Now run: ./env/bin/pip install -r requirements.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
