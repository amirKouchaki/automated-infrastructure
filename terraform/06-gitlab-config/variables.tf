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

variable "gitlab_managed_groups" {
  type = list(object({
    id               = string
    name             = string
    path             = string
    parent_id        = optional(string)
    visibility_level = string
  }))

  validation {
    condition     = length(var.gitlab_managed_groups) > 0
    error_message = "gitlab_managed_groups must include at least one group."
  }

  validation {
    condition = length(var.gitlab_managed_groups) == length(toset([
      for group in var.gitlab_managed_groups : group.id
    ]))
    error_message = "gitlab_managed_groups ids must be unique."
  }

  validation {
    condition = alltrue([
      for group in var.gitlab_managed_groups :
      can(regex("^[a-z0-9]+(-[a-z0-9]+)*$", group.id))
      && can(regex("^[a-z0-9]+(-[a-z0-9]+)*$", group.path))
    ])
    error_message = "gitlab_managed_groups id and path values must be kebab-case."
  }

  validation {
    condition = alltrue([
      for group in var.gitlab_managed_groups :
      contains(["private", "internal", "public"], group.visibility_level)
    ])
    error_message = "gitlab_managed_groups visibility_level values must be one of: private, internal, public."
  }

  validation {
    condition = alltrue([
      for group in var.gitlab_managed_groups :
      try(group.parent_id, null) == null || contains([
        for candidate in var.gitlab_managed_groups : candidate.id
      ], group.parent_id)
    ])
    error_message = "gitlab_managed_groups parent_id values must reference another managed group id."
  }

  validation {
    condition = alltrue([
      for group in var.gitlab_managed_groups :
      try(group.parent_id, null) == null || length([
        for candidate in var.gitlab_managed_groups : candidate.id
        if candidate.id == group.parent_id && try(candidate.parent_id, null) == null
      ]) == 1
    ])
    error_message = "gitlab_managed_groups supports only one nested level for now; child groups must reference root groups."
  }
}

variable "gitops_project_group_id" {
  type = string

  validation {
    condition     = can(regex("^[a-z0-9]+(-[a-z0-9]+)*$", var.gitops_project_group_id))
    error_message = "gitops_project_group_id must be kebab-case."
  }
}

variable "gitops_platform_maintainer_username" {
  type = string

  validation {
    condition     = can(regex("^[A-Za-z0-9_.-]+$", var.gitops_platform_maintainer_username))
    error_message = "gitops_platform_maintainer_username may contain only letters, numbers, underscores, dots, and hyphens."
  }
}

variable "argocd_deploy_token" {
  type = object({
    name     = string
    username = string
    scopes   = list(string)
  })

  validation {
    condition     = length(trimspace(var.argocd_deploy_token.name)) > 0
    error_message = "argocd_deploy_token.name must be set."
  }

  validation {
    condition     = can(regex("^[A-Za-z0-9_.-]+$", var.argocd_deploy_token.username))
    error_message = "argocd_deploy_token.username may contain only letters, numbers, underscores, dots, and hyphens."
  }

  validation {
    condition     = contains(var.argocd_deploy_token.scopes, "read_repository")
    error_message = "argocd_deploy_token.scopes must include read_repository."
  }
}

variable "gitops_projects" {
  type = map(object({
    name             = string
    path             = string
    description      = string
    visibility_level = string
  }))

  validation {
    condition = alltrue([
      for project in values(var.gitops_projects) :
      can(regex("^[a-z0-9]+(-[a-z0-9]+)*$", project.name))
      && can(regex("^[a-z0-9]+(-[a-z0-9]+)*$", project.path))
    ])
    error_message = "gitops_projects name and path values must be kebab-case."
  }

  validation {
    condition = alltrue([
      for project in values(var.gitops_projects) :
      contains(["private", "internal", "public"], project.visibility_level)
    ])
    error_message = "gitops_projects visibility_level values must be one of: private, internal, public."
  }

}
