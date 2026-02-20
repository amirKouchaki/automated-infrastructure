#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<USAGE
Usage: ./scripts/run-phase.sh render|tf01|tf02|tf03|tf04|tf05|ansible-bootstrap|ansible-core|ansible-proxies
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
    : "${ROUTEROS_PASSWORD:?Missing ROUTEROS_PASSWORD in .env or shell env}"
    export TF_VAR_routeros_password="${ROUTEROS_PASSWORD}"
  fi

  if [[ "${phase_dir}" == "terraform/03-core-vms" || "${phase_dir}" == "terraform/04-segmented-vms" ]]; then
    : "${SUDO_USER_PASSWORD:?Missing SUDO_USER_PASSWORD in .env or shell env}"
    export TF_VAR_sudo_user_password="${SUDO_USER_PASSWORD}"
  fi
}

ensure_generated() {
  echo "Rendering generated artifacts from config/*.yaml + .env"
  python3 "${repo_root}/scripts/render-config.py"
}

terraform_apply() {
  local phase_dir="$1"
  local var_file="$2"

  prepare_terraform_env "${phase_dir}"
  terraform -chdir="${repo_root}/${phase_dir}" init -input=false
  terraform -chdir="${repo_root}/${phase_dir}" apply -input=false -auto-approve -var-file="${repo_root}/${var_file}"
}

ansible_run() {
  local playbook="$1"
  ansible-playbook \
    -i "${repo_root}/generated/ansible/inventory.yml" \
    -e "@${repo_root}/generated/ansible/group_vars_all.yml" \
    "${repo_root}/${playbook}"
}

case "$phase" in
  render)
    python3 "${repo_root}/scripts/render-config.py"
    ;;
  tf01)
    ensure_generated
    terraform_apply "terraform/01-router" "generated/terraform/01-router.auto.tfvars.json"
    ;;
  tf02)
    ensure_generated
    terraform_apply "terraform/02-router-config" "generated/terraform/02-router-config.auto.tfvars.json"
    ;;
  tf03)
    ensure_generated
    terraform_apply "terraform/03-core-vms" "generated/terraform/03-core-vms.auto.tfvars.json"
    ;;
  tf04)
    ensure_generated
    terraform_apply "terraform/04-segmented-vms" "generated/terraform/04-segmented-vms.auto.tfvars.json"
    ;;
  tf05)
    ensure_generated
    terraform_apply "terraform/05-nexus-config" "generated/terraform/05-nexus-config.auto.tfvars.json"
    ;;
  ansible-bootstrap)
    ensure_generated
    ansible_run "ansible/playbooks/01-bootstrap.yml"
    ;;
  ansible-core)
    ensure_generated
    ansible_run "ansible/playbooks/02-core-services.yml"
    ;;
  ansible-proxies)
    ensure_generated
    ansible_run "ansible/playbooks/03-reverse-proxies.yml"
    ;;
  *)
    usage
    exit 1
    ;;
esac
