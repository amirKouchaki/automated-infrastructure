terraform {
  required_version = ">= 1.5.0"

  required_providers {
    nexus = {
      source = "datadrivers/nexus"
    }
  }
}

# Provider wiring scaffold only.
# Repository/user policy is intentionally deferred until user confirms desired Nexus model.
locals {
  nexus_password = var.nexus_password_file != null ? trimspace(file(var.nexus_password_file)) : null
}

provider "nexus" {
  url      = var.nexus_url
  username = var.nexus_username
  password = local.nexus_password
  insecure = var.nexus_insecure
}
