terraform {
  required_version = ">= 1.5.0"

  required_providers {
    routeros = {
      source = "terraform-routeros/routeros"
    }
  }
}

locals {
  routeros_host = var.use_initial_host_for_bootstrap ? var.routeros_initial_host : var.routeros_host
}

provider "routeros" {
  hosturl  = "https://${local.routeros_host}"
  username = var.routeros_username
  password = var.routeros_password
  insecure = var.routeros_insecure
}
