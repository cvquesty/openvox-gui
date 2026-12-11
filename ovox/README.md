# ovox

`ovox` is the command-line client for OpenVox GUI. It calls the same API as the website.

The full command reference is [docs/CLI.md](../docs/CLI.md). If this file and that page ever disagree, trust `docs/CLI.md` and `ovox --help`.

`install.sh` installs the program at `/opt/openvox-gui/venv/bin/ovox` and links it as `/usr/local/bin/ovox`. The version matches the GUI (`VERSION` at the root of this repository).

There is no `ovox tui` command. `pip install -e '.[tui]'` only installs the Textual library.
