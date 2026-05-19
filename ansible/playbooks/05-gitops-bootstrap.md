# Playbook 05 - GitOps Bootstrap

## Target Groups

- `k8s_control_plane`

## Roles Invoked

- `argocd_gitops_bootstrap`

## Variables Required

- `generated/argocd/gitlab-repo-creds.yml`, produced by `make gitlab-config`
- Control-plane kubeconfig at `/etc/kubernetes/admin.conf`
- `gitlab.gitops.bootstrap.revision`, rendered from config
- `gitlab.gitops.bootstrap.argocd_project_name`, rendered from config
- `gitlab.gitops.bootstrap.argocd_chart_path`, rendered from config
- `gitlab.gitops.bootstrap.argocd_application_manifest_path`, rendered from config
- `gitlab.gitops.bootstrap.argocd_repo_creds_secret_name`, rendered from config
- Variables required by `argocd_gitops_bootstrap` defaults/overrides
- Remote Python virtualenv at `/opt/ansible-venv` on control-plane hosts

## Secret Flow

- `make gitlab-config` creates a GitLab group deploy token for `platform-gitops`.
- `scripts/run-phase.sh` writes the deploy token material to `generated/argocd/gitlab-repo-creds.yml`.
- This playbook verifies that file exists before invoking the role.
- This playbook reads the generated file on localhost with `no_log: true`.
- The role receives only resolved variables:
  - `argocd_gitops_bootstrap_repo_creds_url`
  - `argocd_gitops_bootstrap_deploy_username`
  - `argocd_gitops_bootstrap_deploy_token`
  - `argocd_gitops_bootstrap_sync_repo_url`
  - `argocd_gitops_bootstrap_application_manifest_url`
- The role applies an Argo CD `repo-creds` Secret in the `argocd` namespace.
- The Secret uses the GitLab group URL prefix so Argo CD can read private projects under `platform-gitops`.

## What It Changes

- Installs Argo CD once on the Kubernetes control plane through Helm.
- Installs configured CRDs before Argo CD.
- Creates the `argocd` namespace.
- Clones the configured Argo CD GitOps project and installs its wrapper chart.
- Applies Argo CD GitLab group repo credentials.
- Reads, validates, and applies the configured raw `argocd` Application manifest from the cloned GitOps checkout.
- Reads, validates, and applies the configured raw platform ApplicationSet manifest from the cloned GitOps checkout.

## Remote Python Interpreter

- `scripts/run-phase.sh` adds a generated inventory overlay that sets `ansible_python_interpreter` to `/opt/ansible-venv/bin/python` for `linux_servers`.
- Delegated localhost tasks keep the controller Python, so local preflight tasks do not try to use the remote venv path.
- The remote venv must include Python packages required by `kubernetes.core` modules, especially `kubernetes`, `PyYAML`, and `jsonpatch`.
- Create it on target hosts before running this playbook, for example:

```bash
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip
sudo python3 -m venv /opt/ansible-venv
sudo /opt/ansible-venv/bin/pip install kubernetes==33.1.0 PyYAML==6.0.2 jsonpatch==1.33
```

## Helm Repository Source

- Argo CD itself is installed from the configured GitOps project wrapper chart, not from a role-owned chart reference.
- Prometheus Operator uses the CRD-only `prometheus-operator-crds` Helm chart.
- Traefik CRDs are applied from the configured Traefik Helm chart repository.

## What It Does Not Change

- Does not use local `KUBECONFIG` or local generated Kubespray admin.conf.
- Does not create Traefik resources or Traefik secrets.
- Does not create Argo CD ingress resources.
- Does not install the Traefik controller or a monitoring stack.
- Does not construct the `argocd` Application or platform ApplicationSet from Ansible templates.
- Does not commit or render plaintext Kubernetes Secrets into GitOps projects.
