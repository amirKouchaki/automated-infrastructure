# Role - base

## Responsibilities

- Provide a reusable base host configuration entrypoint.
- Reserve structure for OS baseline and hardening tasks.

## Does NOT Manage

- Final hardening policy decisions.
- Firewall matrix implementation.

## Inputs

- `base_role_enabled` boolean

## Outputs

- Baseline role execution marker

## Idempotency Notes

- Current scaffold is a no-op debug task and converges on rerun.
- Future tasks must remain declarative and rerunnable.

## Related Components

- `ansible/playbooks/01-bootstrap.yml`
- `docs/04-security-model.md`

## Secrets Required

- None at baseline.
