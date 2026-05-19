# Homelab operator Makefile
#
# Recommended execution order:
#   1) make setup
#   2) make key-generate
#   3) make validate
#   4) make render
#   5) make terraform-init-all (optional)
#   6) make router-vm
#   7) manual router bootstrap checkpoint
#   8) make router-config
#   9) make core-vms
#  10) make segmented-vms
#  11) make bootstrap-seed
#  12) make core-services
#  13) make proxy-services
#  14) make nexus-config
#  15) make gitlab-config
#  16) make gitops-sync
#  17) make bootstrap-clients
#  18) make prepare-kubespray-install (optional)
#  19) make prepare-kubespray-files (optional)
#  20) make kubespray-venv (once, before kubespray-install)
#  21) make kubespray-install
#  22) make gitops-bootstrap

SHELL := /bin/bash
.DEFAULT_GOAL := help

# Python/Ansible local tooling paths
VENV ?= .venv-ansible
KUBESPRAY_VENV ?= .venv-kubespray
PYTHON ?= python3
PIP := $(VENV)/bin/pip
KUBESPRAY_PIP := $(KUBESPRAY_VENV)/bin/pip
ANSIBLE_GALAXY := $(VENV)/bin/ansible-galaxy
ANSIBLE_COLLECTIONS_PATH := $(CURDIR)/.ansible/collections

# Mark non-file targets so make always executes them.
.PHONY: help
help:
	@echo "Execution order:"
	@echo "  1) make setup"
	@echo "  2) make key-generate"
	@echo "  3) make validate"
	@echo "  4) make render"
	@echo "  5) make terraform-init-all (optional)"
	@echo "  6) make router-vm"
	@echo "  7) manual router checkpoint (discover DHCP IP if needed)"
	@echo "  8) make router-config"
	@echo "  9) make core-vms"
	@echo " 10) make segmented-vms"
	@echo " 11) make bootstrap-seed"
	@echo " 12) make core-services"
	@echo " 13) make proxy-services"
	@echo " 14) make nexus-config"
	@echo " 15) make gitlab-config"
	@echo " 16) make gitops-sync"
	@echo " 17) make bootstrap-clients"
	@echo " 18) make prepare-kubespray-install (optional)"
	@echo " 19) make prepare-kubespray-files (optional)"
	@echo " 20) make kubespray-venv (once, before kubespray-install)"
	@echo " 21) make kubespray-install"
	@echo " 22) make gitops-bootstrap"
	@echo ""
	@echo "Setup:"
	@echo "  setup                Create local venv + install Python deps + collections"
	@echo "  venv-create          Create ansible virtualenv"
	@echo "  venv-install         Install ansible Python dependencies"
	@echo "  venv-collections     Install ansible collections locally"
	@echo "  kubespray-venv       Create isolated Kubespray venv + install Kubespray Python deps"
	@echo ""
	@echo "Config/Generate:"
	@echo "  validate             Validate config"
	@echo "  render               Render generated artifacts"
	@echo ""
	@echo "Terraform phase targets (human-readable):"
	@echo "  router-vm            Phase 01: create RouterOS VM (plan + confirmation prompt)"
	@echo "  router-config        Phase 02: configure RouterOS (plan + confirmation prompt)"
	@echo "  core-vms             Phase 03: create core Linux VMs (plan + confirmation prompt)"
	@echo "  segmented-vms        Phase 04: create segmented Linux VMs (plan + confirmation prompt)"
	@echo "  nexus-config         Phase 05: configure Nexus repos (plan + confirmation prompt)"
	@echo "  gitlab-config        Phase 06: configure GitLab provider skeleton (plan + confirmation prompt)"
	@echo "  terraform-init-all   Render + terraform init for all discovered phase roots under terraform/"
	@echo "  manual-router-checkpoint  Print first-time router bootstrap reminder"
	@echo ""
	@echo "GitOps targets:"
	@echo "  gitops-sync          Publish local GitOps project directories to GitLab"
	@echo "  gitops-bootstrap     Install Argo CD once and hand off to self-managed GitOps"
	@echo ""
	@echo "Ansible phase targets (human-readable):"
	@echo "  bootstrap-seed       Apply common/docker roles on core Linux hosts only"
	@echo "  bootstrap-hosts      Alias for bootstrap-seed"
	@echo "  core-services        Apply bind9/nexus/gitlab service roles (no common/docker)"
	@echo "  proxy-services       Apply traefik role on reverse-proxy hosts (no common/docker)"
	@echo "  bootstrap-clients    Apply bind9+nexus mirror bootstrap to non-core Linux hosts"
	@echo "  ansible              Run service sequence (bootstrap-seed -> core-services -> proxy-services -> nexus-config -> gitlab-config -> clients)"
	@echo ""
	@echo "Kubespray offline targets:"
	@echo "  prepare-kubespray-install Generate Kubespray install inventory under generated/kubespray/install"
	@echo "  prepare-kubespray-files  Generate Kubespray files.list and mirror files to Nexus raw repo"
	@echo "  kubespray-install        Generate inventory and run Kubespray cluster.yml"
	@echo ""
	@echo "Utilities:"
	@echo "  fmt                  Terraform fmt"
	@echo "  key-generate         Generate and write WireGuard admin keys into .env (asks before overwrite)"
	@echo "  wireguard-keys       Alias for key-generate"
	@echo "  all                  validate + render"

# -- Setup --------------------------------------------------------------------
.PHONY: setup
setup: venv

.PHONY: venv-create
# Create isolated tooling environment for Ansible/Python dependencies.
venv-create:
	$(PYTHON) -m venv $(VENV)

.PHONY: venv-install
# Install Python dependencies used by playbooks and helper scripts.
venv-install: venv-create
	$(PIP) install --upgrade pip setuptools wheel
	$(PIP) install -r ansible/requirements.txt

.PHONY: venv-collections
# Install required Ansible collections into project-local path.
venv-collections: venv-install
	mkdir -p $(ANSIBLE_COLLECTIONS_PATH)
	mkdir -p .ansible/tmp
	ANSIBLE_LOCAL_TEMP=$(CURDIR)/.ansible/tmp ANSIBLE_COLLECTIONS_PATH=$(ANSIBLE_COLLECTIONS_PATH) $(ANSIBLE_GALAXY) collection install -r ansible/requirements.yml -p $(ANSIBLE_COLLECTIONS_PATH)

.PHONY: venv
venv: venv-install venv-collections

.PHONY: kubespray-venv-create
# Create isolated tooling environment for Kubespray dependencies.
kubespray-venv-create:
	$(PYTHON) -m venv $(KUBESPRAY_VENV)

.PHONY: kubespray-venv-install
# Install Python dependencies required by the vendored Kubespray checkout.
kubespray-venv-install: kubespray-venv-create
	$(KUBESPRAY_PIP) install --upgrade pip setuptools wheel
	$(KUBESPRAY_PIP) install -r kubernetes/kubespray/requirements.txt

.PHONY: kubespray-venv
kubespray-venv: kubespray-venv-install

# -- Config and generation -----------------------------------------------------
.PHONY: validate
# Validate full merged config (.env + config/*.yaml).
validate:
	python3 scripts/validate-config.py

.PHONY: render
# Regenerate all outputs under generated/.
render:
	python3 scripts/render-config.py

# -- Terraform phases (primary names) -----------------------------------------
.PHONY: router-vm
# Phase 01: provision RouterOS VM in Proxmox.
router-vm:
	./scripts/run-phase.sh router-vm

.PHONY: router-config
# Phase 02: apply RouterOS baseline networking configuration.
router-config:
	./scripts/run-phase.sh router-config

.PHONY: core-vms
# Phase 03: provision Linux VMs flagged as is_core=true.
core-vms:
	./scripts/run-phase.sh core-vms

.PHONY: segmented-vms
# Phase 04: provision Linux VMs flagged as is_core=false.
segmented-vms:
	./scripts/run-phase.sh segmented-vms

.PHONY: nexus-config
# Phase 05: configure nexus apt/docker/raw repositories.
nexus-config:
	./scripts/run-phase.sh nexus-config

.PHONY: gitlab-config
# Phase 06: configure GitLab through the Terraform provider.
gitlab-config:
	./scripts/run-phase.sh gitlab-config

.PHONY: gitops-sync
# Publish local GitOps project directories to GitLab.
gitops-sync:
	./scripts/run-phase.sh gitops-sync

.PHONY: terraform-init-all
# Render config and initialize all terraform phase roots discovered under terraform/.
terraform-init-all:
	./scripts/run-phase.sh terraform-init-all

.PHONY: manual-router-checkpoint
# Manual checkpoint between router-vm and router-config.
manual-router-checkpoint:
	@echo ""
	@echo "Manual checkpoint required before phase 02:"
	@echo "  1) Discover RouterOS DHCP IP manually (WinBox/MAC neighbor list)."
	@echo "  2) If static 192.168.1.202 is not reachable yet, set:"
	@echo "     ROUTEROS_INITIAL_HOST_IP=<discovered-ip>"
	@echo "     ROUTEROS_USE_INITIAL_HOST_FOR_BOOTSTRAP=true"
	@echo "  3) Run: make router-config && make core-vms && make segmented-vms"
	@echo "  4) After static IP is configured, set:"
	@echo "     ROUTEROS_USE_INITIAL_HOST_FOR_BOOTSTRAP=false"
	@echo "  5) If Terraform cannot connect on :443, set REST transport env:"
	@echo "     ROUTEROS_PROVIDER_SCHEME=http|https"
	@echo "     ROUTEROS_PROVIDER_PORT=<rest-port>"
	@echo ""

# -- Ansible phases (primary names) -------------------------------------------
.PHONY: bootstrap-clients
# Bootstrap non-proxy client hosts with Nexus mirrors.
bootstrap-clients:
	./scripts/run-phase.sh bootstrap-clients

.PHONY: bootstrap-seed
# Bootstrap core Linux hosts with common/docker roles.
bootstrap-seed:
	./scripts/run-phase.sh bootstrap-seed

.PHONY: bootstrap-hosts
# Backward-compatible alias for bootstrap-seed.
bootstrap-hosts: bootstrap-seed

.PHONY: core-services
# Deploy core services (bind9, nexus, gitlab) without bootstrap roles.
core-services:
	./scripts/run-phase.sh core-services

.PHONY: proxy-services
# Deploy reverse-proxy services (Traefik only).
proxy-services:
	./scripts/run-phase.sh proxy-services

.PHONY: prepare-kubespray-install
# Generate Kubespray install inventory from static vars + mapped endpoint overrides.
prepare-kubespray-install:
	./scripts/run-phase.sh prepare-kubespray-install

.PHONY: prepare-kubespray-files
# Generate Kubespray offline files.list and mirror files to configured Nexus raw repo endpoint.
prepare-kubespray-files:
	./scripts/run-phase.sh prepare-kubespray-files

.PHONY: kubespray-install
# Generate Kubespray install inventory and run Kubespray cluster.yml.
kubespray-install:
	./scripts/run-phase.sh kubespray-install

.PHONY: gitops-bootstrap
# Bootstrap Argo CD once, then apply its self-management Application.
gitops-bootstrap:
	./scripts/run-phase.sh gitops-bootstrap

.PHONY: ansible
# Run services/proxy/repo config/client sequence in strict order.
ansible:
	$(MAKE) bootstrap-seed
	$(MAKE) core-services
	$(MAKE) proxy-services
	$(MAKE) nexus-config
	$(MAKE) gitlab-config
	$(MAKE) bootstrap-clients

# -- Convenience ----------------------------------------------------------------
.PHONY: all
all: validate render

.PHONY: fmt
fmt:
	terraform fmt -recursive

.PHONY: key-generate
# Generate WireGuard server/client key pairs and write/update .env keys (interactive overwrite prompt).
key-generate:
	./scripts/generate-wireguard-keypair.sh --env-file .env

.PHONY: wireguard-keys
# Backward-compatible alias.
wireguard-keys: key-generate
