#!/bin/sh
# The source tree is bind-mounted, so node_modules is installed into it on first
# start; files belong to the host user the container runs as.
set -e
if [ -f package-lock.json ] && [ ! -d node_modules ]; then
  npm ci --no-audit --no-fund
fi
exec "$@"
