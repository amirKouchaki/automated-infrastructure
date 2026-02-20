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
  default  = null
  nullable = true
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
