variable "gitlab_base_url" {
  type = string

  validation {
    condition     = can(regex("^https?://", var.gitlab_base_url))
    error_message = "gitlab_base_url must start with http:// or https://."
  }
}

variable "gitlab_token" {
  type      = string
  sensitive = true

  validation {
    condition     = length(trimspace(var.gitlab_token)) > 0
    error_message = "gitlab_token must be set."
  }
}
