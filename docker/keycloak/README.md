This provides a basic Keycloak setup that imports a preconfigured realm from `import/realm-export.json`.

By default, this is a realm named "meldingen", which contains a client that is also named "meldingen".
Two test users are available: "meldingen_user" with email "user@example.com" and
"meldingen_user2" with email "user2@example.com". The password for both users is "password".
Both email addresses are also seeded into the backend database by `meldingen-entrypoint.sh`.

To change the configuration, please go to http://localhost:8002 and log in as administrator with username "admin" and
password "admin". Once you're satisfied with the changed configuration, please run:
```shell
docker/keycloak/export-realm.sh
```
to export the changed configuration to `import/realm-export.json`, so that it can be imported on the next start of
Keycloak.
