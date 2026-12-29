# Local setup
This guide explains how to set up and run the project locally using Docker.

## Prerequisites
Before starting with the setup, make sure the following are installed:

- Git
- Docker with Compose v2
- Python 3.13 and `uv` for running the API outside Docker
- VS Code with the Python and Python Debugger extensions for local debugging

## Cloning the repository
Now let's clone the repository:

```bash
git clone https://github.com/Amsterdam/meldingen.git
```

## Copy the `.env.example` to `.env`
After cloning the repository, navigate to the root directory and copy the 
`.env.example` to `.env`.

Compose uses `.env.example` by default. To use your local overrides, add
`MELDINGEN_ENV_FILE=.env` to `.env`. Never put production credentials in either
example file.

## Compose profiles

| Profile | Services | Command |
| --- | --- | --- |
| `dev` | database, Azurite, imgproxy, Mailpit, Keycloak | `docker compose --profile dev up -d --build` |
| `test` | database, Azurite, imgproxy, Mailpit, pytest runner | `make test-ci` |
| `full` | API and all supporting services, including Camel, docs, collector and Jaeger | `docker compose --profile full up -d --build` |

Always select a profile: plain `docker compose up` starts no services.
Do not combine `dev` or `full` with `test`.

### Run the API locally in VS Code

This workflow requires your own local launch configuration and pre-launch task;
files in `.vscode/` are ignored and are not included in the repository.

```bash
cp .env.example .env
uv sync --frozen
```

Select the `.venv` interpreter in VS Code and launch **Meldingen: local API**.
The pre-launch task starts the `dev` dependencies, builds the API image and uses
one-off containers to migrate and seed the database and create the storage
container. No API container remains running; VS Code runs Uvicorn locally with
reload and subprocess debugging.

The launch configuration reads `.env` and overrides the container hostnames
with `localhost` and the published ports. Telemetry is disabled with
`OTEL_SDK_DISABLED=true`, so no collector or Jaeger is needed. imgproxy still
accesses Azurite over the Docker network.

If a full stack is already running, stop it first to avoid conflicting API
ports and leaving unwanted containers running:

```bash
docker compose --profile full down
```

`make up-dev` starts just the dependencies without launching VS Code. Stop them
with `docker compose --profile dev down`; omit `--volumes` to keep local data.

## Building the Docker images
While in the root directory now pull the relevant images and build the services:

```bash
cd meldingen/
docker compose --profile full pull --ignore-buildable
docker compose --profile full build
```

## Starting the containers
To initiate the containers start them by running the following command:

```bash
docker compose --profile full up -d
```

This will launch the following containers:

- **meldingen**: The Meldingen API.
- **database**: PostgreSQL database for storing application data.
- **keycloak**: Keycloak, an Identity Provider for authentication.
- **azurite**: File storage
- **imgproxy**: Image generation / thumbnails etc.
- **docs**: Documentation service.
- **mailpit**: Local SMTP server and mail viewer.
- **camel**: Integration routes.
- **otel-collector** and **jaeger**: Telemetry collection and viewer.

To also enable imgproxy tracing for the full stack, set
`IMGPROXY_OPEN_TELEMETRY_ENABLE=true` in `.env`. Leave it disabled for `dev`.

Once the containers are running, you can access the Meldingen API at 
[http://localhost:8000](http://localhost:8000/docs). 

The OpenAPI specifications are available at: 
- Scalar Docs [http://localhost:8000/docs](http://localhost:8000/docs)
- SwaggerUI [http://localhost:8000/swagger](http://localhost:8000/swagger)

The documentation can be found at [http://localhost:8001/](http://localhost:8001/).

## Restarting the containers after changes
The best way to restart your containers after changes is:

```bash
docker compose --profile full down
cp .env.example .env
docker compose --profile full build
docker compose --profile full up -d
```

## Authentication and authorization

Docker Compose automatically runs a script to add new users to the database.

### Login
You can test authorization pressing the "authorize" button on [the docs page](http://localhost:8000/docs).

The client ID is: ```meldingen```

Leave the client secret empty.

Afterwards you get forwarded to a keycloak login.

Log in with `user@example.com` or `user2@example.com`. The password for both test users is `password`.

### Keycloak

The Docker Compose file includes a Keycloak setup to serve as the Identity 
Provider for Meldingen.

### Admin User

A user named `admin` is provided within the `master` realm. This user is 
configured with the username `admin` and password `admin`.

### Default Users (meldingen realm)

Two default test users are provided within the `meldingen` realm:
`meldingen_user` (`user@example.com`) and `meldingen_user2` (`user2@example.com`).
Both email addresses are added to the backend database by `meldingen-entrypoint.sh`.
The password for both users is `password`.

### Accessing Keycloak

You can access the Keycloak admin console and manage realms, users, and other 
configurations by navigating to [Keycloak](http://localhost:8002/).

For more information on running Keycloak in Docker read the [official documentation](https://www.keycloak.org/getting-started/getting-started-docker).
