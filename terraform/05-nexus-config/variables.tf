variable "nexus_enabled" {
  type    = bool
  default = false
}

variable "domain" {
  type = string
}

variable "registry_fqdn" {
  type = string
}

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

variable "apt_fqdn" {
  type = string
}

variable "docker_fqdn" {
  type = string
}

variable "apt_proxy_repository_name" {
  type    = string
  default = "apt-arvan-proxy"
}

variable "apt_proxy_remote_url" {
  type    = string
  default = "http://mirror.arvancloud.ir/ubuntu"
}

variable "apt_distribution" {
  type    = string
  default = "ubuntu"
}

variable "docker_proxy_repository_name" {
  type    = string
  default = "docker-arvan-proxy"
}

variable "docker_proxy_remote_url" {
  type    = string
  default = "https://docker.arvancloud.ir"
}

variable "docker_proxy_http_port" {
  type    = number
  default = 5000
}

variable "docker_group_repository_name" {
  type    = string
  default = "docker-arvan-group"
}

variable "docker_group_http_port" {
  type    = number
  default = 5001
}
