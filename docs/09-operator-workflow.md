# 09 - Operator Workflow

## Local Tooling Model

- Use a dedicated virtual environment at `.venv-ansible` for Ansible tooling.
- Avoid global Python package installation.
- Use `ansible/ansible.cfg` as the default Ansible configuration.
- `scripts/run-phase.sh` prefers root `ansible.cfg` when present and otherwise auto-falls back to `ansible/ansible.cfg`.
- For direct `ansible-playbook` runs from repo root, set `ANSIBLE_CONFIG=ansible/ansible.cfg` (or use `make` targets, which handle it automatically).
- Default vault identity expects `ansible/vault/nexus.txt` for Nexus vault decryption.
- If you need interactive vault prompt for a specific run, pass `--ask-vault-pass` or override `ANSIBLE_VAULT_IDENTITY_LIST`.
- Default callback is set to `stdout_callback = default` for broad Ansible compatibility.
- SSH authentication defaults to your local `~/.ssh/config` and ssh-agent identities; set `ANSIBLE_PRIVATE_KEY_FILE` only when you need a one-off pinned key.

## Dependency Files

- Python packages: `ansible/requirements.txt`
- Ansible collections: `ansible/requirements.yml`
- Proxy access policy: `config/proxy-access.yml` (compiled into RouterOS + Traefik policy)

## Bootstrap Commands

1. `make setup`
2. `make key-generate`
3. `make validate`
4. `make render`

Required `.env` values before `router-config`:

- `L2TP_SERVER`
- `L2TP_USER`
- `L2TP_PASSWORD`
- `L2TP_SHARED_SECRET`
- `WIREGUARD_ADMIN_SERVER_PRIVATE_KEY`
- `WIREGUARD_ADMIN_SERVER_PUBLIC_KEY`
- `WIREGUARD_ADMIN_CLIENT_PRIVATE_KEY`
- `WIREGUARD_ADMIN_CLIENT_PUBLIC_KEY`

Required `.env` values before `nexus-config`:

- `NEXUS_ADMIN_PASSWORD`
- `NEXUS_ADMIN_USERNAME` (optional, defaults to `admin`)

WireGuard key generation:

- Run `make key-generate` to generate and write stable key env lines into `.env`.
- If keys already exist, the command asks before overwrite.
- Optional print-only mode: `./scripts/generate-wireguard-keypair.sh --print`.
- Non-interactive forced overwrite: `./scripts/generate-wireguard-keypair.sh --env-file .env --force`.
- Run this once during initial setup; rerun only when intentionally rotating VPN keys.

## Phase Commands

- Terraform:
  - `make terraform-init-all` (optional preflight init across all Terraform phase roots)
  - `make router-vm` then manual checkpoint
  - `make router-config`
  - `make core-vms`
  - `make segmented-vms`
  - `make nexus-config` after `make bootstrap-seed`, `make core-services`, and `make proxy-services`
- Ansible:
  - `make bootstrap-seed`
  - `make core-services`
  - `make proxy-services`
  - `make nexus-config`
  - `make gitlab-config`
  - `make gitops-sync`
  - `make bootstrap-clients`
  - `make ansible` runs full service sequencing (`bootstrap-seed -> core-services -> proxy-services -> nexus-config -> bootstrap-clients`)
- Kubespray offline files:
  - `make prepare-kubespray-install`
  - `make prepare-kubespray-files`
- GitOps bootstrap:
  - `make gitops-bootstrap` after `make kubespray-install`, `make gitlab-config`, and `make gitops-sync`

## Human-Readable Phase Names

- `router-vm`: create RouterOS VM.
- `router-config`: apply RouterOS baseline networking.
- `core-vms`: create core Linux VMs (`is_core: true`) and set core `reverse_proxy` VM DNS to bind9 via cloud-init override.
- `segmented-vms`: create non-core Linux VMs (`is_core: false`).
- `nexus-config`: configure Nexus apt/docker/raw repositories/connectors and enable Nexus anonymous mode.
- `gitlab-config`: configure GitLab managed groups/projects and generated Argo CD read credentials.
- `gitops-sync`: publish declared local GitOps project directories to GitLab `main`.
- `bootstrap-seed`: run `common` + `docker` on core Linux hosts only.
- `core-services`: deploy core infra service roles for `bind9` + `nexus` + `gitlab`.
- `bootstrap-clients`: bootstrap non-core client hosts to use Nexus mirrors.
- `proxy-services`: execute Traefik role on reverse-proxy hosts.
- `prepare-kubespray-install`: generate Kubespray install inventory under `generated/kubespray/install` using Kubespray sample + static `config/kubespray_vars` + mapped endpoint overrides from `config/kubespray-config.yml`.
- `prepare-kubespray-files`: script-backed flow that generates Kubespray `files.list` on the controller and mirrors missing URLs from `files.list` into the config-defined Nexus raw hosted repository endpoint.
- `gitops-bootstrap`: Ansible flow run on the Kubernetes control plane that installs bootstrap CRDs, installs Argo CD once from the configured Helm repo URL, applies group repo credentials, and hands off to the self-managed `argocd` GitOps project.

## GitOps Sync Direction

- Local directories under `kubernetes/gitops` are the GitOps source of truth.
- `make gitops-sync` reads declared projects from `config/app.yaml` and pushes each project to local GitLab under `platform-gitops`.
- Argo CD reads from the GitLab project copies after `make gitops-bootstrap`.
- GitLab-side manual edits and remote-only files are disposable; the next sync overwrites them from local source.

## Terraform Phase Discovery

- Discovery happens in `/Users/amir/Work/devops/ai-homelab/scripts/run-phase.sh` (`list_terraform_phase_dirs`).
- The script scans immediate children under `terraform/`.
- `terraform/modules` is always excluded (module library, not a runnable phase root).
- A directory is treated as a phase only if it contains at least one top-level `.tf` file.
- Ordering is deterministic: numeric prefix first (for example `03-*` before `10-*`), then directory name.
- To add a new Terraform phase, create `terraform/NN-name/` with `.tf` files; it is auto-included by `make terraform-init-all`.

## Notes

- `scripts/run-phase.sh` auto-uses `.venv-ansible/bin/ansible-playbook` if available.
- Local collection path `.ansible/collections` is used when present.
- Ansible local temp and SSH control path are kept under repo-local `.ansible/` by `scripts/run-phase.sh`.
- `generated/` is gitignored because render outputs can contain sensitive runtime data.
- `router-config` exports generated admin client profile to `generated/wireguard/admin-vpn.conf`.
- Admin WireGuard profile DNS is always set to `bind9` VM IP.
- Proxy VM host DNS is not mutated by Ansible; it is set in phase `core-vms` cloud-init policy.
- `nexus-config` prompts for first-run activation confirmation and prints the rendered Nexus login URL before apply.
- Every Terraform phase runs `plan` first and prompts for explicit confirmation before `apply`.
- Normal Terraform phase runs are init-light: if a phase is already initialized, `run-phase.sh` skips `terraform init` for that phase.
- `prepare-kubespray-install` is idempotent and fully rebuilds `generated/kubespray/install` each run.
- `prepare-kubespray-files` skips files that already exist in the Nexus raw repository.
- After changing `config/proxy-access.yml`, re-run both:
  - `make router-config`
  - `make proxy-services`
