# Updating the Meshtastic Protobufs

Meshview decodes packets with the [Meshtastic protobufs](https://github.com/meshtastic/protobufs). The
Python code for them is not in this repository. `requirements.txt` lists a small package of our own,
[protobufs/](../protobufs), and when pip installs it, it downloads the `.proto` files of one release,
checks them and generates `meshtastic.protobuf`.

`protobufs/pin.json` names that release: the tag, the commit, and a checksum of the names and contents
of the `.proto` files.

## Update to a new release

1. Choose a tag from the [list of tags](https://github.com/meshtastic/protobufs/tags) and pin it:

   ```bash
   ./env/bin/python scripts/update_meshtastic_protobufs.py --ref v2.8.4
   ```

   With `--check` it changes nothing. It only says whether this release is the pinned one.

2. Install it:

   ```bash
   ./env/bin/pip install -r requirements.txt
   ```

3. Run the tests:

   ```bash
   ./env/bin/python -m pytest
   ```

4. Look at what changed upstream. Give each new port in `portnums.proto` a name and a color in
   `meshview/static/portmaps.js`. To decode its packets as well, see "Processing New Packet Types" in
   [AGENTS.md](../AGENTS.md).
5. Add a line under "Unreleased" in the [changelog](../CHANGELOG.md). It must say that manual
   installations need `./env/bin/pip install -r requirements.txt` after `git pull`. Without it, Meshview
   stops at the start and names this command.
6. Commit `protobufs/pin.json` together with these changes.

## If the installation fails

- **"Could not download":** installing needs access to `github.com` and `codeload.github.com`, and to
  PyPI. Behind a proxy, set `HTTPS_PROXY`.
- **"certificate verify failed":** a proxy has a certificate of its own. Set `PIP_CERT` to its file. This
  is also needed when pip knows the certificate already, from `--cert`, `pip.conf` or the macOS keychain:
  pip does not pass those on. `REQUESTS_CA_BUNDLE` works too, if `PIP_CERT` is not set.
- **"are not the expected ones":** the files do not match the checksum in `pin.json`. Do not change the
  checksum by hand. Run the script again with the same tag, and find out why if `pin.json` changes.
- **It takes very long, or grpcio-tools does not build:** grpcio-tools generates the code. It has ready
  packages for Linux (x86, ARM 64 and ARMv7), macOS and Windows. On any other system, pip builds it from
  source, which takes long and needs a C++ compiler. pip uses it only during the installation and does not
  keep it in `env/`. Its version is in `protobufs/pyproject.toml`.
- **"Invalid requirement: './protobufs'":** run the command in the Meshview folder.
