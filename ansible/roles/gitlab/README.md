# Role - gitlab

## Responsibilities

- Deploy GitLab CE and GitLab Runner via Docker Compose v2.
- Manage GitLab bind-mounted data under the role base path.
- Optionally create/update one GitLab admin user from playbook-provided vars.
- Create and register the GitLab Runner once when no runner is configured.
- Render the authoritative GitLab Runner `config.toml`.
- Publish GitLab web on host port `8080` and GitLab SSH on host port `2222`.

## Does NOT Manage

- GitLab projects, repository mirrors, runner token rotation, or GitOps sync jobs.
- Reverse proxy routing/certificates.
- DNS/Traefik service ownership (source remains `config/vms.yaml`).

## Inputs

- `gitlab_external_domain`
- `gitlab_image_tag`
- `gitlab_runner_image_tag`
- `gitlab_admin_user_enabled`
- `gitlab_admin_username`
- `gitlab_admin_password`
- `gitlab_admin_email`
- `gitlab_admin_name`
- `gitlab_terraform_token_enabled`
- `gitlab_terraform_token_name`
- `gitlab_terraform_token_scopes`
- `gitlab_terraform_token_expires_in_days`
- GitLab Runner tuning variables in `defaults/main.yml`, including concurrent jobs, Docker image/helper image, pull policy, cache path, volumes, and `privileged`.

## Admin User Behavior

- Enabled by default in the role with standalone homelab defaults.
- `ansible/playbooks/02-core-services.yml` passes rendered `config/app.yaml` GitLab settings over those role defaults.
- Creates the user when missing, grants admin, confirms the account, and updates email/name/password only when needed.
- GitLab admin user values are not loaded from role vars or Ansible Vault.

## Terraform Token Behavior

- When enabled, the role creates a personal access token for the configured GitLab admin user and prints it in Ansible output.
- The operator must copy the printed `GITLAB_TERRAFORM_TOKEN=...` line into `.env` before running `make gitlab-config`.
- GitLab does not expose existing PAT values, so rerunning this role rotates the token with the configured name and prints the new value.

## GitLab Runner Behavior

- On first run, the role creates a short-lived root PAT inside the GitLab container, calls `POST /api/v4/user/runners` to create an instance runner, uses the returned runner authentication token, and revokes the temporary PAT.
- The runner registers against the internal Compose URL `http://gitlab`.
- Docker executor job containers are attached to the hardcoded Compose network `gitlab_default`.
- The rendered Docker executor config sets `tls_verify = false`, `privileged = false`, `pull_policy = ["if-not-present"]`, and the configured Docker/cache volumes.
- Existing runner metadata such as `id`, `token_obtained_at`, and `token_expires_at` is preserved from the registration-generated config.

## Outputs

- `<gitlab_base_path>/docker-compose.yml`
- `<gitlab_base_path>/_data/gitlab/configs`
- `<gitlab_base_path>/_data/gitlab/logs`
- `<gitlab_base_path>/_data/gitlab/data`
- `<gitlab_base_path>/_data/gitlab-runner/configs`
- `<gitlab_base_path>/_data/gitlab-runner/configs/config.toml`

## Related Components

- `ansible/playbooks/02-core-services.yml`
- `config/vms.yaml`
