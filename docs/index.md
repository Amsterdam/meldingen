# Welcome to "Meldingen"

**Meldingen** is the successor to [Signals](https://github.com/amsterdam/signals). Similar to its predecessor, 
**Meldingen** will enable reporting, tracking and resolution of various issues in the public space.

## Status checks

- `GET /status/health` is a liveness check. It returns HTTP 200 with
  `{"status": "ok", "buildID": "12345"}` without checking external dependencies.
  `buildID` is an empty string when no build ID is supplied.
- `GET /status/ready` is a readiness check. It runs `SELECT 1` against the database
  with a two-second timeout covering connection acquisition and query execution.
  It returns HTTP 200 with `{"status": "ok"}` on success, or HTTP 503 with
  `{"detail": "Database unavailable"}` if the database check fails or times out.

Both endpoints are available after application startup and require no authentication.

### Build ID

Supply the build ID when building the Docker image:

```bash
docker build --build-arg BUILD_ID=12345 -t meldingen .
```

With Docker Compose:

```bash
BUILD_ID=12345 docker compose build meldingen
```

The image stores the ID in `API_BUILD_ID`, which the application reads at startup.
For local runs without Docker, set `API_BUILD_ID` directly.
