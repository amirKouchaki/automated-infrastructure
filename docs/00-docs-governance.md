# 00 - Documentation Governance

## Canonical Documents

Canonical platform documents are the numbered files in `docs/`:

- `00-docs-governance.md`
- `01-architecture.md`
- `02-execution-flow.md`
- `03-networking.md`
- `04-security-model.md`
- `05-dns-design.md`
- `06-firewall-matrix.md`
- `07-idempotency-rules.md`
- `08-conventions.md`
- `09-operator-workflow.md`

## Contract Rule

Any structural or behavior change must update:

- affected canonical docs in `docs/`
- affected component `README.md` files

## Component README Requirements

Each component README must include:

- Responsibilities
- Does NOT Manage
- Inputs
- Outputs
- Idempotency Notes
- Related Components
- Secrets Required

## Deprecation Process

1. Mark section/file as deprecated with reason and replacement doc reference.
2. Keep deprecated content until replacement is complete and referenced from all related READMEs.
3. Remove only after migration notes are documented.

## Generated Artifact Policy

Files under `generated/` are output artifacts. They are rebuildable from `config/*.yaml` + `.env` via render scripts and Terraform phase execution and must not be edited manually.
Generated files are gitignored because they may include sensitive runtime values.
