#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<USAGE
Usage: ./scripts/run-phase.sh <phase>

Terraform phases:
  router-vm | router-config | core-vms | segmented-vms | nexus-config

Ansible phases:
  core-services | ansible-core
  bootstrap-clients | ansible-clients
  bootstrap-hosts | bootstrap-seed | ansible-bootstrap | ansible-seed | proxy-services

Kubespray prep phases:
  prepare-kubespray-install
  prepare-kubespray-files

Utility:
  render

Legacy aliases (still supported):
  tf01 tf02 tf03 tf04 tf05 ansible-bootstrap ansible-seed ansible-core ansible-clients ansible-proxies
USAGE
}

if [[ $# -ne 1 ]]; then
  usage
  exit 1
fi

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
phase="$1"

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

terraform_apply() {
  local phase_dir="$1"
  local var_file="$2"
  local tf_dir="${repo_root}/${phase_dir}"
  local plan_dir="${repo_root}/generated/terraform-plans"
  local plan_file=""

  prepare_terraform_env "${phase_dir}"
  terraform -chdir="${tf_dir}" init -input=false

  mkdir -p "${plan_dir}"
  plan_file="$(mktemp "${plan_dir}/$(basename "${phase_dir}")-XXXXXX.tfplan")"

  terraform -chdir="${tf_dir}" plan \
    -input=false \
    -var-file="${repo_root}/${var_file}" \
    -out="${plan_file}"

  read -r -p "Apply this Terraform plan for ${phase_dir}? [y/N]: " reply
  case "${reply}" in
    y|Y|yes|YES)
      terraform -chdir="${tf_dir}" apply -input=false "${plan_file}"
      ;;
    *)
      rm -f "${plan_file}"
      echo "Aborted ${phase_dir} apply."
      exit 1
      ;;
  esac

  rm -f "${plan_file}"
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

ansible_run() {
  local playbook="$1"
  local ansible_playbook_bin="${ANSIBLE_PLAYBOOK_BIN:-ansible-playbook}"
  local root_ansible_config="${repo_root}/ansible.cfg"
  local repo_ansible_config="${repo_root}/ansible/ansible.cfg"

  load_env_file

  if [[ -x "${repo_root}/.venv-ansible/bin/ansible-playbook" ]]; then
    ansible_playbook_bin="${repo_root}/.venv-ansible/bin/ansible-playbook"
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

  "${ansible_playbook_bin}" \
    -i "${repo_root}/generated/ansible/inventory.yml" \
    -e "@${repo_root}/generated/ansible/group_vars_all.yml" \
    "${repo_root}/${playbook}"
}

case "$phase" in
  render)
    python3 "${repo_root}/scripts/render-config.py"
    ;;
  router-vm|tf01)
    ensure_generated
    terraform_apply "terraform/01-router" "generated/terraform/01-router.auto.tfvars.json"
    ;;
  router-config|tf02)
    ensure_generated
    terraform_apply "terraform/02-router-config" "generated/terraform/02-router-config.auto.tfvars.json"
    write_router_config_artifacts "terraform/02-router-config"
    ;;
  core-vms|tf03)
    ensure_generated
    terraform_apply "terraform/03-core-vms" "generated/terraform/03-core-vms.auto.tfvars.json"
    ;;
  segmented-vms|tf04)
    ensure_generated
    terraform_apply "terraform/04-segmented-vms" "generated/terraform/04-segmented-vms.auto.tfvars.json"
    ;;
  nexus-config|tf05)
    ensure_generated
    confirm_nexus_activation
    terraform_apply "terraform/05-nexus-config" "generated/terraform/05-nexus-config.auto.tfvars.json"
    ;;
  bootstrap-hosts|ansible-bootstrap|bootstrap-seed|ansible-seed)
    ensure_generated
    ansible_run "ansible/playbooks/01-bootstrap.yml"
    ;;
  core-services|ansible-core)
    ensure_generated
    ansible_run "ansible/playbooks/02-core-services.yml"
    ;;
  bootstrap-clients|ansible-clients)
    ensure_generated
    ansible_run "ansible/playbooks/04-bootstrap-clients.yml"
    ;;
  proxy-services|ansible-proxies)
    ensure_generated
    ansible_run "ansible/playbooks/03-reverse-proxies.yml"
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
  *)
    usage
    exit 1
    ;;
esac
