#!/usr/bin/env python3
"""Generate Kubespray files.list, download locally, rsync to nexus temp, then upload to Nexus raw repo."""

from __future__ import annotations

import argparse
import os
import random
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

from config_engine import ConfigValidationError, load_config_bundle, validate_and_normalize


SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Prepare Kubespray offline files and upload missing entries to Nexus raw repository."
    )
    parser.add_argument("--config-dir", default="config", help="Config directory path (default: config)")
    parser.add_argument("--env-file", default=".env", help="Env file path relative to repo root (default: .env)")
    return parser.parse_args()


def shell_quote(value: str) -> str:
    return shlex.quote(value)


def run_local(
    cmd: List[str],
    *,
    cwd: Path | None = None,
    env: Dict[str, str] | None = None,
    capture_output: bool = False,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        env=env,
        text=True,
        check=True,
        capture_output=capture_output,
    )


def run_ssh(ssh_target: str, remote_cmd: str, *, capture_output: bool = False) -> subprocess.CompletedProcess[str]:
    return run_local(["ssh", ssh_target, remote_cmd], capture_output=capture_output)


def try_parse_int(value: str) -> int | None:
    text = value.strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def get_source_content_length(source_url: str) -> int | None:
    cmd = [
        "sh",
        "-lc",
        (
            f"curl -fsSLI {shell_quote(source_url)} "
            "| tr -d '\\r' "
            "| awk 'tolower($1)==\"content-length:\" {v=$2+0; if (v>0) print v}' "
            "| tail -n 1"
        ),
    ]
    try:
        result = run_local(cmd, capture_output=True)
    except subprocess.CalledProcessError:
        return None
    return try_parse_int(result.stdout)


def get_local_file_size(local_file_path: Path) -> int | None:
    if not local_file_path.exists():
        return None
    if not local_file_path.is_file():
        return None
    try:
        size = local_file_path.stat().st_size
    except OSError:
        return None
    if size < 0:
        return None
    return size


def get_remote_file_size(ssh_target: str, remote_file_path: str) -> int | None:
    cmd = ["test", "-f", remote_file_path]
    try:
        run_ssh(ssh_target, " ".join(shell_quote(part) for part in cmd))
    except subprocess.CalledProcessError:
        return None
    size_cmd = f"stat -c %s {shell_quote(remote_file_path)}"
    try:
        result = run_ssh(ssh_target, size_cmd, capture_output=True)
    except subprocess.CalledProcessError:
        return None
    value = try_parse_int(result.stdout)
    if value is None:
        return None
    return value


def require_non_empty_string(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing required value: {field_name}")
    return value.strip()


def map_kubespray_arch_to_ansible_arch(target_arch: str) -> str:
    mapping = {
        "amd64": "x86_64",
        "arm64": "aarch64",
        "arm": "armv7l",
        "ppc64le": "ppc64le",
        "s390x": "s390x",
    }
    if target_arch not in mapping:
        raise ValueError(f"Unsupported kubespray.offline.target_arch: {target_arch}")
    return mapping[target_arch]


def resolve_nexus_target(normalized: Dict[str, object]) -> Tuple[str, str]:
    vms = normalized["vms"]  # type: ignore[index]
    candidates = [vm for vm in vms if "nexus" in vm.get("ansible_groups", [])]
    if len(candidates) != 1:
        raise ValueError(f"Expected exactly one VM in nexus group, found {len(candidates)}")
    vm = candidates[0]
    user = require_non_empty_string(
        normalized["defaults"].get("sudo_user"),  # type: ignore[index]
        "defaults.sudo_user",
    )
    ip = require_non_empty_string(vm.get("ip"), "nexus VM ip")
    return user, ip


def collect_file_entries(files_list_path: Path) -> List[Tuple[str, str]]:
    if not files_list_path.exists():
        raise FileNotFoundError(f"files.list not found: {files_list_path}")
    entries: List[Tuple[str, str]] = []
    for raw_line in files_list_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if not SCHEME_RE.match(line):
            raise ValueError(f"Invalid URL in files.list: {line}")
        relative = SCHEME_RE.sub("", line, count=1).lstrip("/")
        if not relative:
            raise ValueError(f"Invalid URL in files.list (empty relative path): {line}")
        entries.append((line, relative))
    if not entries:
        raise ValueError(f"No URLs found in files.list: {files_list_path}")
    return entries


def main() -> int:
    args = parse_args()
    repo_root = Path(__file__).resolve().parents[1]

    try:
        raw, env_values = load_config_bundle(
            repo_root,
            config_dir=args.config_dir,
            env_file=args.env_file,
        )
        normalized = validate_and_normalize(raw, env_values)
    except (ConfigValidationError, FileNotFoundError, ValueError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1

    offline_cfg = normalized["kubespray"]["offline"]  # type: ignore[index]
    submodule_path = require_non_empty_string(offline_cfg.get("submodule_path"), "kubespray.offline.submodule_path")
    files_list_relative_path = require_non_empty_string(
        offline_cfg.get("files_list_relative_path"),
        "kubespray.offline.files_list_relative_path",
    )
    target_arch = require_non_empty_string(
        offline_cfg.get("target_arch"),
        "kubespray.offline.target_arch",
    ).lower()
    try:
        ansible_arch = map_kubespray_arch_to_ansible_arch(target_arch)
    except ValueError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1
    repository_name = require_non_empty_string(
        offline_cfg.get("files_raw_repository_name"),
        "kubespray.offline.files_raw_repository_name",
    )
    target_port = offline_cfg.get("files_target_port")
    if not isinstance(target_port, int) or not (1 <= target_port <= 65535):
        print("ERROR: Missing/invalid kubespray.offline.files_target_port", file=sys.stderr)
        return 1

    nexus_password = str(env_values.get("NEXUS_ADMIN_PASSWORD", "")).strip()
    if not nexus_password:
        print("ERROR: NEXUS_ADMIN_PASSWORD must be set in .env or shell env.", file=sys.stderr)
        return 1
    nexus_username = str(env_values.get("NEXUS_ADMIN_USERNAME", "admin")).strip() or "admin"

    kubespray_root = (repo_root / submodule_path).resolve()
    files_list_path = kubespray_root / files_list_relative_path

    print("step: generating Kubespray files.list")
    print(f"step: target architecture is {target_arch} (ansible_architecture={ansible_arch}, ansible_system=Linux)")
    list_env = os.environ.copy()
    list_env.update({str(k): str(v) for k, v in env_values.items()})
    list_env.pop("ANSIBLE_VAULT_IDENTITY_LIST", None)
    list_env.pop("ANSIBLE_VAULT_PASSWORD_FILE", None)
    list_env["ANSIBLE_CONFIG"] = str(kubespray_root / "ansible.cfg")
    try:
        run_local(
            [
                "./contrib/offline/generate_list.sh",
                "-e",
                f"image_arch={target_arch}",
                "-e",
                f"host_architecture={target_arch}",
                "-e",
                f"ansible_architecture={ansible_arch}",
                "-e",
                "ansible_system=Linux",
            ],
            cwd=kubespray_root,
            env=list_env,
        )
    except subprocess.CalledProcessError as err:
        if err.stderr:
            print(err.stderr, file=sys.stderr)
        print("ERROR: failed to generate Kubespray files.list", file=sys.stderr)
        return err.returncode or 1

    try:
        entries = collect_file_entries(files_list_path)
    except (FileNotFoundError, ValueError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1

    try:
        nexus_user, nexus_ip = resolve_nexus_target(normalized)
    except ValueError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1

    ssh_target = f"{nexus_user}@{nexus_ip}"
    local_download_root = repo_root / "generated/kubespray"
    remote_temp_root = "/tmp/ai-homelab-kubespray-files/upload-temp"
    remote_stage_dir = f"{remote_temp_root}/run-{int(time.time())}-{random.randint(1000, 9999)}"
    credentials = f"{nexus_username}:{nexus_password}"

    print(f"step: downloading files locally to {local_download_root}")
    local_download_root.mkdir(parents=True, exist_ok=True)

    downloaded_count = 0
    cached_count = 0
    uploaded_count = 0
    skipped_count = 0
    total = len(entries)

    for index, (source_url, relative_path) in enumerate(entries, start=1):
        print(f"[{index}/{total}] downloading {relative_path}")
        local_file_path = local_download_root / relative_path
        local_file_path.parent.mkdir(parents=True, exist_ok=True)
        expected_size = get_source_content_length(source_url)
        cached_size = get_local_file_size(local_file_path)
        download_needed = cached_size is None or cached_size <= 0
        if expected_size is not None:
            if cached_size != expected_size:
                download_needed = True
                if cached_size is not None:
                    print(
                        f"  step: cached file size mismatch ({cached_size} != {expected_size}), redownloading"
                    )
            else:
                download_needed = False
                print(f"  step: using cache (size validated: {expected_size})")
        elif cached_size is not None:
            download_needed = False
            print("  step: using cache (no source size header)")

        if download_needed:
            tmp_file_path = local_file_path.with_suffix(local_file_path.suffix + ".part")
            download_cmd = [
                "curl",
                "-fL",
                "--retry",
                "3",
                "--connect-timeout",
                "30",
                "--max-time",
                "7200",
                "-o",
                str(tmp_file_path),
                source_url,
            ]
            try:
                run_local(download_cmd)
            except subprocess.CalledProcessError as err:
                if err.stderr:
                    print(err.stderr, file=sys.stderr)
                print(f"ERROR: failed download/cache step for {source_url}", file=sys.stderr)
                return err.returncode or 1
            tmp_file_path.replace(local_file_path)
            downloaded_count += 1

            if expected_size is not None:
                downloaded_size = get_local_file_size(local_file_path)
                if downloaded_size != expected_size:
                    print(
                        f"ERROR: downloaded file size mismatch ({downloaded_size} != {expected_size}) for {source_url}",
                        file=sys.stderr,
                    )
                    return 1
        else:
            cached_count += 1

    print(f"step: local download phase complete (downloaded={downloaded_count}, cache={cached_count})")
    print(f"step: using nexus host {ssh_target}")

    try:
        run_ssh(ssh_target, f"mkdir -p {shell_quote(remote_stage_dir)}")
    except subprocess.CalledProcessError as err:
        if err.stderr:
            print(err.stderr, file=sys.stderr)
        print("ERROR: failed to prepare remote temp directory", file=sys.stderr)
        return err.returncode or 1

    print("step: rsyncing local files to nexus temp")
    rsync_cmd = [
        "rsync",
        "-az",
        "--delete",
        f"{str(local_download_root)}/",
        f"{ssh_target}:{remote_stage_dir}/",
    ]
    try:
        run_local(rsync_cmd)
    except subprocess.CalledProcessError as err:
        if err.stderr:
            print(err.stderr, file=sys.stderr)
        print("ERROR: rsync to nexus temp failed", file=sys.stderr)
        return err.returncode or 1

    try:
        print("step: uploading files from nexus temp to nexus raw repository")
        for index, (_, relative_path) in enumerate(entries, start=1):
            print(f"[{index}/{total}] uploading {relative_path}")
            destination_url = f"http://127.0.0.1:{target_port}/repository/{repository_name}/{relative_path}"
            remote_file_path = f"{remote_stage_dir}/{relative_path}"

            head_cmd = (
                f"curl -sS -u {shell_quote(credentials)} -o /dev/null -w '%{{http_code}}' "
                f"-I {shell_quote(destination_url)}"
            )
            try:
                head_result = run_ssh(ssh_target, head_cmd, capture_output=True)
                http_status = head_result.stdout.strip()
            except subprocess.CalledProcessError as err:
                if err.stderr:
                    print(err.stderr, file=sys.stderr)
                print("ERROR: failed destination HEAD check", file=sys.stderr)
                return err.returncode or 1

            if http_status == "200":
                skipped_count += 1
                print("  step: skipping (already exists in Nexus)")
                continue
            if http_status != "404":
                print(f"ERROR: unexpected destination status {http_status} for {destination_url}", file=sys.stderr)
                return 1

            remote_cached_size = get_remote_file_size(ssh_target, remote_file_path)
            if remote_cached_size is None or remote_cached_size <= 0:
                print(f"ERROR: missing file on nexus temp before upload: {remote_file_path}", file=sys.stderr)
                return 1

            print("  step: uploading")
            upload_cmd = (
                f"curl -sS --fail -u {shell_quote(credentials)} -X PUT "
                f"--upload-file {shell_quote(remote_file_path)} {shell_quote(destination_url)} "
                f"-o /dev/null"
            )
            try:
                run_ssh(ssh_target, upload_cmd)
            except subprocess.CalledProcessError as err:
                if err.stderr:
                    print(err.stderr, file=sys.stderr)
                print(f"ERROR: failed upload step for {destination_url}", file=sys.stderr)
                return err.returncode or 1

            uploaded_count += 1
            print("  step: uploaded")
    finally:
        print("step: cleaning up nexus temp")
        try:
            run_ssh(ssh_target, f"rm -rf {shell_quote(remote_stage_dir)}")
        except subprocess.CalledProcessError:
            # Cleanup failure should not fail an otherwise successful sync.
            print(f"WARNING: failed to cleanup remote temp dir {remote_stage_dir}", file=sys.stderr)

    print("done:")
    print(f"  total: {total}")
    print(f"  downloaded-local: {downloaded_count}")
    print(f"  used-local-cache: {cached_count}")
    print(f"  uploaded: {uploaded_count}")
    print(f"  skipped: {skipped_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
