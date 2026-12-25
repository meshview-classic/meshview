# Database cleanup from your own scripts

Meshview can delete old data by itself: set `enabled = True` under `[cleanup]` in `config.ini`. That
is the easiest way, and it loses no packets. Use the scripts below only if you want to run the
cleanup yourself. They delete data older than 14 days.

## SQLite

This example is for Ubuntu and similar systems. It stops Meshview while it runs.

- Create and save bash script below. (Modify /path/to/file/ to the correct path)
- Name it cleanup.sh
- Make it executable.
```bash
#!/bin/bash

DB_FILE="/path/to/file/packets.db"

# Stop Meshview. With two separate services: meshview-db and meshview-web
sudo systemctl stop meshview

sleep 5
echo "Run cleanup..."
# Run cleanup queries
sqlite3 "$DB_FILE" <<EOF 
DELETE FROM packet
WHERE import_time_us IS NOT NULL
  AND import_time_us < (strftime('%s','now','-14 days') * 1000000);
SELECT 'packet deleted: ' || changes();
DELETE FROM packet_seen
WHERE import_time_us IS NOT NULL
  AND import_time_us < (strftime('%s','now','-14 days') * 1000000);
SELECT 'packet_seen deleted: ' || changes();
DELETE FROM traceroute
WHERE import_time_us IS NOT NULL
  AND import_time_us < (strftime('%s','now','-14 days') * 1000000);
SELECT 'traceroute deleted: ' || changes();
DELETE FROM node
WHERE last_seen_us IS NULL
   OR last_seen_us < (strftime('%s','now','-14 days') * 1000000);
SELECT 'node deleted: ' || changes();
VACUUM;
EOF

# Start Meshview
sudo systemctl start meshview

echo "Database cleanup completed on $(date)"

```

## PostgreSQL

Adjust the credentials and the database name.

```bash
#!/bin/bash
set -euo pipefail

DB="postgresql://meshview@localhost:5432/meshview"
RETENTION_DAYS=14
BATCH_SIZE=100

PSQL="/usr/bin/psql"

echo "[$(date)] Starting batched cleanup..."

while true; do
  DELETED=$(
    $PSQL "$DB" -At -v ON_ERROR_STOP=1 <<EOF
WITH cutoff AS (
  SELECT (EXTRACT(EPOCH FROM (NOW() - INTERVAL '${RETENTION_DAYS} days')) * 1000000)::bigint AS ts
),
old_packets AS (
  SELECT id
  FROM packet, cutoff
  WHERE import_time_us IS NOT NULL
    AND import_time_us < cutoff.ts
  ORDER BY id
  LIMIT ${BATCH_SIZE}
),
ps_del AS (
  DELETE FROM packet_seen
  WHERE packet_id IN (SELECT id FROM old_packets)
  RETURNING 1
),
tr_del AS (
  DELETE FROM traceroute
  WHERE packet_id IN (SELECT id FROM old_packets)
  RETURNING 1
),
p_del AS (
  DELETE FROM packet
  WHERE id IN (SELECT id FROM old_packets)
  RETURNING 1
)
SELECT COUNT(*) FROM p_del;
EOF
  )

  if [[ "$DELETED" -eq 0 ]]; then
    break
  fi
  
  sleep 0.1
done

echo "[$(date)] Packet cleanup complete"

echo "[$(date)] Cleaning old nodes..."

$PSQL "$DB" -v ON_ERROR_STOP=1 <<EOF
DELETE FROM node
WHERE last_seen_us IS NOT NULL
  AND last_seen_us < (
    EXTRACT(EPOCH FROM (NOW() - INTERVAL '${RETENTION_DAYS} days')) * 1000000
  );
EOF

echo "[$(date)] Node cleanup complete"

$PSQL "$DB" -c "VACUUM (ANALYZE) packet_seen;"
$PSQL "$DB" -c "VACUUM (ANALYZE) traceroute;"
$PSQL "$DB" -c "VACUUM (ANALYZE) packet;"
$PSQL "$DB" -c "VACUUM (ANALYZE) node;"

echo "[$(date)] Cleanup finished"
```

## Scheduling the script

- Schedule running the script on a regular basis. 
- In this example it runs every night at 2:00am.

Open scheduler:
```bash
sudo crontab -e
```
Add schedule to the bottom of the file (modify /path/to/file/ to the correct path):
```bash
0 2 * * * /path/to/file/cleanup.sh >> /path/to/file/cleanup.log 2>&1
```

Check the log file to see it the script run at the specific time.
