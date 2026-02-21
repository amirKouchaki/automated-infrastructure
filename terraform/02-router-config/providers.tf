terraform {
  required_version = ">= 1.5.0"

  required_providers {
    routeros = {
      source = "terraform-routeros/routeros"
    }
  }
}

locals {
  routeros_host    = var.use_initial_host_for_bootstrap ? var.routeros_initial_host : var.routeros_host
  routeros_hosturl = "${var.routeros_scheme}://${local.routeros_host}:${var.routeros_port}"
}

provider "routeros" {
  hosturl  = local.routeros_hosturl
  username = var.routeros_username
  password = var.routeros_password
  insecure = var.routeros_insecure
}
