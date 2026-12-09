#!/bin/zsh
set -euo pipefail

root="${0:A:h:h}"
runtime="$root/data/pg-runtime"
# The copied Conda PostgreSQL binaries retain their original install prefix.
# /tmp is cleared by macOS, so restore that prefix on every launch.
legacy="/tmp/telegram-market-services"
if [[ ! -L "$legacy" || "$(readlink "$legacy")" != "$runtime" ]]; then
    if [[ -e "$legacy" || -L "$legacy" ]]; then
        mv "$legacy" "${legacy}.stale.$(date -u +%Y%m%dT%H%M%SZ).$$"
    fi
    ln -s "$runtime" "$legacy"
fi

exec "$runtime/bin/postgres" -D "$root/data/postgres" \
    -c listen_addresses= \
    -c "unix_socket_directories=$root/data/pg-socket" \
    -c unix_socket_permissions=0700
