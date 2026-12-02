# Welcome to "Meldingen"

**Meldingen** is the successor to [Signals](https://github.com/amsterdam/signals). Similar to its predecessor, 
**Meldingen** will enable reporting, tracking and resolution of various issues in the public space.

## Status checks

- `GET /status/health` is a liveness check. It returns HTTP 200 with
  `{"status": "ok"}` without checking external dependencies.
- `GET /status/ready` is a readiness check. It runs `SELECT 1` against the database
  with a two-second timeout covering connection acquisition and query execution.
  It returns HTTP 200 with `{"status": "ok"}` on success, or HTTP 503 with
  `{"detail": "Database unavailable"}` if the database check fails or times out.

Both endpoints are available after application startup and require no authentication.
