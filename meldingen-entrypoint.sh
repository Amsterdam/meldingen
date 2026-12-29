#!/usr/bin/env bash
set -eux

run_seed() {
  if "$@"; then
    return 0
  fi
  if [ "$seed_only" = true ]; then
    echo "Standard seed command failed; reset is incomplete." >&2
    return 1
  fi
  echo "Standard seed command failed; continuing normal startup." >&2
}

seed_only=false
python_command=python
if [ "$1" = "--seed-only" ]; then
  seed_only=true
  python_command="${2:-python}"
fi

if [ "$seed_only" = true ] || [ "$1" = "fastapi" ] || [ "$1" = "uvicorn" ]; then
  # Run Alembic migrations
  if [ "$seed_only" = false ]; then
    alembic upgrade head
  fi

  run_seed "$python_command" main.py users add user@example.com
  run_seed "$python_command" main.py users add user2@example.com
  run_seed "$python_command" main.py static-forms create
  if [ "$seed_only" = false ]; then
    run_seed "$python_command" main.py azure create-container
  fi
  run_seed "$python_command" main.py asset_types add container meldingen.wfs.ProxyWfsProviderFactory 3 https://api.data.amsterdam.nl/v1/wfs/huishoudelijkafval
  run_seed "$python_command" main.py labels create
  run_seed "$python_command" main.py sources create
  run_seed "$python_command" main.py seed
  run_seed "$python_command" main.py classifications ensure-fallback
fi

if [ "$seed_only" = true ]; then
  exit 0
fi

exec "$@"
