# Running Meshview Classic with Docker

Meshview Classic container images are built automatically and published to GitHub Container Registry.

## Quick Start

1. Start Meshview. Docker creates the three volumes and puts the default configuration in the first:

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

2. Open http://localhost:8081. It shows the San Francisco Bay Area until you change the configuration.

3. Copy the configuration out, edit it, and put it back:

   ```bash
   docker cp meshview:/etc/meshview/config.ini config.ini
   nano config.ini
   docker cp config.ini meshview:/etc/meshview/config.ini
   docker restart meshview
   ```

Keep `--restart unless-stopped`: when something goes wrong Meshview stops, and Docker starts it again.

## Volumes

| Path in the container | What it holds | Without a volume |
|--------|---------|----------|
| `/etc/meshview` | `config.ini` | The default configuration is used |
| `/var/lib/meshview` | The SQLite database and its backups | You lose the data when the container is removed |
| `/var/log/meshview` | The cleanup log | You lose the log when the container is removed |

### Using your own folders

You can use folders instead of volumes, but you have to prepare them. An empty folder hides the
default `config.ini`, and the container runs as user 10001, which must be able to write to the data
and logs:

```bash
mkdir -p meshview/{config,data,logs}
docker run --rm --entrypoint cat ghcr.io/meshview-classic/meshview:latest \
  /etc/meshview/config.ini > meshview/config/config.ini
sudo chown 10001 meshview/data meshview/logs
```

Then edit `meshview/config/config.ini`, and use these options in place of the three volumes:

```bash
  -v "$(pwd)/meshview/config:/etc/meshview" \
  -v "$(pwd)/meshview/data:/var/lib/meshview" \
  -v "$(pwd)/meshview/logs:/var/log/meshview" \
```

## Docker Compose

Create a `docker-compose.yml`:

```yaml
services:
  meshview:
    image: ghcr.io/meshview-classic/meshview:latest
    container_name: meshview
    restart: unless-stopped
    ports:
      - "8081:8081"
    volumes:
      - config:/etc/meshview
      - data:/var/lib/meshview
      - logs:/var/log/meshview
    environment:
      - TZ=America/Los_Angeles  # Set your timezone

volumes:
  config:
  data:
  logs:
```

Start it with this, then edit the configuration as in step 3 above:

```bash
docker compose up -d
```

## Configuration

### Minimum Configuration

Edit your `config.ini` to configure MQTT connection:

```ini
[mqtt]
server = mqtt.meshtastic.org
topics = ["msh/US/#"]
port = 1883
username = meshdev
password = large4cats

[database]
# SQLAlchemy async connection string.
# Examples:
#   sqlite+aiosqlite:///var/lib/meshview/packets.db
#   postgresql+asyncpg://user:pass@host:5432/meshview
connection_string = sqlite+aiosqlite:////var/lib/meshview/packets.db
```

### Database Backups

To enable automatic daily backups inside the container:

```ini
[cleanup]
backup_enabled = True
backup_dir = /var/lib/meshview/backups
backup_hour = 2
backup_minute = 00
```

The backups are stored next to the database, in the same volume. To copy them out:

```bash
docker cp meshview:/var/lib/meshview/backups .
```

## Available Tags

| Tag | Description |
|-----|-------------|
| `latest` | Latest release |
| `1.2.0` | A specific release |
| `1.2`, `1` | Latest release of that version series |
| `main` | Latest build from the main branch, may be unreleased |

## Updating

Back up your database first. Then pull the latest image and recreate the container.
`docker restart` alone keeps running the old image.

```bash
docker pull ghcr.io/meshview-classic/meshview:latest
docker stop meshview
docker rm meshview
```

Start it again with the same `docker run` command you used before. Your configuration and
database are kept only if they are in mounted volumes.

Coming from the original Meshview image? See the
[upgrade steps](CHANGELOG.md#upgrading-to-meshview-classic-100).

Or with docker-compose:

```bash
docker compose pull
docker compose up -d
```

## Running Alembic

Meshview updates its database by itself at the start. You need `alembic` only to look at the version of
the database, or to undo changes before you go back to an older release. This shows the version:

```bash
docker exec meshview /opt/venv/bin/alembic current
```

Stop Meshview before you change the database, and run the command in a container of its own with the same
volumes. Use the image your container has now, not the older one. For example, this is how you
[go back to 1.1.0](CHANGELOG.md#going-back-to-110):

```bash
docker stop meshview
docker run --rm --volumes-from meshview --entrypoint /opt/venv/bin/alembic \
  ghcr.io/meshview-classic/meshview:1.2.1 downgrade 44612e74a798
```

`alembic` finds the database through the configuration file in the variable `MESHVIEW_CONFIG`, which the
image sets to `/etc/meshview/config.ini`. If your container starts with another `--config` path, add
`-e MESHVIEW_CONFIG=PATH` after `docker exec` or `docker run`.

`--volumes-from` shares the volumes, but not the network. If Meshview reaches PostgreSQL by a container name, add
`--network NAME` after `docker run`, with the name of the network they share. `docker network ls` lists them.

## Logs

View container logs:

```bash
docker logs meshview

# Follow logs
docker logs -f meshview

# Last 100 lines
docker logs --tail 100 meshview
```

## Troubleshooting

### Container won't start

Check logs:
```bash
docker logs meshview
```

### Database permission issues

If you use your own folders, the container's user must be able to write to them:
```bash
sudo chown -R 10001 meshview/data meshview/logs
```

### Can't connect to MQTT

1. Check your MQTT configuration in `config.ini`
2. Look for connection errors in the log:
   ```bash
   docker logs meshview 2>&1 | grep MQTT
   ```

### Port already in use

Change the host port (left side):
```bash
-p 8082:8081
```

Then access at: http://localhost:8082

## Building Your Own Image

If you want to build from source:

```bash
git clone https://github.com/meshview-classic/meshview.git
cd meshview
docker build -f Containerfile -t meshview:local .
```

To have `/version` and `/health` report the git revision instead of `unknown`, pass it to the build:

```bash
docker build -f Containerfile --build-arg GIT_REVISION="$(git rev-parse HEAD)" -t meshview:local .
```

## Security Notes

- The container runs as a non-root user (`app`, UID 10001)
- No privileged access required
- Only port 8081 is exposed
- All data is stored in the volumes

## Support

- GitHub Issues: https://github.com/meshview-classic/meshview/issues
- Documentation: https://github.com/meshview-classic/meshview
