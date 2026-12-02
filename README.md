# Print Job Manager install role

An Ansible role for an existing Linux homeserver with systemd, Docker, the Docker Compose plugin, and an existing external Docker network. It deploys the [Print Job Manager](https://github.com/chof747/print-job-manager) backend and frontend. PostgreSQL and its dedicated `print_job_manager` database and user must already exist; the role does not create them. The database user must be able to run migrations in the default `public` schema.

Install this repository as an Ansible role named `print-job-manager-install` (for example under your playbook's `roles/` directory). Supply environment-specific values in inventory or Ansible Vault:

```yaml
- hosts: homeserver
  roles:
    - role: print-job-manager-install
      vars:
        pjm_backend_image: ghcr.io/chof747/print-job-manager-backend:v1.0.0
        pjm_frontend_image: ghcr.io/chof747/print-job-manager-frontend:v1.0.0
        pjm_database_url: "{{ vault_print_job_manager_database_url }}"
        pjm_api_base_url: https://api.example.net
        pjm_frontend_origin: https://print.example.net
```

The image tags above are examples, not a claim that those versions exist. Choose published tags or digests, independently for each image; explicit versions are preferred over `latest`. Configure registry access on the host if images are private. The database URL should use `postgresql+psycopg://` and point to `print_job_manager`; URL-encode special characters in credentials. Store it in Vault, never in this repository. The rendered Compose file is root-owned, mode `0600`; Docker and host administrators can still inspect container environment variables.

`pjm_api_base_url` must be reachable **from the browser**, not just from the Docker network. `pjm_frontend_origin` is the browser's frontend origin (scheme, host and optional port, no path or trailing slash); it configures backend CORS. Set up any DNS, TLS and reverse proxy separately. Both ports are published on all host interfaces, so firewall them if appropriate.

Optional defaults:

| Variable | Default | Meaning |
| --- | --- | --- |
| `pjm_install_path` | `/opt/print-job-manager` | Compose and runtime config directory |
| `pjm_artifact_path` | `/var/lib/print-job-manager/artifacts` | Persistent artifact directory on host |
| `pjm_derived_asset_path` | `/var/lib/print-job-manager/derived-assets` | Reserved persistent directory |
| `pjm_backend_uid`, `pjm_backend_gid` | `65532`, `65532` | Ownership for storage; must match backend image |
| `pjm_network` | `homeautomation` | Existing external Docker network |
| `pjm_backend_port`, `pjm_frontend_port` | `8000`, `8080` | Host ports; containers listen on 8000 and 8080 |

The role creates storage directories owned by the backend UID/GID with mode `0750`. Existing contents are not recursively chowned: ensure they are writable by that identity. The derived-asset mount and `PRINT_JOB_MANAGER_DERIVED_ASSET_STORAGE_PATH` are reserved; the current backend does not use them. The frontend image runs as UID/GID 101 and reads the world-readable, non-secret runtime config.

The role enables and starts `print-job-manager.service`. Changes to templates restart the deployment, applying Compose changes; `up --pull always` refreshes images when the service starts. Re-running without changes does not refresh a mutable tag; restart the service explicitly or, preferably, change the tag/digest. Stopping the service runs `docker compose down`, leaving bind-mounted data intact.

The backend runs migrations on startup and refuses to start if they fail. An image rollback does **not** reverse migrations: check database/schema compatibility and backups before deploying or rolling back. This project is pre-launch; follow the application's current data policy.

## Tests

Run `python3 -m unittest discover -s tests -v`. This requires `ansible-playbook` and PyYAML and renders the real templates locally; it does not deploy containers.

## Homeserver smoke test (human-supervised)

1. Verify the database/user, network, published images, DNS/TLS and Vault values; run the role against the intended host.
2. Check `systemctl status print-job-manager` and `sudo docker compose -f /opt/print-job-manager/docker-compose.yml ps` (adjust the path). Inspect backend logs for successful migrations and database connection without publishing secrets.
3. Fetch the frontend `/runtime-config.json` in a browser and confirm `apiBaseUrl`. Open the UI and exercise an API request, checking browser developer tools for CORS or network errors.
4. Create an artifact through the UI/API and confirm a file is created in the configured host artifact directory by UID 65532. Verify both storage directories are writable by the backend identity.
5. Change an image reference or configuration, rerun the role and confirm the running container reflects it. Restart the service and verify the artifact still exists and is usable. Restore any temporary changes.

Do not close application issue #33 until this smoke test succeeds on the actual homeserver.
