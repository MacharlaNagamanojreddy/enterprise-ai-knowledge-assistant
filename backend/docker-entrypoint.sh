#!/bin/sh
# Apply database migrations, then start the given command (the API server by default).
set -e

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  echo "Applying database migrations..."
  alembic upgrade head
fi

exec "$@"
