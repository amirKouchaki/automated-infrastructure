#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<USAGE
Usage:
  ./scripts/generate-wireguard-keypair.sh [--env-file <path>] [--print] [--force]

Defaults:
  --env-file .env

Examples:
  ./scripts/generate-wireguard-keypair.sh
  ./scripts/generate-wireguard-keypair.sh --env-file .env
  ./scripts/generate-wireguard-keypair.sh --print
  ./scripts/generate-wireguard-keypair.sh --force
USAGE
}

env_file=".env"
print_only="false"
force_overwrite="false"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --env-file)
      if [[ $# -lt 2 ]]; then
        usage
        exit 1
      fi
      env_file="$2"
      shift 2
      ;;
    --print)
      print_only="true"
      shift
      ;;
    --force)
      force_overwrite="true"
      shift
      ;;
    *)
      usage
      exit 1
      ;;
  esac
done

if [[ "${print_only}" != "true" ]]; then
  if [[ ! -f "${env_file}" ]]; then
    echo "ERROR: ${env_file} not found. Create it first (for example: cp .env.example .env)." >&2
    exit 1
  fi

  existing_keys=()
  for key in \
    WIREGUARD_ADMIN_SERVER_PRIVATE_KEY \
    WIREGUARD_ADMIN_SERVER_PUBLIC_KEY \
    WIREGUARD_ADMIN_CLIENT_PRIVATE_KEY \
    WIREGUARD_ADMIN_CLIENT_PUBLIC_KEY
  do
    existing_value="$(sed -n "s/^[[:space:]]*${key}=//p" "${env_file}" | head -n 1)"
    if [[ -n "${existing_value//[[:space:]]/}" ]]; then
      existing_keys+=("${key}")
    fi
  done

  if [[ "${#existing_keys[@]}" -gt 0 && "${force_overwrite}" != "true" ]]; then
    if [[ ! -t 0 ]]; then
      echo "ERROR: existing WireGuard keys found in ${env_file}. Refusing overwrite in non-interactive mode." >&2
      echo "Re-run with --force to overwrite existing keys." >&2
      exit 1
    fi

    echo "Existing WireGuard keys found in ${env_file}:"
    for key in "${existing_keys[@]}"; do
      echo "  - ${key}"
    done
    printf "Overwrite existing keys? [y/N]: "
    read -r answer
    answer="$(printf '%s' "${answer}" | tr '[:upper:]' '[:lower:]')"
    case "${answer}" in
      y|yes)
        ;;
      *)
        echo "Skipped key generation."
        exit 0
        ;;
    esac
  fi
fi

if command -v wg >/dev/null 2>&1; then
  server_private_key="$(wg genkey)"
  server_public_key="$(printf '%s' "${server_private_key}" | wg pubkey)"
  client_private_key="$(wg genkey)"
  client_public_key="$(printf '%s' "${client_private_key}" | wg pubkey)"
else
  python_bin="${WG_KEYGEN_PYTHON:-}"
  if [[ -z "${python_bin}" ]]; then
    if [[ -x ".venv-ansible/bin/python" ]]; then
      python_bin=".venv-ansible/bin/python"
    else
      python_bin="python3"
    fi
  fi

  generated_keys=()
  while IFS= read -r line; do
    generated_keys+=("${line}")
  done < <("${python_bin}" - <<'PY'
import base64
import sys

try:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import x25519
except Exception:
    print("ERROR: neither 'wg' nor python 'cryptography' keygen backend is available", file=sys.stderr)
    print("Hint: run 'make setup' or install wireguard-tools.", file=sys.stderr)
    sys.exit(1)

def make_pair():
    private_key = x25519.X25519PrivateKey.generate()
    public_key = private_key.public_key()
    private_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return (
        base64.b64encode(private_bytes).decode("ascii"),
        base64.b64encode(public_bytes).decode("ascii"),
    )

server_private, server_public = make_pair()
client_private, client_public = make_pair()
print(server_private)
print(server_public)
print(client_private)
print(client_public)
PY
)

  if [[ "${#generated_keys[@]}" -ne 4 ]]; then
    echo "ERROR: failed to generate WireGuard key pairs via python backend" >&2
    exit 1
  fi

  server_private_key="${generated_keys[0]}"
  server_public_key="${generated_keys[1]}"
  client_private_key="${generated_keys[2]}"
  client_public_key="${generated_keys[3]}"
fi

if [[ "${print_only}" == "true" ]]; then
  cat <<EOF
WIREGUARD_ADMIN_SERVER_PRIVATE_KEY=${server_private_key}
WIREGUARD_ADMIN_SERVER_PUBLIC_KEY=${server_public_key}
WIREGUARD_ADMIN_CLIENT_PRIVATE_KEY=${client_private_key}
WIREGUARD_ADMIN_CLIENT_PUBLIC_KEY=${client_public_key}
EOF
  exit 0
fi

upsert_env_key() {
  local key="$1"
  local value="$2"
  local file="$3"
  local tmp_file
  tmp_file="$(mktemp)"

  awk -v target_key="${key}" -v target_value="${value}" '
    BEGIN { replaced = 0 }
    $0 ~ "^[[:space:]]*" target_key "=" {
      print target_key "=" target_value
      replaced = 1
      next
    }
    { print }
    END {
      if (replaced == 0) {
        print target_key "=" target_value
      }
    }
  ' "${file}" > "${tmp_file}"

  mv "${tmp_file}" "${file}"
}

upsert_env_key "WIREGUARD_ADMIN_SERVER_PRIVATE_KEY" "${server_private_key}" "${env_file}"
upsert_env_key "WIREGUARD_ADMIN_SERVER_PUBLIC_KEY" "${server_public_key}" "${env_file}"
upsert_env_key "WIREGUARD_ADMIN_CLIENT_PRIVATE_KEY" "${client_private_key}" "${env_file}"
upsert_env_key "WIREGUARD_ADMIN_CLIENT_PUBLIC_KEY" "${client_public_key}" "${env_file}"

echo "Updated WireGuard admin key pairs in ${env_file}"
