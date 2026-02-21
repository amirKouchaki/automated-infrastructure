# Generated Artifacts

Files in this directory are generated from `config/*.yaml` + `.env`.

- Do not edit generated files by hand.
- Do not commit generated files.
- Regenerate with `make render`.
- `generated/wireguard/admin-vpn.conf` is produced after `make router-config` from Terraform output.
