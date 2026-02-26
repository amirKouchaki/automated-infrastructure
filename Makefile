# Homelab operator Makefile
#
# Recommended execution order:
#   1) make setup
#   2) make key-generate
#   3) make validate
#   4) make render
#   5) make router-vm
#   6) manual router bootstrap checkpoint
#   7) make router-config
#   8) make core-vms
#   9) make segmented-vms
#  10) make core-services
#  11) make proxy-services
#  12) make nexus-config
#  13) make bootstrap-clients
#  14) make kubespray-offline-list (optional)
#  15) make kubespray-offline-sync (optional)

SHELL := /bin/bash
.DEFAULT_GOAL := help

# Python/Ansible local tooling paths
VENV ?= .venv-ansible
PYTHON ?= python3
PIP := $(VENV)/bin/pip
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
	@echo "  5) make router-vm"
	@echo "  6) manual router checkpoint (discover DHCP IP if needed)"
	@echo "  7) make router-config"
	@echo "  8) make core-vms"
	@echo "  9) make segmented-vms"
	@echo " 10) make core-services"
	@echo " 11) make proxy-services"
	@echo " 12) make nexus-config"
	@echo " 13) make bootstrap-clients"
	@echo " 14) make kubespray-offline-list (optional)"
	@echo " 15) make kubespray-offline-sync (optional)"
	@echo ""
	@echo "Setup:"
	@echo "  setup                Create local venv + install Python deps + collections"
	@echo "  venv-create          Create ansible virtualenv"
	@echo "  venv-install         Install ansible Python dependencies"
	@echo "  venv-collections     Install ansible collections locally"
	@echo ""
	@echo "Config/Generate:"
	@echo "  validate             Validate config"
	@echo "  render               Render generated artifacts"
	@echo ""
	@echo "Terraform phase targets (human-readable):"
	@echo "  router-vm            Phase 01: create RouterOS VM"
	@echo "  router-config        Phase 02: configure RouterOS"
	@echo "  core-vms             Phase 03: create core Linux VMs (is_core=true)"
	@echo "  segmented-vms        Phase 04: create segmented Linux VMs (is_core=false)"
	@echo "  nexus-config         Phase 05: configure nexus apt/docker/raw repositories"
	@echo "  manual-router-checkpoint  Print first-time router bootstrap reminder"
	@echo ""
	@echo "Ansible phase targets (human-readable):"
	@echo "  core-services        Apply common/docker + bind9/nexus roles on seed hosts"
	@echo "  bootstrap-clients    Apply bind9+nexus mirror bootstrap to non-proxy Linux hosts"
	@echo "  proxy-services       Apply common/docker/traefik on reverse-proxy hosts"
	@echo "  ansible              Run service sequence (core-services -> proxy-services -> nexus-config -> clients)"
	@echo "  bootstrap-seed       Legacy alias for core-services"
	@echo "  bootstrap-hosts      Legacy alias for core-services"
	@echo "  (legacy aliases still work: tf01..tf05, ansible-bootstrap/seed/core/clients/proxies)"
	@echo ""
	@echo "Kubespray offline targets:"
	@echo "  kubespray-offline-list  Generate Kubespray offline files.list"
	@echo "  kubespray-offline-sync  Mirror Kubespray offline files.list artifacts to Nexus raw repo"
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
	ANSIBLE_COLLECTIONS_PATH=$(ANSIBLE_COLLECTIONS_PATH) $(ANSIBLE_GALAXY) collection install -r ansible/requirements.yml -p $(ANSIBLE_COLLECTIONS_PATH)

.PHONY: venv
venv: venv-install venv-collections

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

# -- Terraform phase aliases (backward compatibility) -------------------------
.PHONY: tf01 tf02 tf03 tf04 tf05
tf01: router-vm
tf02: router-config
tf03: core-vms
tf04: segmented-vms
tf05: nexus-config

# -- Ansible phases (primary names) -------------------------------------------
.PHONY: bootstrap-clients
# Bootstrap non-proxy client hosts with Nexus mirrors.
bootstrap-clients:
	./scripts/run-phase.sh bootstrap-clients

.PHONY: bootstrap-seed
# Backward-compatible alias for core services pipeline.
bootstrap-seed: core-services

.PHONY: bootstrap-hosts
# Backward-compatible alias for core services pipeline.
bootstrap-hosts: core-services

.PHONY: core-services
# Bootstrap seed hosts and deploy core services (bind9, nexus).
core-services:
	./scripts/run-phase.sh core-services

.PHONY: proxy-services
# Deploy reverse-proxy services (internal + DMZ).
proxy-services:
	./scripts/run-phase.sh proxy-services

.PHONY: kubespray-offline-list
# Generate Kubespray offline files.list from configured Kubespray submodule path.
kubespray-offline-list:
	./scripts/run-phase.sh kubespray-offline-list

.PHONY: kubespray-offline-sync
# Download and upload Kubespray offline file artifacts to configured Nexus raw repo endpoint.
kubespray-offline-sync:
	./scripts/run-phase.sh kubespray-offline-sync

.PHONY: ansible
# Run services/proxy/repo config/client sequence in strict order.
ansible:
	$(MAKE) core-services
	$(MAKE) proxy-services
	$(MAKE) nexus-config
	$(MAKE) bootstrap-clients

# -- Ansible phase aliases (backward compatibility) ---------------------------
.PHONY: ansible-bootstrap ansible-seed ansible-core ansible-clients ansible-proxies
ansible-bootstrap: core-services
ansible-seed: core-services
ansible-core: core-services
ansible-clients: bootstrap-clients
ansible-proxies: proxy-services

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
