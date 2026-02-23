locals {
  nexus_status = var.nexus_enabled ? "enabled" : "disabled"
}

resource "terraform_data" "validate_nexus_inputs" {
  input = local.nexus_status

  lifecycle {
    precondition {
      condition     = !var.nexus_enabled || (var.nexus_url != null && length(trimspace(var.nexus_url)) > 0)
      error_message = "nexus_url must be set when nexus_enabled=true."
    }

    precondition {
      condition = (
        !var.nexus_enabled || (
          local.nexus_password != null && length(trimspace(local.nexus_password)) > 0
        )
      )
      error_message = "Set nexus_password (or nexus_password_file) when nexus_enabled=true."
    }
  }
}

data "nexus_security_ssl" "docker_upstream" {
  count = var.nexus_enabled ? 1 : 0

  host = local.docker_upstream_host
  port = 443
}

resource "nexus_security_ssl_truststore" "docker_upstream" {
  count = var.nexus_enabled ? 1 : 0

  pem = data.nexus_security_ssl.docker_upstream[0].pem
}

resource "nexus_repository_apt_proxy" "apt_arvan_proxy" {
  count = var.nexus_enabled ? 1 : 0

  name   = var.apt_proxy_repository_name
  online = true

  storage {
    blob_store_name                = "default"
    strict_content_type_validation = true
  }

  distribution = var.apt_distribution
  flat         = false

  proxy {
    remote_url       = var.apt_proxy_remote_url
    content_max_age  = -1
    metadata_max_age = 1440
  }

  negative_cache {
    enabled = false
    ttl     = 0
  }

  http_client {
    blocked    = false
    auto_block = true
    connection {
      use_trust_store = true
    }
  }

  depends_on = [terraform_data.validate_nexus_inputs]
}

resource "nexus_repository_docker_proxy" "docker_arvan_proxy" {
  count = var.nexus_enabled ? 1 : 0

  name   = var.docker_proxy_repository_name
  online = true

  docker {
    force_basic_auth = false
    v1_enabled       = false
    http_port        = var.docker_proxy_http_port
  }

  docker_proxy {
    index_type = "REGISTRY"
  }

  storage {
    blob_store_name                = "default"
    strict_content_type_validation = true
  }

  proxy {
    remote_url       = var.docker_proxy_remote_url
    content_max_age  = -1
    metadata_max_age = 1440
  }

  negative_cache {
    enabled = false
    ttl     = 0
  }

  http_client {
    blocked    = false
    auto_block = true
    connection {
      use_trust_store = true
    }
  }

  depends_on = [
    terraform_data.validate_nexus_inputs,
    nexus_security_ssl_truststore.docker_upstream,
  ]
}

resource "nexus_repository_docker_group" "docker_arvan_group" {
  count = var.nexus_enabled ? 1 : 0

  name   = var.docker_group_repository_name
  online = true

  docker {
    force_basic_auth = false
    v1_enabled       = false
    http_port        = var.docker_group_http_port
  }

  storage {
    blob_store_name                = "default"
    strict_content_type_validation = true
  }

  group {
    member_names = [nexus_repository_docker_proxy.docker_arvan_proxy[0].name]
  }

  depends_on = [nexus_repository_docker_proxy.docker_arvan_proxy]
}
