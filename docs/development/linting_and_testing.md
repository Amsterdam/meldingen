# Testing and Linting

To ensure code quality and reliability, it is essential that all linting 
checks and tests pass before pushing code changes. This section outlines how 
to run testing and linting locally for the Meldingen application.

## PyTest

PyTest is used for running tests within the Meldingen application. To execute 
PyTest, run the following command:

```bash
make test
```

This builds the test image and runs pytest with only PostgreSQL, Azurite,
imgproxy and Mailpit. The API is exercised in-process, so no API container,
Keycloak, Camel, docs, collector or Jaeger is started. Real-LLM tests remain
excluded by the default pytest marker filter.

Run the same coverage and JUnit-producing command as Azure CI with:

```bash
make test-ci
```

The equivalent Compose command is:

```bash
export COMPOSE_TEST_PORT=0
export IMGPROXY_OPEN_TELEMETRY_ENABLE=false
docker compose -p meldingen-test \
  --profile test up --build --abort-on-container-exit --exit-code-from tests
docker compose -p meldingen-test \
  --profile test down --volumes --remove-orphans
unset COMPOSE_TEST_PORT
unset IMGPROXY_OPEN_TELEMETRY_ENABLE
```

When enabled, CI runs Alembic tests first, then application tests, rather than letting both
modify the same database concurrently. Tests run without xdist workers because
the fixtures share a database; this also avoids database deadlocks and resource
contention affecting timing assertions. Use `make test-alembic` for migration
tests alone.

Alembic tests are skipped by default; application tests and the 95% coverage
requirement still run. To include the migration test phase:

```bash
SKIP_ALEMBIC_TESTS=false make test-ci
```

This setting also applies to the default test-service command in Compose.
It does not change `make test-alembic`, which explicitly runs migration tests.

The shared `mailpit_api` fixture uses a local client subclass to send JSON
deletion requests, including session cleanup. The published
`mailpit-api-client` 1.0.0 sends form data, which Mailpit 1.34.1 rejects.
Set `TEST_MAILPIT_URL` to override the default `http://mailpit:8025` endpoint.

CI propagates the pytest exit code and enforces the existing 95% coverage
minimum. Reports are written to `test-results/pytest.xml` and
`test-results/coverage.xml`, plus `test-results/alembic.xml` when migration tests are enabled.
Coverage precision is set to two decimals so a result just below 95% cannot
pass through whole-percentage rounding.

The test project has its own network and test storage/database volumes; it
does not use development data or claim development ports. `COMPOSE_TEST_PORT=0`
lets Docker allocate unused host ports; the tests use internal service names
and ports instead. The Make targets and Azure pipeline set this automatically.
`make test-ci`
cleans up even on failure. `make test`, `make test-pdb`, and `make test-coverage`
leave dependencies running for repeated runs; use the `down` command above
to clean up. To select a test, use `make test TEST=tests/test_main.py`.

## LLM classification evaluation

There is an **opt-in** test suite at `tests/llm_eval/` that evaluates the current LLM classification behavior against a fixed dataset of example melding teksten. It exercises the real `AgentClassifierAdapter` (same prompt, same agent wiring as production), but swaps the database-backed `ClassificationRepository` for a mock that returns the categories defined in the dataset file, so the suite is reproducible and version-controlled.

Every test in the suite is decorated with `@pytest.mark.llm_eval`, and `pyproject.toml` sets `addopts = "-m 'not llm_eval'"` so the default `pytest` run skips it. To run it, override the marker filter on the command line and provide the LLM environment variables:

```bash
docker compose run --rm \
	-e API_LLM_ENABLED=true \
	-e API_LLM_PROVIDER=azure \
	-e LLM_URL='https://<your-azure-openai-endpoint>' \
	-e LLM_MODEL='<your-deployment-name>' \
	-e API_LLM_API_KEY='<optional-if-not-using-managed-identity>' \
	meldingen pytest tests/llm_eval/ -m llm_eval -v
```

The `-m llm_eval` flag is required: it overrides the default `-m 'not llm_eval'` from `pyproject.toml`, otherwise pytest would still filter the suite out even with the path specified.

If `API_LLM_ENABLED` is unset or false, every test in the suite is skipped with an explanatory message.

**Dataset:** all classifications and evaluation cases live in a single JSON file at [`tests/llm_eval/test_cases.json`](../../tests/llm_eval/test_cases.json). Edit that file directly to add categories or new test cases — no code changes needed. Each test case becomes a separate parametrized pytest invocation.

## Ruff

Ruff is used for formatting and linting.

```bash
docker compose run --rm meldingen uv run ruff check .
docker compose run --rm meldingen uv run ruff format .
```

This command sorts the imports in Python files in the project directory 
according to the specified rules.

## MyPy

MyPy is a static type checker for Python. To perform strict type checking 
across the Meldingen application, use the following command:

```bash
docker compose run --rm meldingen bash -c 'uv run mypy --strict . | uv run mypy-baseline filter'
```

This command runs MyPy with strict mode enabled, checking Python files in the 
project directory for type errors.