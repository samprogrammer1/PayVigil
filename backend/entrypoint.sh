#!/bin/sh
set -e

echo "Running PayMind database migrations..."
alembic upgrade head

echo "Starting PayMind backend..."
exec "$@"
