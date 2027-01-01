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
backups_to_keep = 14
backup_hour = 2
backup_minute = 00
```

The backups are stored next to the database, in the same volume. To copy them out:

```bash
docker cp meshview:/var/lib/meshview/backups .
```

A backup needs free space for one uncompressed copy of the database while it runs.

`backup` in `/health` shows whether the last one worked. `warning` is `true` there if it failed, or if the last good backup is
more than 2 days old, and `last_good_at` says when that was. The log says the same. A failed backup does not make
`/health` answer with an error, so a tool that watches Meshview for you has to look at `backup.warning`.

Check `backup_dir` if your `config.ini` is from Meshview Classic 1.2.0 or older: it was `./backups`, a folder inside
the container. Backups there are lost when the container is recreated, or cannot be written at all.
[Copy them out](#updating) before you update.

This backup, and the next two sections, are for SQLite. For PostgreSQL, use its own tools, such as `pg_dump`.

### How many backups are kept

With `backups_to_keep = 14`, Meshview keeps its newest 14 daily backups. It deletes older ones directly after a new backup has
worked, never after a failed one. Without this line, or if it is empty or not a whole number from 1 up, Meshview keeps all backups. A
`config.ini` from Meshview Classic 1.2.1 or older does not have the line.

- **Backups made by hand** with the commands below do not count, and Meshview never deletes them. Delete them yourself when you
  no longer need them.
- **Two Meshviews** whose databases have the same file name need a `backup_dir` each. In a shared one, they would delete each
  other's backups.
- **Incomplete backups** that a failed run of 1.2.0 or older left do not count and stay too. The log names them, so that you can
  delete them.
- **Backups that Meshview cannot read,** for example because of their permissions, do not count and stay too. The log names them.
- **To keep a daily backup for good,** rename it or move it to another folder.
- The disk needs room for one more backup than you keep, and for the uncompressed copy.

### Making a backup by hand

This stops Meshview, writes a backup next to the daily ones, and starts Meshview again:

```bash
docker stop meshview
docker run --rm --volumes-from meshview --entrypoint bash ghcr.io/meshview-classic/meshview:latest -c '
  set -e
  cd /var/lib/meshview
  test -f packets.db || { echo "There is no packets.db here. No backup was made."; exit 1; }
  mkdir -p backups
  /opt/venv/bin/python -m sqlite3 packets.db "PRAGMA wal_checkpoint(TRUNCATE)"
  gzip -c packets.db > unfinished.gz || { rm unfinished.gz; exit 1; }
  mv unfinished.gz backups/packets_backup_$(date +%Y%m%d_%H%M%S).db.gz
  ls -lh backups'
docker start meshview
```

The newest data can be in a second file, `packets.db-wal`. The line with `wal_checkpoint` moves it into `packets.db`. If you
copy the files yourself instead, stop Meshview first, and always keep `packets.db` and `packets.db-wal` together.

### Restoring a backup

This restores the newest backup in `/var/lib/meshview/backups`. Your current database is not deleted: it is moved to a
folder `old-...` next to it.

```bash
docker stop meshview
docker run --rm --volumes-from meshview --entrypoint bash ghcr.io/meshview-classic/meshview:latest -c '
  set -e
  cd /var/lib/meshview
  backup=$(ls -t backups/packets_backup_*.db.gz | head -n 1)
  old=old-$(date +%Y%m%d-%H%M%S)
  gunzip -c "$backup" > restored.db || { rm restored.db; exit 1; }
  mkdir "$old"
  for file in packets.db packets.db-wal packets.db-shm; do
    if [ -e "$file" ]; then mv "$file" "$old"; fi
  done
  mv restored.db packets.db
  echo "Restored $backup. The old database is in $old."'
docker start meshview
```

- **If it does not say "Restored",** nothing was changed, and Meshview starts with the database it had.
- **Another backup:** write its name in the block above, such as
  `backup=backups/packets_backup_20261229_020000.db.gz` instead of `backup=$(...)`. This lists them all:

  ```bash
  docker run --rm --volumes-from meshview --entrypoint ls ghcr.io/meshview-classic/meshview:latest -l /var/lib/meshview/backups
  ```

- **A backup outside the container:** copy it in first, and write
  `backup=packets_backup_20261229_020000.db.gz` in the block above.

  ```bash
  docker cp packets_backup_20261229_020000.db.gz meshview:/var/lib/meshview/
  ```

- **Going back to an older version:** write the name of a backup from before the update in the block, and leave out its last line,
  `docker start meshview`. The new version would upgrade the restored database again. Start a container with the older image
  and the same volumes instead. In a manual installation, check out the older version before you start Meshview.

- **Do not put `packets.db` itself back with `docker cp`.** It would belong to root, and Meshview could not write to it.
- **Never leave the old `packets.db-wal` and `packets.db-shm` beside a restored database.** They could be applied to it and
  damage it.
- Meshview upgrades a backup of an older version when it starts. Backups made by 1.2.0 or older can lack the newest data.

### Manual installations

The same works without Docker, if `packets.db` and `backups` are in your Meshview folder. Otherwise, change the paths. Stop
Meshview first, run the commands in that folder as the user Meshview runs as, and start it again afterwards.

Make a backup:

```bash
bash -c '
  set -e
  test -f packets.db || { echo "There is no packets.db here. No backup was made."; exit 1; }
  mkdir -p backups
  ./env/bin/python -m sqlite3 packets.db "PRAGMA wal_checkpoint(TRUNCATE)"
  gzip -c packets.db > unfinished.gz || { rm unfinished.gz; exit 1; }
  mv unfinished.gz backups/packets_backup_$(date +%Y%m%d_%H%M%S).db.gz
  ls -lh backups'
```

Restore the newest backup:

```bash
bash -c '
  set -e
  backup=$(ls -t backups/packets_backup_*.db.gz | head -n 1)
  old=old-$(date +%Y%m%d-%H%M%S)
  gunzip -c "$backup" > restored.db || { rm restored.db; exit 1; }
  mkdir "$old"
  for file in packets.db packets.db-wal packets.db-shm; do
    if [ -e "$file" ]; then mv "$file" "$old"; fi
  done
  mv restored.db packets.db
  echo "Restored $backup. The old database is in $old."'
```

## Available Tags

| Tag | Description |
|-----|-------------|
| `latest` | Latest release |
| `1.3.0` | A specific release |
| `1.3`, `1` | Latest release of that version series |
| `main` | Latest build from the main branch, may be unreleased |

## Updating

[Back up your database](#making-a-backup-by-hand) first. If the update goes wrong, you can [restore it](#restoring-a-backup).

If `backup_dir` in your `config.ini` is `./backups`, your daily backups are inside the container, and the next step
deletes them. Copy them out, then change the setting to `/var/lib/meshview/backups`:

```bash
docker cp meshview:/app/backups .
```

Then pull the latest image and recreate the container. `docker restart` alone keeps running the old image.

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
[go back to 1.2.1](CHANGELOG.md#going-back-to-121-120-or-110):

```bash
docker stop meshview
docker run --rm --volumes-from meshview --entrypoint /opt/venv/bin/alembic \
  ghcr.io/meshview-classic/meshview:1.3.0 downgrade c5e8a1f3d720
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
