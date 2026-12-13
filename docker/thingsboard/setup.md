# A07 local ThingsBoard CE

This optional deployment runs ThingsBoard CE and PostgreSQL on the workstation. ThingsBoard uses its built-in in-memory queue. The Web UI listens at `http://127.0.0.1:8080`, and PostgreSQL stays on the Compose network. [Official Windows installation guide](https://thingsboard.io/docs/installation/docker-windows/)

## First start

From the repository root in PowerShell:

```powershell
Set-Location docker/thingsboard
if (!(Test-Path -LiteralPath .env)) {
    $password = python -c "import secrets; print(secrets.token_urlsafe(24))"
    Set-Content -LiteralPath .env -Value "THINGSBOARD_DB_PASSWORD=$password" -Encoding ascii
}
docker compose run --rm -e INSTALL_TB=true thingsboard-ce
docker compose up -d
```

Run the installer once per fresh PostgreSQL volume. Keep the ignored `.env` with that volume and reuse it on later starts. This setup leaves demo data disabled. When login checks resume, open the local URL and use the system administrator account described in the official guide. [Clean-install login instructions](https://thingsboard.io/docs/installation/docker-windows/#step-3-start-the-platform)

## Usual commands

```powershell
docker compose ps
docker compose logs --tail 80 thingsboard-ce
docker compose stop
docker compose up -d
```

The named volume keeps the local database between starts. The assignment's CoreIOT tenant and Gateway use their existing configuration.
