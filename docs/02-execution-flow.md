# 02 - Execution Flow

## Order of Operations

1. Copy `.env.example` to `.env` and update values.
2. Update `config/*.yaml` categorized configuration files.
3. Run render pipeline: `./scripts/run-phase.sh render`.
4. Apply Terraform phases in strict order:
   - `tf01`
   - `tf02`
   - `tf03`
   - `tf04`
   - `tf05`
5. Run Ansible playbooks:
   - `ansible-bootstrap`
   - `ansible-core`
   - `ansible-proxies`

## Notes

- `tf02` can target `routeros_static_host_ip` (default) or initial IP override during first-time bootstrap.
- Generated inventory is the authoritative Ansible inventory input.
- VM phase routing is automatic: `is_core: true` goes to `tf03`, `is_core: false` goes to `tf04`.
