# Meshview Classic

![Start Page](screenshots/animated.gif)

Meshview shows what happens on a [Meshtastic](https://meshtastic.org) mesh network, in real time. It
listens to an MQTT broker, stores the packets, and serves a website with messages, node positions,
and telemetry.

Meshview Classic keeps the Meshview 3.x interface and adds selected fixes from later versions.
It is based on [Meshview](https://github.com/pablorevilla-meshtastic/meshview) 3.0.9.1 by
[Pablo Revilla](https://github.com/pablorevilla-meshtastic) and its contributors.

**[Install](#installing)** | **[Configure](#configuration)** | **[Update](#updating)** |
**[What's new](CHANGELOG.md)** | **[Docker guide](README-Docker.md)** | **[Contribute](CONTRIBUTING.md)**

## Features

- **Live data:** text messages, positions, and node information as they arrive.
- **Interactive map:** where the active nodes are, and the paths packets take.
- **Mesh graphs:** how the nodes are connected.
- **Packet analysis:** the contents and route of every packet.
- **Statistics:** message volumes, the busiest nodes, and how well a node is heard.

## Installing

### Docker (recommended)

```bash
docker run -d \
  --name meshview \
  --restart unless-stopped \
  -p 8081:8081 \
  -v meshview-config:/etc/meshview \
  -v meshview-data:/var/lib/meshview \
  -v meshview-logs:/var/log/meshview \
  ghcr.io/meshview-classic/meshview:latest
```

Then open http://localhost:8081. The [Docker guide](README-Docker.md) shows how to change the
configuration, use Docker Compose, and make backups.

### Manual installation

You need Python 3.13 or newer. Graphviz is needed to draw the traceroute graphs.

1. Get the code:

   ```bash
   git clone https://github.com/meshview-classic/meshview.git
   cd meshview
   ```

2. Create a virtual environment and install the packages:

   ```bash
   python3.13 -m venv env
   ./env/bin/pip install -r requirements.txt
   ```

3. Install Graphviz, with `sudo apt-get install graphviz` on Debian and Ubuntu, or
   `brew install graphviz` on macOS.

4. Create your configuration and [edit it](#configuration):

   ```bash
   cp sample.config.ini config.ini
   ```

5. Start Meshview, then open http://localhost:8081:

   ```bash
   ./env/bin/python mvrun.py
   ```

To work on the code, use `./setup-dev.sh` instead of steps 2 to 4. It needs
[uv](https://docs.astral.sh/uv/) and also installs the development tools. See
[Contributing](CONTRIBUTING.md).

## Configuration

All settings are in `config.ini`. [sample.config.ini](sample.config.ini) lists and explains every one.
Restart Meshview after a change. These are the ones to look at first:

| Section | Setting | What it does |
|---|---|---|
| `[mqtt]` | `server`, `port`, `username`, `password` | The MQTT broker to listen to |
| `[mqtt]` | `topics` | The topics to subscribe to, for example `["msh/US/bayarea/#"]` |
| `[mqtt]` | `secondary_keys` | Extra keys to decrypt packets with |
| `[site]` | `title`, `message` | The name and text at the top of every page |
| `[site]` | `language` | `en`, `es` or `ru` |
| `[site]` | `map_top_left_lat` and the three after it | The area the map shows first |
| `[server]` | `bind`, `port` | The address and port of the website. On macOS, use `bind = 127.0.0.1` |
| `[cleanup]` | `enabled`, `days_to_keep` | [Delete old data](#deleting-old-data) every day |
| `[cleanup]` | `backup_enabled`, `backup_dir` | Back up the database every day |
| `[cleanup]` | `backups_to_keep` | [How many daily backups to keep](README-Docker.md#how-many-backups-are-kept). Empty keeps all |

### Using PostgreSQL

Meshview uses SQLite unless you change it. For PostgreSQL, create a user and a database:

```sql
CREATE USER meshview WITH PASSWORD 'change_me';
CREATE DATABASE meshview OWNER meshview;
```

Then set the connection in `config.ini`:

```ini
[database]
connection_string = postgresql+asyncpg://meshview:change_me@localhost:5432/meshview
```

Encode special characters in the password: write `%40` for `@`, `%3A` for `:` and `%2F` for `/`.

### Deleting old data

The database grows until you turn on the daily cleanup. It keeps the last 14 days here:

```ini
[cleanup]
enabled = True
days_to_keep = 14
hour = 2
minute = 00
```

To run the cleanup from your own scripts instead, see [Database cleanup](docs/Database-Cleanup.md).

## Running

Meshview has two processes. `startdb.py` collects packets and writes the database, and `main.py`
serves the website. `mvrun.py` runs both. If either one stops, it stops the other too and exits with
code 1, so that Docker or systemd can restart both.

| Option of `mvrun.py` | What it does | Default |
|---|---|---|
| `--config` | The configuration file | The variable `MESHVIEW_CONFIG`, else `config.ini` |
| `--pid_dir` | The folder for the PID files | `.` |
| `--py_exec` | The Python to run the two processes with | The one running `mvrun.py` |

You can also start them separately. Both accept `--config`:

```bash
./env/bin/python startdb.py
./env/bin/python main.py
```

### Starting on boot with systemd

Create `/etc/systemd/system/meshview.service`. Change `User` and both paths to yours:

```ini
[Unit]
Description=Meshview Classic
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/path/to/meshview
ExecStart=/path/to/meshview/env/bin/python mvrun.py
Restart=always
RestartSec=5
User=yourusername

[Install]
WantedBy=multi-user.target
```

Then start it, now and on every boot:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now meshview
```

`systemctl status meshview` shows whether it runs, and `journalctl -u meshview -f` shows its log.

If you already have separate `meshview-db` and `meshview-web` services, they keep working.

## Updating

Back up your database first, and read [what changed](CHANGELOG.md). The Docker guide shows how to
[make a backup by hand](README-Docker.md#making-a-backup-by-hand) and how to
[restore one](README-Docker.md#restoring-a-backup), also for
[manual installations](README-Docker.md#manual-installations).

- **Docker:** see [Updating](README-Docker.md#updating) in the Docker guide.
- **Manual installation:** run these in your Meshview folder, then restart Meshview:

  ```bash
  git pull
  ./env/bin/pip install -r requirements.txt
  ```

Meshview upgrades the database by itself when it starts. Large databases can take a while.

Coming from the original Meshview? Follow
[these steps](CHANGELOG.md#upgrading-to-meshview-classic-100) instead.

## More documentation

- [Docker guide](README-Docker.md)
- [API](docs/API_Documentation.md)
- [Coverage prediction](docs/COVERAGE.md)
- [Technical documentation](docs/README.md), such as database migrations
- [Contributing](CONTRIBUTING.md)

Found a problem or have a question? [Open an issue](https://github.com/meshview-classic/meshview/issues).

Meshview Classic is licensed under the [GNU AGPL v3](COPYING).
