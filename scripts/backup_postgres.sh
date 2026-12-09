#!/bin/zsh
set -euo pipefail

root="${0:A:h:h}"
"$root/scripts/rotate_local_logs.sh"
backup_dir="$root/data/backups/postgres"
mkdir -p "$backup_dir"
chmod 700 "$backup_dir"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
target="$backup_dir/market-live-$stamp.dump"
partial="$target.partial"
trap 'rm -f "$partial"' EXIT INT TERM
PGHOST="$root/data/pg-socket" "$root/data/pg-runtime/bin/pg_dump" -Fc -f "$partial" market_live
"$root/data/pg-runtime/bin/pg_restore" -l "$partial" > /dev/null
chmod 600 "$partial"
mv "$partial" "$target"
find "$backup_dir" -name 'market-live-*.dump' -type f -size 0 -delete
find "$backup_dir" -name 'market-live-*.dump' -type f -mtime +14 -delete
print -- "$target"
