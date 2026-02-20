locals {
  nexus_status = var.nexus_enabled ? "enabled" : "disabled"
}

# No repository or user resources are created in baseline.
# This phase only verifies provider wiring and input availability.
