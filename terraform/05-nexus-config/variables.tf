variable "nexus_url" {
  type     = string
  default  = null
  nullable = true
}

variable "nexus_username" {
  type     = string
  default  = "admin"
  nullable = false
}

variable "nexus_password" {
  type      = string
  default   = null
  nullable  = true
  sensitive = true
}

variable "nexus_password_file" {
  type     = string
  default  = null
  nullable = true
}

variable "nexus_insecure" {
  type    = bool
  default = true
}

variable "apt_proxy_repository_name" {
  type = string

  validation {
    condition     = can(regex("^[a-z0-9]+(?:-[a-z0-9]+)*$", var.apt_proxy_repository_name))
    error_message = "apt_proxy_repository_name must be kebab-case (lowercase letters, numbers, hyphens)."
  }
}

variable "apt_proxy_remote_url" {
  type = string
}

variable "apt_distribution" {
  type = string
}

variable "pip_proxy_repository_name" {
  type = string

  validation {
    condition     = can(regex("^[a-z0-9]+(?:-[a-z0-9]+)*$", var.pip_proxy_repository_name))
    error_message = "pip_proxy_repository_name must be kebab-case (lowercase letters, numbers, hyphens)."
  }
}

variable "pip_proxy_remote_url" {
  type = string

  validation {
    condition     = can(regex("^https?://", var.pip_proxy_remote_url))
    error_message = "pip_proxy_remote_url must start with http:// or https://."
  }
}

variable "raw_hosted_repositories" {
  type = list(string)

  validation {
    condition = length(distinct([
      for repo in var.raw_hosted_repositories : repo
    ])) == length(var.raw_hosted_repositories)
    error_message = "raw_hosted_repositories names must be unique."
  }

  validation {
    condition = alltrue([
      for repo in var.raw_hosted_repositories :
      can(regex("^[a-z0-9]+(?:-[a-z0-9]+)*$", repo))
    ])
    error_message = "raw_hosted_repositories names must be kebab-case (lowercase letters, numbers, hyphens)."
  }
}

variable "docker_proxies" {
  type = list(object({
    name       = string
    http_port  = number
    index_type = string
    remote_url = string
  }))

  validation {
    condition = length(distinct([
      for proxy in var.docker_proxies : proxy.name
    ])) == length(var.docker_proxies)
    error_message = "docker_proxies names must be unique."
  }

  validation {
    condition = alltrue([
      for proxy in var.docker_proxies :
      can(regex("^[a-z0-9]+(?:-[a-z0-9]+)*$", proxy.name))
    ])
    error_message = "docker_proxies names must be kebab-case (lowercase letters, numbers, hyphens)."
  }

  validation {
    condition = length(distinct([
      for proxy in var.docker_proxies : proxy.http_port
    ])) == length(var.docker_proxies)
    error_message = "docker_proxies http_port values must be unique."
  }

  validation {
    condition = alltrue([
      for proxy in var.docker_proxies : proxy.http_port >= 1 && proxy.http_port <= 65535
    ])
    error_message = "docker_proxies http_port values must be in range 1..65535."
  }

  validation {
    condition = alltrue([
      for proxy in var.docker_proxies :
      can(regex("^https?://", proxy.remote_url))
    ])
    error_message = "docker_proxies remote_url values must start with http:// or https://."
  }
}

variable "helm_proxies" {
  type = list(object({
    name            = string
    repository_name = string
    remote_url      = string
  }))
  default = []

  validation {
    condition = length(distinct([
      for proxy in var.helm_proxies : proxy.name
    ])) == length(var.helm_proxies)
    error_message = "helm_proxies names must be unique."
  }

  validation {
    condition = alltrue([
      for proxy in var.helm_proxies :
      can(regex("^[a-z0-9]+(?:-[a-z0-9]+)*$", proxy.name))
    ])
    error_message = "helm_proxies names must be kebab-case (lowercase letters, numbers, hyphens)."
  }

  validation {
    condition = length(distinct([
      for proxy in var.helm_proxies : proxy.repository_name
    ])) == length(var.helm_proxies)
    error_message = "helm_proxies repository_name values must be unique."
  }

  validation {
    condition = alltrue([
      for proxy in var.helm_proxies :
      can(regex("^[a-z0-9]+(?:-[a-z0-9]+)*$", proxy.repository_name))
    ])
    error_message = "helm_proxies repository_name values must be kebab-case (lowercase letters, numbers, hyphens)."
  }

  validation {
    condition = alltrue([
      for proxy in var.helm_proxies :
      can(regex("^https?://", proxy.remote_url))
    ])
    error_message = "helm_proxies remote_url values must start with http:// or https://."
  }
}
