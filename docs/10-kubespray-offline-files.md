# 10 - Kubespray Offline Files

## Goal

Prepare Kubespray offline artifacts and mirror missing files into Nexus raw hosted repositories, exposed through Traefik endpoints defined in `config/vms.yaml`.

This workflow is complementary to install inventory preparation (`make prepare-kubespray-install`).

## Prerequisites

- Kubespray checkout exists at `kubespray.offline.submodule_path`.
- Core services are running:
  - `make bootstrap-seed`
  - `make core-services`
  - `make proxy-services`
  - `make nexus-config`
- Nexus first-run activation is completed in the rendered Nexus UI URL.
- `.env` includes `NEXUS_ADMIN_PASSWORD` (and optional `NEXUS_ADMIN_USERNAME`).

## Config Contract

Defined in `config/app.yaml`:

- `nexus.raw_hosted_repositories`: list of raw hosted repository names (kebab-case).
- `kubespray.offline.submodule_path`
- `kubespray.offline.files_list_relative_path`
- `kubespray.offline.files_endpoint_name`
- `kubespray.offline.target_arch` (for example `amd64`; sourced from `KUBESPRAY_OFFLINE_TARGET_ARCH`)

Defined in `config/vms.yaml`:

- Enabled `nexus` endpoint whose `name` equals `kubespray.offline.files_endpoint_name`.
- Endpoint must define `public_fqdn`.
- Endpoint must define `params.traefik.add_prefix` as `/repository/<repo-name>`.
- `<repo-name>` must be present in `nexus.raw_hosted_repositories`.

Validation is enforced by `scripts/config_engine.py`.

## Commands

1. Prepare and sync in one step:
   - `make prepare-kubespray-files`
   - (runs `scripts/prepare_kubespray_files.py`)

The command behavior:

- Generates Kubespray `files.list` from the configured Kubespray path.
- Forces list generation variables for Linux target (`ansible_system=Linux`) and configured target architecture.
- Reads URLs from that `files.list`.
- Downloads files locally into `generated/kubespray/` (reuses local cache when valid).
- Rsyncs local cache to a temporary directory on Nexus host under `/tmp/ai-homelab-kubespray-files/upload-temp/`.
- Uploads missing files from that Nexus temp directory to `http://127.0.0.1:<files_target_port>/repository/<raw-repository>/<origin-host>/<origin-path>`.
- Skips uploads for files that already exist in Nexus raw repository (HEAD check).

## URL/Path Behavior

For a files endpoint:

- `public_fqdn = kubespray-files.example.com`
- `params.traefik.add_prefix = /repository/kubespray-files`

An origin URL:

- `https://storage.googleapis.com/kubernetes-release/release/v1.30.0/bin/linux/amd64/kubectl`

is uploaded and served at:

- `https://kubespray-files.example.com/storage.googleapis.com/kubernetes-release/release/v1.30.0/bin/linux/amd64/kubectl`

Traefik maps that request to Nexus raw path:

- `/repository/kubespray-files/storage.googleapis.com/kubernetes-release/release/v1.30.0/bin/linux/amd64/kubectl`

## Troubleshooting

- Render/validation failure:
  - Run `make validate` and fix contract errors in `config/app.yaml` or `config/vms.yaml`.
- Missing list file:
  - Run `make prepare-kubespray-files`; it generates `files.list` before sync.
- Nexus auth failure on sync:
  - Verify `.env` has valid `NEXUS_ADMIN_PASSWORD` and optional `NEXUS_ADMIN_USERNAME`.
- Endpoint mismatch:
  - Confirm `files_endpoint_name` matches an enabled Nexus endpoint name.
- Repository mapping mismatch:
  - Confirm endpoint `add_prefix` repo exists in `nexus.raw_hosted_repositories`.
- Verify a synced file:
  - `curl -I https://<files-endpoint-public-fqdn>/<origin-host>/<origin-path>`
