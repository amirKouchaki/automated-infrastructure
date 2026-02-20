#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 || $# -gt 4 ]]; then
  echo "Usage: $0 <host> <port> [timeout_seconds] [interval_seconds]" >&2
  exit 1
fi

host="$1"
port="$2"
timeout="${3:-120}"
interval="${4:-2}"

end_time=$((SECONDS + timeout))

while (( SECONDS < end_time )); do
  if nc -z "$host" "$port" >/dev/null 2>&1; then
    echo "Service is reachable at ${host}:${port}"
    exit 0
  fi
  sleep "$interval"
done

echo "Timed out waiting for ${host}:${port} after ${timeout}s" >&2
exit 1
