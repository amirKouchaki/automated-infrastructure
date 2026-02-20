# 07 - Idempotency Rules

## Terraform

- Each phase must converge on repeated apply with same inputs.
- No cross-phase implicit dependencies via shared mutable files.
- Provider and resource definitions must avoid nondeterministic naming.

## Ansible

- Roles must be safe to rerun.
- File writes use deterministic templates/content.
- Compose operations use declarative state.

## Scripts

- `render-config.py` always regenerates deterministic outputs.
- `run-phase.sh` can be rerun safely for the same target phase.
