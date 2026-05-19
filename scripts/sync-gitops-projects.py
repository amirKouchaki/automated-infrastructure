#!/usr/bin/env python3
"""Publish local GitOps project directories to managed GitLab repos."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit, urlunsplit

from env_loader import load_env_file, merged_env, render_env_templates
from simple_yaml import YamlParseError, safe_load


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Sync declared config/app.yaml GitOps projects to GitLab."
    )
    parser.add_argument("--config-dir", default="config", help="Config directory relative to repo root")
    parser.add_argument("--env-file", default=".env", help="Env file path relative to repo root")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print project mappings without creating commits or pushing.",
    )
    return parser.parse_args()


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def require_mapping(value: Any, field_name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{field_name} must be a mapping")
    return value


def require_string(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def require_string_list(value: Any, field_name: str) -> list[str]:
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a list")
    strings: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"{field_name}[{index}] must be a non-empty string")
        strings.append(item.strip())
    if not strings:
        raise ValueError(f"{field_name} must include at least one project")
    return strings


def load_app_config(
    root: Path,
    config_dir: str,
    env_file: str,
) -> tuple[dict[str, Any], dict[str, str]]:
    config_path = root / config_dir / "app.yaml"
    if not config_path.exists():
        raise FileNotFoundError(f"Missing config file: {config_path}")

    env_values = merged_env(load_env_file(root / env_file))
    rendered = render_env_templates(config_path.read_text(), env_values)
    try:
        loaded = safe_load(rendered)
    except YamlParseError as err:
        raise ValueError(f"YAML parse error in {config_path}: {err}") from err
    return require_mapping(loaded, "config/app.yaml"), env_values


def load_gitlab_base_url(root: Path) -> str:
    tfvars_path = root / "generated" / "terraform" / "06-gitlab-config.auto.tfvars.json"
    if not tfvars_path.exists():
        raise FileNotFoundError(
            "Missing generated GitLab tfvars. Run make render or make gitlab-config first."
        )
    with tfvars_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    return require_string(data.get("gitlab_base_url"), "generated gitlab_base_url").rstrip("/")


def resolve_group_path(groups: list[Any], gitops_group_id: str) -> str:
    groups_by_id: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(groups):
        group = require_mapping(item, f"gitlab.managed_groups[{index}]")
        group_id = require_string(group.get("id"), f"gitlab.managed_groups[{index}].id")
        groups_by_id[group_id] = group

    if gitops_group_id not in groups_by_id:
        raise ValueError(f"gitlab.gitops.project_group_id references unknown group id {gitops_group_id}")

    group = groups_by_id[gitops_group_id]
    group_path = require_string(group.get("path"), f"gitlab.managed_groups[{gitops_group_id}].path")
    parent_id = group.get("parent_id")
    if parent_id in (None, ""):
        return group_path

    parent_key = require_string(parent_id, f"gitlab.managed_groups[{gitops_group_id}].parent_id")
    if parent_key not in groups_by_id:
        raise ValueError(f"gitlab.managed_groups[{gitops_group_id}].parent_id is unknown: {parent_key}")
    parent_path = require_string(
        groups_by_id[parent_key].get("path"),
        f"gitlab.managed_groups[{parent_key}].path",
    )
    return f"{parent_path}/{group_path}"


def resolve_source_root(root: Path, source_path: str) -> Path:
    if Path(source_path).is_absolute():
        raise ValueError("gitlab.gitops.source_path must be repository-relative")
    resolved = (root / source_path).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as err:
        raise ValueError("gitlab.gitops.source_path must stay inside repository root") from err
    if not resolved.is_dir():
        raise FileNotFoundError(f"GitOps source path not found: {resolved}")
    return resolved


def authenticated_url(remote_url: str, token: str) -> str:
    parsed = urlsplit(remote_url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError(f"GitLab remote URL must use http(s): {remote_url}")
    if not parsed.hostname:
        raise ValueError(f"GitLab remote URL is missing a hostname: {remote_url}")

    host = parsed.hostname
    if parsed.port:
        host = f"{host}:{parsed.port}"
    netloc = f"oauth2:{quote(token, safe='')}@{host}"
    return urlunsplit((parsed.scheme, netloc, parsed.path, parsed.query, parsed.fragment))


def run_git(args: list[str], cwd: Path, token: str) -> None:
    result = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        check=False,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode == 0:
        return

    stdout = result.stdout.replace(token, "<GITLAB_TERRAFORM_TOKEN>")
    stderr = result.stderr.replace(token, "<GITLAB_TERRAFORM_TOKEN>")
    command = ("git " + " ".join(args)).replace(token, "<GITLAB_TERRAFORM_TOKEN>")
    raise RuntimeError(
        f"Command failed in {cwd}: {command}\n"
        f"stdout:\n{stdout}\n"
        f"stderr:\n{stderr}"
    )


def git_succeeds(args: list[str], cwd: Path, token: str) -> bool:
    result = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        check=False,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return result.returncode == 0


def copy_project(source: Path, destination: Path) -> None:
    for child in destination.iterdir():
        if child.name == ".git":
            continue
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()

    for child in source.iterdir():
        if child.name == ".git":
            continue
        target = destination / child.name
        if child.is_dir():
            shutil.copytree(child, target, symlinks=True)
        else:
            shutil.copy2(child, target)


def prepare_scratch(scratch: Path, auth_remote_url: str, token: str) -> None:
    if scratch.exists():
        shutil.rmtree(scratch)

    scratch_parent = scratch.parent
    scratch_parent.mkdir(parents=True, exist_ok=True)

    if git_succeeds(["ls-remote", "--exit-code", "--heads", auth_remote_url, "main"], scratch_parent, token):
        run_git(["clone", "--branch", "main", "--single-branch", auth_remote_url, str(scratch)], scratch_parent, token)
        return

    scratch.mkdir()
    run_git(["init"], scratch, token)
    run_git(["checkout", "-B", "main"], scratch, token)
    run_git(["remote", "add", "origin", auth_remote_url], scratch, token)


def sync_project(project: str, source: Path, scratch: Path, remote_url: str, token: str) -> None:
    auth_remote_url = authenticated_url(remote_url, token)
    prepare_scratch(scratch, auth_remote_url, token)
    run_git(["config", "user.name", "GitOps Sync"], scratch, token)
    run_git(["config", "user.email", "gitops-sync@example.invalid"], scratch, token)

    copy_project(source, scratch)
    run_git(["add", "-A"], scratch, token)
    if git_succeeds(["diff", "--cached", "--quiet"], scratch, token):
        print(f"{project} already up to date")
        return

    run_git(["commit", "-m", f"Sync GitOps project {project}"], scratch, token)
    try:
        run_git(["push", "origin", "main"], scratch, token)
    except RuntimeError as err:
        raise RuntimeError(
            f"Failed to push {project}. Ensure make gitlab-config has created the GitLab project "
            "and GITLAB_TERRAFORM_TOKEN can push to it.\n"
            f"{err}"
        ) from err


def main() -> int:
    args = parse_args()
    root = repo_root()

    app_config, env_values = load_app_config(root, args.config_dir, args.env_file)
    gitlab = require_mapping(app_config.get("gitlab"), "gitlab")
    gitops = require_mapping(gitlab.get("gitops"), "gitlab.gitops")
    managed_groups = gitlab.get("managed_groups")
    if not isinstance(managed_groups, list):
        raise ValueError("gitlab.managed_groups must be a list")

    gitops_group_id = require_string(gitops.get("project_group_id"), "gitlab.gitops.project_group_id")
    source_path = require_string(gitops.get("source_path"), "gitlab.gitops.source_path")
    projects = require_string_list(gitops.get("projects"), "gitlab.gitops.projects")

    base_url = load_gitlab_base_url(root)
    group_path = resolve_group_path(managed_groups, gitops_group_id)
    source_root = resolve_source_root(root, source_path)
    scratch_root = root / "generated" / "gitops-sync"

    token = env_values.get("GITLAB_TERRAFORM_TOKEN", "")
    if not args.dry_run and not token:
        raise ValueError("Missing GITLAB_TERRAFORM_TOKEN in .env or shell env")

    for project in projects:
        source = source_root / project
        if not source.is_dir():
            raise FileNotFoundError(f"Declared GitOps project directory is missing: {source}")
        remote_url = f"{base_url}/{group_path}/{project}.git"
        scratch = scratch_root / project

        if args.dry_run:
            print(f"{source.relative_to(root)} -> {remote_url}")
            continue

        print(f"Syncing {source.relative_to(root)} -> {remote_url}")
        sync_project(project, source, scratch, remote_url, token)

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as err:
        print(f"ERROR: {err}", file=sys.stderr)
        raise SystemExit(1)
