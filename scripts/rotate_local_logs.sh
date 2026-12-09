#!/bin/zsh
set -euo pipefail

root="${0:A:h:h}"
archive_dir="$root/data/backups/logs"
mkdir -p "$archive_dir"
chmod 700 "$archive_dir"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"

for name in bot postgres; do
    log="$root/data/pl.telegrammarket.$name.err.log"
    [[ -f "$log" ]] || continue
    size="$(stat -f %z "$log")"
    if (( size > 20000000 )); then
        tail -n 3000 "$log" > "$archive_dir/$name-$stamp.log"
        chmod 600 "$archive_dir/$name-$stamp.log"
        : > "$log"  # launchd keeps this inode open; renaming would not release its disk space
    fi
done

find "$archive_dir" -type f -name '*.log' -mtime +30 -delete
