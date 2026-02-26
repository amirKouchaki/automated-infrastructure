#!/usr/bin/env python3
"""Kubespray offline file list/sync automation driven by config/*.yaml + .env."""

from __future__ import annotations

import argparse
import base64
import http.client
import shutil
import ssl
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, Tuple

from config_engine import ConfigValidationError, load_config_bundle, validate_and_normalize


def _log(message: str) -> None:
    print(message, flush=True)


def _format_size(num_bytes: int) -> str:
    gib = num_bytes / (1024 ** 3)
    if gib >= 1:
        return f"{gib:.1f} GiB"
    mib = num_bytes / (1024 ** 2)
    return f"{mib:.1f} MiB"


def _format_duration(seconds: float) -> str:
    total_seconds = int(round(seconds))
    minutes, secs = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours > 0:
        return f"{hours}h {minutes}m {secs}s"
    if minutes > 0:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Kubespray offline file tooling")
    parser.add_argument(
        "--config-dir",
        default="config",
        help="Path to config directory (default: config)",
    )
    parser.add_argument(
        "--env-file",
        default=".env",
        help="Path to env file relative to repo root (default: .env)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("list", help="Generate Kubespray offline files.list")

    sync_parser = subparsers.add_parser("sync", help="Sync files.list artifacts to Nexus raw repository")
    sync_parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite files on destination and refresh local cache downloads",
    )

    return parser.parse_args()


def _auth_header(username: str, password: str) -> str:
    token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    return f"Basic {token}"


def _request_url(
    method: str,
    url: str,
    username: str,
    password: str,
    body: bytes | None = None,
    content_type: str | None = None,
) -> Tuple[int, bytes]:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme for request: {url}")
    host = parsed.netloc
    path = parsed.path or "/"
    if parsed.query:
        path = f"{path}?{parsed.query}"

    headers = {
        "Authorization": _auth_header(username, password),
    }
    if content_type is not None:
        headers["Content-Type"] = content_type
    if body is not None:
        headers["Content-Length"] = str(len(body))

    if parsed.scheme == "https":
        conn = http.client.HTTPSConnection(host, context=ssl.create_default_context(), timeout=60)
    else:
        conn = http.client.HTTPConnection(host, timeout=60)
    try:
        conn.request(method=method, url=path, body=body, headers=headers)
        response = conn.getresponse()
        data = response.read()
        return response.status, data
    finally:
        conn.close()


def _remote_exists(url: str, username: str, password: str) -> bool:
    status, _ = _request_url("HEAD", url, username, password)
    if status == 404:
        return False
    if 200 <= status < 300:
        return True
    raise RuntimeError(f"HEAD {url} failed with status {status}")


def _upload_file(url: str, local_path: Path, username: str, password: str) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme for upload: {url}")
    host = parsed.netloc
    path = parsed.path or "/"
    if parsed.query:
        path = f"{path}?{parsed.query}"

    headers = {
        "Authorization": _auth_header(username, password),
        "Content-Type": "application/octet-stream",
        "Content-Length": str(local_path.stat().st_size),
    }

    if parsed.scheme == "https":
        conn = http.client.HTTPSConnection(host, context=ssl.create_default_context(), timeout=300)
    else:
        conn = http.client.HTTPConnection(host, timeout=300)

    with local_path.open("rb") as body_file:
        try:
            conn.putrequest("PUT", path)
            for key, value in headers.items():
                conn.putheader(key, value)
            conn.endheaders()

            while True:
                chunk = body_file.read(1024 * 1024)
                if not chunk:
                    break
                conn.send(chunk)

            response = conn.getresponse()
            status = response.status
            body = response.read()
        finally:
            conn.close()

    if status not in (200, 201, 204):
        message = body.decode("utf-8", errors="replace")
        raise RuntimeError(f"PUT {url} failed with status {status}: {message}")


def _download_file(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=300) as response:
        with destination.open("wb") as destination_file:
            shutil.copyfileobj(response, destination_file, length=1024 * 1024)


def _get_source_size(url: str) -> int | None:
    request = urllib.request.Request(url, method="HEAD")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            content_length = response.headers.get("Content-Length")
            if content_length is None:
                return None
            content_length = content_length.strip()
            if not content_length.isdigit():
                return None
            return int(content_length)
    except Exception:
        return None


def _download_with_verification(
    url: str,
    destination: Path,
    expected_size: int | None,
    max_attempts: int = 3,
) -> int:
    attempt = 0
    while attempt < max_attempts:
        attempt += 1
        _download_file(url, destination)
        actual_size = destination.stat().st_size

        if expected_size is None or actual_size == expected_size:
            return actual_size

        if attempt < max_attempts:
            _log(
                f"check: size mismatch after download (expected {_format_size(expected_size)}, got {_format_size(actual_size)}), retrying"
            )
            try:
                destination.unlink()
            except FileNotFoundError:
                pass

    raise RuntimeError(
        f"download verification failed: expected {_format_size(expected_size)} after {max_attempts} attempts"
    )


def _load_normalized(args: argparse.Namespace) -> Tuple[Path, Dict[str, Any], Dict[str, str]]:
    repo_root = Path(__file__).resolve().parents[1]
    try:
        raw, env_values = load_config_bundle(
            repo_root,
            config_dir=args.config_dir,
            env_file=args.env_file,
        )
        normalized = validate_and_normalize(raw, env_values)
    except (FileNotFoundError, ValueError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        raise SystemExit(1) from err
    except ConfigValidationError as err:
        print(err.format_message(), file=sys.stderr)
        raise SystemExit(1) from err
    return repo_root, normalized, env_values


def _resolve_settings(repo_root: Path, normalized: Dict[str, Any]) -> Dict[str, Any]:
    offline_cfg = normalized["kubespray"]["offline"]
    submodule_path = (repo_root / offline_cfg["submodule_path"]).resolve()
    files_list_path = (submodule_path / offline_cfg["files_list_relative_path"]).resolve()
    cache_dir = (repo_root / offline_cfg["cache_dir"]).resolve()
    files_repo_base_url = f"{offline_cfg['files_repo_scheme']}://{offline_cfg['files_repo_host']}"

    return {
        "submodule_path": submodule_path,
        "files_list_path": files_list_path,
        "cache_dir": cache_dir,
        "files_repo_base_url": files_repo_base_url,
    }


def command_list(args: argparse.Namespace) -> int:
    repo_root, normalized, _ = _load_normalized(args)
    settings = _resolve_settings(repo_root, normalized)

    generate_list_script = settings["submodule_path"] / "contrib/offline/generate_list.sh"
    if not generate_list_script.exists():
        _log(f"ERROR: Kubespray generate_list.sh not found: {generate_list_script}")
        return 1

    _log(f"Generating files list from {settings['submodule_path']}")
    subprocess.run(
        ["bash", str(generate_list_script)],
        cwd=str(settings["submodule_path"]),
        check=True,
    )
    _log(f"Generated files list: {settings['files_list_path']}")
    return 0


def command_sync(args: argparse.Namespace) -> int:
    repo_root, normalized, env_values = _load_normalized(args)
    settings = _resolve_settings(repo_root, normalized)
    started_at = time.monotonic()

    username = env_values.get("NEXUS_ADMIN_USERNAME", "admin")
    password = env_values.get("NEXUS_ADMIN_PASSWORD", "")
    if not password.strip():
        _log("ERROR: NEXUS_ADMIN_PASSWORD must be set in .env or shell environment.")
        return 1

    files_list_path: Path = settings["files_list_path"]
    if not files_list_path.exists():
        _log(f"ERROR: files list not found: {files_list_path} (run kubespray-offline-list first).")
        return 1

    cache_dir: Path = settings["cache_dir"]
    files_repo_base_url = settings["files_repo_base_url"].rstrip("/")

    _log(
        "Sync start: "
        f"list={files_list_path} "
        f"cache={cache_dir} "
        f"destination={files_repo_base_url} "
        f"mode={'force' if args.force else 'skip-existing'}"
    )

    total = 0
    skipped = 0
    uploaded = 0
    downloaded = 0
    downloaded_bytes = 0
    uploaded_bytes = 0

    lines = files_list_path.read_text().splitlines()
    urls: list[str] = []
    for raw_line in lines:
        url = raw_line.strip()
        if not url or url.startswith("#"):
            continue
        urls.append(url)

    total = len(urls)
    _log(f"Found {total} URL(s) in files list")

    for index, url in enumerate(urls, start=1):
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.path:
            _log(f"ERROR: Invalid URL in files list: {url}")
            return 1

        relative_path = f"{parsed.netloc}/{parsed.path.lstrip('/')}"
        local_path = cache_dir / relative_path
        destination_url = f"{files_repo_base_url}/{relative_path}"
        _log(f"==== [{index}/{total}] {relative_path} ====")

        if not args.force:
            if _remote_exists(destination_url, username, password):
                skipped += 1
                _log("result: skipped (already exists on destination)")
                _log("")
                continue

        source_size = _get_source_size(url)
        local_exists = local_path.exists()
        should_download = args.force or not local_exists

        if local_exists and source_size is not None and not args.force:
            cached_size = local_path.stat().st_size
            if cached_size != source_size:
                _log(
                    f"check: cached file size mismatch (expected {_format_size(source_size)}, got {_format_size(cached_size)}), redownloading"
                )
                should_download = True

        if should_download:
            if source_size is None:
                _log("step: downloading (size: unknown)")
            else:
                _log(f"step: downloading ({_format_size(source_size)})")
            file_size = _download_with_verification(url, local_path, source_size)
            downloaded += 1
            downloaded_bytes += file_size
        else:
            file_size = local_path.stat().st_size
            _log(f"step: using cache ({_format_size(file_size)})")

        _log("step: uploading to Nexus")
        _upload_file(destination_url, local_path, username, password)
        uploaded += 1
        uploaded_bytes += file_size
        _log(f"result: success ({_format_size(file_size)} / {file_size} bytes uploaded)")
        _log("")

    elapsed = time.monotonic() - started_at
    _log(
        "Sync done: "
        f"total={total}, uploaded={uploaded}, skipped={skipped}, downloaded={downloaded}, "
        f"downloaded_size={_format_size(downloaded_bytes)}, uploaded_size={_format_size(uploaded_bytes)}, "
        f"duration={_format_duration(elapsed)}"
    )
    return 0


def main() -> int:
    args = parse_args()
    if args.command == "list":
        return command_list(args)
    if args.command == "sync":
        return command_sync(args)
    print(f"ERROR: unsupported command {args.command}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
