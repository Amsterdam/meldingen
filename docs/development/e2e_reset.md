# O database reset

With `API_ENVIRONMENT=ont` in the normal application configuration:

```sh
python main.py e2e-reset --confirm RESET-O
```

The command truncates all ORM-owned application tables together with identity
reset, commits, then runs the existing standard database seeds. It uses
`API_DATABASE_DSN`; it does not migrate or drop schemas, touch PostGIS reference
tables/Alembic history, or use `CASCADE`. Missing tables or external foreign-key
dependencies fail rather than broadening the reset. An absent/other environment
aborts before opening a database connection. The marker trusts correct deployment
configuration; it does not independently verify database ownership.

**Before running:** apply the normal deployment migrations, stop application and
background writers, and run reset once, not concurrently. There is no custom
locking or client-session inspection.

## Standard seeds only

Reset reuses the seed sequence in `meldingen-entrypoint.sh --seed-only`:
the test users `user@example.com` and `user2@example.com`, primary/attachments/contact static forms,
`container` asset type, standard labels/sources, normal optional classification
JSON and configured fallback classification. No new seed definitions, scenarios
or fixed classification counts are added. Normal seed-file/skip behavior is
unchanged; provide the normal deployment file to restore those classifications.
Normal startup still migrates/seeds as before and never invokes reset.

The standard seed commands open their own connections and commit independently.
The truncate must commit first so they do not block behind its table locks.
Therefore reset plus seeding is **not globally atomic**: a failed seed command
returns a nonzero result and leaves the committed reset/earlier seed steps in
place. Keep the application stopped, fix the failure and rerun reset. Do not
continue after failure.

## Uploaded content is retained

Reset does not connect to blob storage, create/check containers or delete uploads.
Attachment database rows are removed, but their files remain as orphan blobs.
Storage costs can accumulate, and **database reset does not physically erase
uploaded content**. This command includes no cleanup or retention feature.

Unit tests use mocked database operations and stub seed executables. Real
PostgreSQL/PostGIS truncate/seeding integration remains unverified because no
already-running, verified disposable test database was available. No actual
reset, service startup or deployment was performed during implementation.
