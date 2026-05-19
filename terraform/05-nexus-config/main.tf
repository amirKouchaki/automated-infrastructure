locals {
  docker_proxy_map = {
    for proxy in var.docker_proxies :
    proxy.name => proxy
  }
  helm_proxy_map = {
    for proxy in var.helm_proxies :
    proxy.name => proxy
  }
  raw_hosted_repository_map = {
    for repo_name in var.raw_hosted_repositories :
    repo_name => repo_name
  }
  security_realm_name_to_id = {
    "Local Authenticating Realm" = "NexusAuthenticatingRealm"
    "Local Authorizing Realm"    = "NexusAuthorizingRealm"
    "Docker Bearer Token Realm"  = "DockerToken"
    "Docker Token Realm"         = "DockerToken"
  }
  docker_token_realm_name = "DockerToken"
  current_active_security_realm_ids = distinct(compact([
    for realm in tolist(data.nexus_security_realms.current.active) :
    lookup(
      local.security_realm_name_to_id,
      try(realm.name, realm["name"], tostring(realm)),
      try(
        realm.id,
        realm["id"],
        lookup(local.security_realm_name_to_id, tostring(realm), tostring(realm))
      )
    )
  ]))
  active_security_realms_with_docker = (
    contains(local.current_active_security_realm_ids, local.docker_token_realm_name)
    ? local.current_active_security_realm_ids
    : concat(local.current_active_security_realm_ids, [local.docker_token_realm_name])
  )
}

resource "nexus_repository_raw_hosted" "raw_hosted_repositories" {
  for_each = local.raw_hosted_repository_map

  name   = each.value
  online = true

  storage {
    blob_store_name                = "default"
    strict_content_type_validation = true
  }

  depends_on = [terraform_data.validate_nexus_inputs]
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
    auto_block = false
    connection {
      use_trust_store = startswith(lower(var.apt_proxy_remote_url), "https://")
    }
  }

  depends_on = [terraform_data.validate_nexus_inputs]
}

resource "nexus_repository_pypi_proxy" "pip_proxy" {
  name   = var.pip_proxy_repository_name
  online = true

  storage {
    blob_store_name                = "default"
    strict_content_type_validation = true
  }

  proxy {
    remote_url       = var.pip_proxy_remote_url
    content_max_age  = -1
    metadata_max_age = 1440
  }

  negative_cache {
    enabled = false
    ttl     = 0
  }

  http_client {
    blocked    = false
    auto_block = false
    connection {
      use_trust_store = startswith(lower(var.pip_proxy_remote_url), "https://")
    }
  }

  depends_on = [terraform_data.validate_nexus_inputs]
}

resource "nexus_security_anonymous" "anonymous_access" {
  enabled = true
  user_id = "anonymous"

  depends_on = [terraform_data.validate_nexus_inputs]
}

data "nexus_security_realms" "current" {}

resource "nexus_security_realms" "active" {
  active = local.active_security_realms_with_docker

  depends_on = [terraform_data.validate_nexus_inputs]
}

resource "nexus_repository_docker_proxy" "docker_proxies" {
  for_each = local.docker_proxy_map

  name   = "docker-proxy-${each.value.name}"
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
    auto_block = false
    connection {
      use_trust_store = false
    }
  }

  depends_on = [
    terraform_data.validate_nexus_inputs,
  ]
}

resource "nexus_repository_helm_proxy" "helm_proxies" {
  for_each = local.helm_proxy_map

  name   = each.value.repository_name
  online = true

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
    auto_block = false
    # connection {
    #   use_trust_store = startswith(lower(each.value.remote_url), "https://")
    # }
  }

  depends_on = [
    terraform_data.validate_nexus_inputs,
  ]
}
