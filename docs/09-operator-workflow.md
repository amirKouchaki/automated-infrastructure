# 09 - Operator Workflow

## Local Tooling Model

- Use a dedicated virtual environment at `.venv-ansible` for Ansible tooling.
- Avoid global Python package installation.

## Dependency Files

- Python packages: `ansible/requirements.txt`
- Ansible collections: `ansible/requirements.yml`

## Bootstrap Commands

1. `make setup`
2. `make validate`
3. `make render`

Required `.env` values before `router-config`:

- `L2TP_SERVER`
- `L2TP_USER`
- `L2TP_PASSWORD`
- `L2TP_SHARED_SECRET`

## Phase Commands

- Terraform:
  - `make infra-stage1` then manual checkpoint, then `make infra-stage2`
  - granular: `make router-vm`, `make router-config`, `make core-vms`, `make segmented-vms`, `make nexus-config`
  - `make infra` remains a compatibility target for stage1 + checkpoint reminder
- Ansible: `make ansible` (or granular `make bootstrap-hosts`, `make core-services`, `make proxy-services`)
- Legacy aliases still available for transition: `tf01..tf05`, `ansible-bootstrap`, `ansible-core`, `ansible-proxies`

## Human-Readable Phase Names

- `router-vm`: create RouterOS VM.
- `router-config`: apply RouterOS baseline networking.
- `core-vms`: create core Linux VMs (`is_core: true`).
- `segmented-vms`: create non-core Linux VMs (`is_core: false`).
- `nexus-config`: Nexus integration scaffold.
- `bootstrap-hosts`: baseline host preparation role execution.
- `core-services`: core infra services role execution.
- `proxy-services`: reverse proxy role execution.

## Notes

- `scripts/run-phase.sh` auto-uses `.venv-ansible/bin/ansible-playbook` if available.
- Local collection path `.ansible/collections` is used when present.
- `generated/` is gitignored because render outputs can contain sensitive runtime data.
