## CI/CD Amsterdam

Gemeente Amsterdam uses Azure DevOps for CI/CD. The pipelines in this folder are imported into Azure DevOps and are specific to the organization and project.

### Standalone Compose test pipeline

Configure an Azure DevOps pipeline to use `azure-pipelines-test.yaml` from this
folder. It runs on `ManagedDevOpsPools`; the agent needs Docker with Compose
v2 and permission to build images and start containers.

The pipeline is manually triggered (`trigger: none`, `pr: none`) so it does not
duplicate the existing infrastructure-trigger pipeline. It can also be queued
by that pipeline. The existing infrastructure template remains unchanged.

Only the `test` profile in `docker-compose.yml` is started.
Each build uses its own Compose project, network and
volumes. `COMPOSE_TEST_PORT=0` allocates unused host ports so concurrent builds
and local development do not conflict. Pytest failures and coverage below 95%
fail the job; JUnit and coverage reports are published even after test failure,
and cleanup always removes that build's containers and volumes.
Migration tests run before application tests, and both run serially to avoid
conflicts between fixtures sharing the test database.

For the same run locally, use `make test-ci`. See
[Testing and Linting](../docs/development/linting_and_testing.md).

