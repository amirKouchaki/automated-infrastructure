locals {
  docker_proxy_map = {
    for proxy in var.docker_proxies :
    proxy.name => proxy
  }
  docker_upstream_hosts = toset([
    for proxy in var.docker_proxies :
    split("/", trimprefix(proxy.remote_url, "https://"))[0]
    if startswith(lower(proxy.remote_url), "https://")
  ])
}

resource "terraform_data" "validate_nexus_inputs" {
  input = "enabled"

  lifecycle {
    precondition {
      condition     = var.nexus_url != null && length(trimspace(var.nexus_url)) > 0
      error_message = "nexus_url must be set."
    }

    precondition {
      condition     = local.nexus_password != null && length(trimspace(local.nexus_password)) > 0
      error_message = "Set nexus_password (or nexus_password_file)."
    }
  }
}

resource "nexus_repository_apt_proxy" "apt_arvan_proxy" {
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
      use_trust_store = startswith(lower(var.apt_proxy_remote_url), "https://")
    }
  }

  depends_on = [terraform_data.validate_nexus_inputs]
}

resource "nexus_security_anonymous" "anonymous_access" {
  enabled = true
  user_id = "anonymous"

  depends_on = [terraform_data.validate_nexus_inputs]
}

data "nexus_security_ssl" "docker_upstreams" {
  for_each = local.docker_upstream_hosts

  host = each.value
  port = 443
}

resource "nexus_security_ssl_truststore" "docker_upstreams" {
  for_each = data.nexus_security_ssl.docker_upstreams

  pem = each.value.pem
}

resource "nexus_repository_docker_proxy" "docker_proxies" {
  for_each = local.docker_proxy_map

  name   = "docker_proxy_${each.value.name}"
  online = true

  docker {
    force_basic_auth = false
    v1_enabled       = false
    http_port        = each.value.http_port
  }

  docker_proxy {
    index_type = each.value.index_type
  }

  storage {
    blob_store_name                = "default"
    strict_content_type_validation = true
  }

  proxy {
    remote_url       = each.value.remote_url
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
      use_trust_store = startswith(lower(each.value.remote_url), "https://")
    }
  }

  depends_on = [
    terraform_data.validate_nexus_inputs,
    nexus_security_ssl_truststore.docker_upstreams,
  ]
}
