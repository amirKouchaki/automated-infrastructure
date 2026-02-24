terraform {
  required_version = ">= 1.5.0"

  required_providers {
    nexus = {
      source  = "datadrivers/nexus"
      version = "~> 2.7.0"
    }
  }
}

locals {
  nexus_password = (
    var.nexus_password != null ? trimspace(var.nexus_password) : (
      var.nexus_password_file != null ? trimspace(file(var.nexus_password_file)) : null
    )
  )
  nexus_url = var.nexus_url != null ? var.nexus_url : "http://127.0.0.1:8081"
}

provider "nexus" {
  url      = local.nexus_url
  username = var.nexus_username
  password = local.nexus_password != null ? local.nexus_password : "disabled"
  insecure = var.nexus_insecure
}
