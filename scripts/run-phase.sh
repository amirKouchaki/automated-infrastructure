#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<USAGE
Usage: ./scripts/run-phase.sh <phase>

Terraform phases:
  router-vm | router-config | core-vms | segmented-vms | nexus-config | gitlab-config | terraform-init-all

GitOps phases:
  gitops-sync | gitops-bootstrap

Ansible phases:
  core-services
  bootstrap-clients
  bootstrap-hosts | bootstrap-seed | proxy-services

Kubespray prep phases:
  prepare-kubespray-install
  prepare-kubespray-files

Kubespray install phases:
  kubespray-install

Utility:
  render
USAGE
}

if [[ $# -ne 1 ]]; then
  usage
  exit 1
fi

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
phase="$1"
if [[ "${phase}" == "-h" || "${phase}" == "--help" ]]; then
  usage
  exit 0
fi

load_env_file() {
  if [[ -f "${repo_root}/.env" ]]; then
    set -a
    # shellcheck source=/dev/null
    source "${repo_root}/.env"
    set +a
  fi
}

prepare_terraform_env() {
  local phase_dir="$1"
  load_env_file

  if [[ "${phase_dir}" == "terraform/06-gitlab-config" ]]; then
    : "${GITLAB_TERRAFORM_TOKEN:?Missing GITLAB_TERRAFORM_TOKEN in .env or shell env}"
    export TF_VAR_gitlab_token="${GITLAB_TERRAFORM_TOKEN}"
    return 0
  fi

  : "${PROXMOX_API_TOKEN_ID:?Missing PROXMOX_API_TOKEN_ID in .env or shell env}"
  : "${PROXMOX_API_TOKEN_SECRET:?Missing PROXMOX_API_TOKEN_SECRET in .env or shell env}"

  export TF_VAR_proxmox_api_token_id="${PROXMOX_API_TOKEN_ID}"
  export TF_VAR_proxmox_api_token_secret="${PROXMOX_API_TOKEN_SECRET}"

  if [[ "${phase_dir}" == "terraform/02-router-config" ]]; then
    # Password is optional. Empty value is valid for initial/default RouterOS setups.
    export TF_VAR_routeros_password="${ROUTEROS_PASSWORD-}"

    local use_initial_host="${ROUTEROS_USE_INITIAL_HOST_FOR_BOOTSTRAP:-false}"
    use_initial_host="$(printf '%s' "${use_initial_host}" | tr '[:upper:]' '[:lower:]')"
    case "${use_initial_host}" in
      1|true|yes|y)
        : "${ROUTEROS_INITIAL_HOST_IP:?Missing ROUTEROS_INITIAL_HOST_IP in .env or shell env when ROUTEROS_USE_INITIAL_HOST_FOR_BOOTSTRAP=true}"
        export TF_VAR_use_initial_host_for_bootstrap="true"
        export TF_VAR_routeros_initial_host="${ROUTEROS_INITIAL_HOST_IP}"
        ;;
      *)
        export TF_VAR_use_initial_host_for_bootstrap="false"
        unset TF_VAR_routeros_initial_host || true
        ;;
    esac
  fi

  if [[ "${phase_dir}" == "terraform/03-core-vms" || "${phase_dir}" == "terraform/04-segmented-vms" ]]; then
    : "${SUDO_USER_PASSWORD:?Missing SUDO_USER_PASSWORD in .env or shell env}"
    export TF_VAR_sudo_user_password="${SUDO_USER_PASSWORD}"
  fi

  if [[ "${phase_dir}" == "terraform/05-nexus-config" ]]; then
    : "${NEXUS_ADMIN_PASSWORD:?Missing NEXUS_ADMIN_PASSWORD in .env or shell env}"
    export TF_VAR_nexus_password="${NEXUS_ADMIN_PASSWORD}"
    export TF_VAR_nexus_username="${NEXUS_ADMIN_USERNAME:-admin}"
  fi
}

ensure_generated() {
  echo "Rendering generated artifacts from config/*.yaml + .env"
  python3 "${repo_root}/scripts/render-config.py"
}

confirm_nexus_activation() {
  local nexus_url=""
  local nexus_tfvars="${repo_root}/generated/terraform/05-nexus-config.auto.tfvars.json"
  if [[ -f "${nexus_tfvars}" ]]; then
    nexus_url="$(
      python3 - "${nexus_tfvars}" <<'PY'
import json
import sys

path = sys.argv[1]
try:
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
except Exception:
    print("")
else:
    value = data.get("nexus_url")
    print(value.strip() if isinstance(value, str) else "")
PY
    )"
  fi

  echo "WARNING: Nexus first-run terms/license must be accepted in the UI before running nexus-config."
  if [[ -n "${nexus_url}" ]]; then
    echo "Nexus login URL: ${nexus_url}"
  fi
  read -r -p "Have you logged in to Nexus and completed that step? [y/N]: " reply
  case "${reply}" in
    y|Y|yes|YES)
      ;;
    *)
      echo "Aborting nexus-config. Complete Nexus first-run activation, then rerun this phase."
      exit 1
      ;;
  esac
}

confirm_gitlab_terraform_token() {
  load_env_file
  local token_name="${GITLAB_TERRAFORM_TOKEN_NAME:-terraform-gitlab-config}"
  read -r -p "Have you copied the GitLab PAT named ${token_name} from make core-services output into .env as GITLAB_TERRAFORM_TOKEN? [y/N]: " reply
  case "${reply}" in
    y|Y|yes|YES)
      ;;
    *)
      echo "Aborting gitlab-config. Run make core-services, copy the printed GitLab Terraform PAT into .env, then rerun this phase."
      exit 1
      ;;
  esac
}

# Dynamic terraform phase discovery is intentionally explicit in rules:
# 1) Discover immediate terraform/* directories.
# 2) Exclude terraform/modules (shared module library, not a root phase).
# 3) Keep only directories that contain at least one top-level *.tf file.
# 4) Sort by numeric prefix NN- first, then by directory name.
# This keeps phase discovery automatic when new roots are added, while making
# behavior predictable for future maintainers.
list_terraform_phase_dirs() {
  python3 - "${repo_root}" <<'PY'
import os
import re
import sys

repo_root = sys.argv[1]
terraform_root = os.path.join(repo_root, "terraform")

entries = []
for name in os.listdir(terraform_root):
    if name == "modules":
        continue
    full_path = os.path.join(terraform_root, name)
    if not os.path.isdir(full_path):
        continue
    has_tf_files = any(
        filename.endswith(".tf") and os.path.isfile(os.path.join(full_path, filename))
        for filename in os.listdir(full_path)
    )
    if not has_tf_files:
        continue
    match = re.match(r"^(\d+)-", name)
    if match:
        sort_key = (0, int(match.group(1)), name)
    else:
        sort_key = (1, 10**9, name)
    entries.append((sort_key, f"terraform/{name}"))

for _, phase_dir in sorted(entries, key=lambda item: item[0]):
    print(phase_dir)
PY
}

terraform_phase_initialized() {
  local tf_dir="$1"
  local providers_dir="${tf_dir}/.terraform/providers"
  local plugin_path=""

  if [[ ! -d "${providers_dir}" ]]; then
    return 1
  fi

  # Some phases can have downloaded providers but no local .terraform/terraform.tfstate
  # (for example after local workspace cleanup patterns). Treat provider presence as
  # initialized so offline runs do not force a fresh init against registry.terraform.io.
  plugin_path="$(find "${providers_dir}" -type f -name 'terraform-provider-*' -print -quit 2>/dev/null || true)"
  if [[ -z "${plugin_path}" ]]; then
    return 1
  fi
  return 0
}

terraform_apply() {
  local phase_dir="$1"
  local var_file="$2"
  local tf_dir="${repo_root}/${phase_dir}"

  prepare_terraform_env "${phase_dir}"
  if terraform_phase_initialized "${tf_dir}"; then
    echo "Skipping terraform init for ${phase_dir} (already initialized)."
  else
    terraform -chdir="${tf_dir}" init -input=false
  fi

  terraform -chdir="${tf_dir}" apply -input=true -var-file="${repo_root}/${var_file}"
}

terraform_init_all_phases() {
  local phase_dir=""
  while IFS= read -r phase_dir; do
    if [[ -z "${phase_dir}" ]]; then
      continue
    fi
    echo "Initializing ${phase_dir}"
    prepare_terraform_env "${phase_dir}"
    terraform -chdir="${repo_root}/${phase_dir}" init -input=false
  done < <(list_terraform_phase_dirs)
}

write_router_config_artifacts() {
  local phase_dir="$1"
  if [[ "${phase_dir}" != "terraform/02-router-config" ]]; then
    return 0
  fi

  local config_rel_path
  config_rel_path="$(terraform -chdir="${repo_root}/${phase_dir}" output -raw wireguard_admin_client_config_path)"
  if [[ -z "${config_rel_path}" ]]; then
    echo "ERROR: wireguard_admin_client_config_path output is empty"
    exit 1
  fi
  if [[ "${config_rel_path}" = /* ]]; then
    echo "ERROR: wireguard_admin_client_config_path must be repository-relative: ${config_rel_path}"
    exit 1
  fi

  local config_abs_path="${repo_root}/${config_rel_path}"
  mkdir -p "$(dirname "${config_abs_path}")"
  terraform -chdir="${repo_root}/${phase_dir}" output -raw wireguard_admin_client_config > "${config_abs_path}"
  chmod 600 "${config_abs_path}"
  echo "Wrote admin WireGuard client config: ${config_rel_path}"
}

write_argocd_repo_creds_artifact() {
  local phase_dir="$1"
  if [[ "${phase_dir}" != "terraform/06-gitlab-config" ]]; then
    return 0
  fi

  local output_dir="${repo_root}/generated/argocd"
  local output_path="${output_dir}/gitlab-repo-creds.yml"
  local repo_creds_url=""
  local username=""
  local token=""

  repo_creds_url="$(terraform -chdir="${repo_root}/${phase_dir}" output -raw argocd_gitlab_repo_creds_url)"
  username="$(terraform -chdir="${repo_root}/${phase_dir}" output -raw argocd_gitlab_deploy_username)"
  token="$(terraform -chdir="${repo_root}/${phase_dir}" output -raw argocd_gitlab_deploy_token)"

  mkdir -p "${output_dir}"
  ARGOCD_GITLAB_REPO_CREDS_URL="${repo_creds_url}" \
    ARGOCD_GITLAB_DEPLOY_USERNAME="${username}" \
    ARGOCD_GITLAB_DEPLOY_TOKEN="${token}" \
    python3 - "${output_path}" <<'PY'
import os
import sys
from pathlib import Path

output_path = Path(sys.argv[1])

def single_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"

lines = [
    "# Generated by make gitlab-config. Do not edit or commit.",
    f"argocd_gitlab_repo_creds_url: {single_quote(os.environ['ARGOCD_GITLAB_REPO_CREDS_URL'])}",
    f"argocd_gitlab_deploy_username: {single_quote(os.environ['ARGOCD_GITLAB_DEPLOY_USERNAME'])}",
    f"argocd_gitlab_deploy_token: {single_quote(os.environ['ARGOCD_GITLAB_DEPLOY_TOKEN'])}",
]
output_path.write_text("\n".join(lines) + "\n")
PY
  chmod 600 "${output_path}"
  echo "Wrote Argo CD GitLab repo credentials for the bootstrap phase: generated/argocd/gitlab-repo-creds.yml"
}

ansible_run() {
  local playbook="$1"
  local ansible_playbook_bin="${ANSIBLE_PLAYBOOK_BIN:-ansible-playbook}"
  local ansible_galaxy_bin="${ANSIBLE_GALAXY_BIN:-ansible-galaxy}"
  local remote_python_interpreter="${ANSIBLE_REMOTE_PYTHON_INTERPRETER:-/opt/ansible-venv/bin/python}"
  local remote_python_inventory="${repo_root}/generated/ansible/remote-python-inventory.yml"
  local use_remote_venv="true"
  local root_ansible_config="${repo_root}/ansible.cfg"
  local repo_ansible_config="${repo_root}/ansible/ansible.cfg"

  load_env_file

  if [[ -x "${repo_root}/.venv-ansible/bin/ansible-playbook" ]]; then
    ansible_playbook_bin="${repo_root}/.venv-ansible/bin/ansible-playbook"
  fi
  if [[ -x "${repo_root}/.venv-ansible/bin/ansible-galaxy" ]]; then
    ansible_galaxy_bin="${repo_root}/.venv-ansible/bin/ansible-galaxy"
  fi

  # Prefer explicit root config when present, otherwise fall back to ansible/ansible.cfg.
  if [[ -z "${ANSIBLE_CONFIG:-}" ]]; then
    if [[ -f "${root_ansible_config}" ]]; then
      export ANSIBLE_CONFIG="${root_ansible_config}"
    elif [[ -f "${repo_ansible_config}" ]]; then
      export ANSIBLE_CONFIG="${repo_ansible_config}"
    fi
  fi

  # Keep local temp inside repo to avoid home-directory permission variance.
  export ANSIBLE_LOCAL_TEMP="${repo_root}/.ansible/tmp"
  mkdir -p "${ANSIBLE_LOCAL_TEMP}"
  export ANSIBLE_SSH_CONTROL_PATH_DIR="${repo_root}/.ansible/cp"
  mkdir -p "${ANSIBLE_SSH_CONTROL_PATH_DIR}"

  if [[ -d "${repo_root}/.ansible/collections" ]]; then
    export ANSIBLE_COLLECTIONS_PATH="${repo_root}/.ansible/collections"
  fi

  if [[ "${playbook}" == "ansible/playbooks/05-gitops-bootstrap.yml" ]] \
    && ! "${ansible_galaxy_bin}" collection list kubernetes.core >/dev/null 2>&1; then
    echo "Missing Ansible collection: kubernetes.core" >&2
    echo "Install repo-local Ansible collections with: make venv-collections" >&2
    exit 1
  fi

  # Bootstrap playbooks create /opt/ansible-venv, so they must run with the
  # system Python that exists before common finishes. All later Ansible phases
  # use the same remote venv via the generated linux_servers inventory overlay.
  case "${playbook}" in
    ansible/playbooks/01-bootstrap.yml|ansible/playbooks/04-bootstrap-clients.yml)
      use_remote_venv="false"
      ;;
  esac

  local ansible_args=(
    -i "${repo_root}/generated/ansible/inventory.yml"
    -e "@${repo_root}/generated/ansible/group_vars_all.yml"
  )

  if [[ "${use_remote_venv}" == "true" ]]; then
    mkdir -p "$(dirname "${remote_python_inventory}")"
    cat >"${remote_python_inventory}" <<YAML
all:
  children:
    linux_servers:
      vars:
        ansible_python_interpreter: "${remote_python_interpreter}"
YAML
    ansible_args+=(-i "${remote_python_inventory}")
  fi

  "${ansible_playbook_bin}" "${ansible_args[@]}" "${repo_root}/${playbook}"
}

kubespray_run() {
  local ansible_playbook_bin="${KUBESPRAY_ANSIBLE_PLAYBOOK_BIN:-ansible-playbook}"
  local kubespray_root="${repo_root}/kubernetes/kubespray"
  local kubespray_inventory="${repo_root}/generated/kubespray/install/hosts.yaml"

  load_env_file

  if [[ -x "${repo_root}/.venv-kubespray/bin/ansible-playbook" ]]; then
    ansible_playbook_bin="${repo_root}/.venv-kubespray/bin/ansible-playbook"
  elif [[ -x "${repo_root}/.venv-ansible/bin/ansible-playbook" ]]; then
    ansible_playbook_bin="${repo_root}/.venv-ansible/bin/ansible-playbook"
  fi

  export ANSIBLE_CONFIG="${kubespray_root}/ansible.cfg"
  export ANSIBLE_LOCAL_TEMP="${repo_root}/.ansible/tmp"
  mkdir -p "${ANSIBLE_LOCAL_TEMP}"
  export ANSIBLE_SSH_CONTROL_PATH_DIR="${repo_root}/.ansible/cp"
  mkdir -p "${ANSIBLE_SSH_CONTROL_PATH_DIR}"

  (
    cd "${kubespray_root}"
    "${ansible_playbook_bin}" \
      -i "${kubespray_inventory}" \
      cluster.yml \
      -b
  )
}

case "$phase" in
  render)
    python3 "${repo_root}/scripts/render-config.py"
    ;;
  terraform-init-all)
    ensure_generated
    terraform_init_all_phases
    ;;
  router-vm)
    ensure_generated
    terraform_apply "terraform/01-router" "generated/terraform/01-router.auto.tfvars.json"
    ;;
  router-config)
    ensure_generated
    terraform_apply "terraform/02-router-config" "generated/terraform/02-router-config.auto.tfvars.json"
    write_router_config_artifacts "terraform/02-router-config"
    ;;
  core-vms)
    ensure_generated
    terraform_apply "terraform/03-core-vms" "generated/terraform/03-core-vms.auto.tfvars.json"
    ;;
  segmented-vms)
    ensure_generated
    terraform_apply "terraform/04-segmented-vms" "generated/terraform/04-segmented-vms.auto.tfvars.json"
    ;;
  nexus-config)
    ensure_generated
    confirm_nexus_activation
    terraform_apply "terraform/05-nexus-config" "generated/terraform/05-nexus-config.auto.tfvars.json"
    ;;
  gitlab-config)
    ensure_generated
    confirm_gitlab_terraform_token
    terraform_apply "terraform/06-gitlab-config" "generated/terraform/06-gitlab-config.auto.tfvars.json"
    write_argocd_repo_creds_artifact "terraform/06-gitlab-config"
    ;;
  gitops-sync)
    ensure_generated
    load_env_file
    python3 "${repo_root}/scripts/sync-gitops-projects.py" \
      --config-dir config \
      --env-file .env
    ;;
  bootstrap-hosts|bootstrap-seed)
    ensure_generated
    ansible_run "ansible/playbooks/01-bootstrap.yml"
    ;;
  core-services)
    ensure_generated
    ansible_run "ansible/playbooks/02-core-services.yml"
    ;;
  bootstrap-clients)
    ensure_generated
    ansible_run "ansible/playbooks/04-bootstrap-clients.yml"
    ;;
  proxy-services)
    ensure_generated
    ansible_run "ansible/playbooks/03-reverse-proxies.yml"
    ;;
  gitops-bootstrap)
    ensure_generated
    ansible_run "ansible/playbooks/05-gitops-bootstrap.yml"
    ;;
  prepare-kubespray-install)
    ensure_generated
    python3 "${repo_root}/scripts/prepare_kubespray_install.py" \
      --config-dir config \
      --env-file .env
    ;;
  prepare-kubespray-files)
    ensure_generated
    python3 "${repo_root}/scripts/prepare_kubespray_files.py" \
      --config-dir config \
      --env-file .env
    ;;
  kubespray-install)
    ensure_generated
    python3 "${repo_root}/scripts/prepare_kubespray_install.py" \
      --config-dir config \
      --env-file .env
    kubespray_run
    ;;
  *)
    usage
    exit 1
    ;;
esac
