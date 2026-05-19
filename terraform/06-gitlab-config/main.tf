locals {
  managed_groups_by_id = {
    for group in var.gitlab_managed_groups : group.id => group
  }

  root_groups = {
    for id, group in local.managed_groups_by_id : id => group
    if try(group.parent_id, null) == null
  }

  child_groups = {
    for id, group in local.managed_groups_by_id : id => group
    if try(group.parent_id, null) != null
  }

  managed_group_resource_ids = merge(
    {
      for id, group in gitlab_group.root : id => group.id
    },
    {
      for id, group in gitlab_group.child : id => group.id
    },
  )

  gitops_project_namespace_id = local.managed_group_resource_ids[var.gitops_project_group_id]
  gitops_project_group        = local.managed_groups_by_id[var.gitops_project_group_id]
  gitops_project_group_full_path = try(local.gitops_project_group.parent_id, null) == null ? (
    local.gitops_project_group.path
    ) : (
    "${local.managed_groups_by_id[local.gitops_project_group.parent_id].path}/${local.gitops_project_group.path}"
  )
}

resource "terraform_data" "gitops_config_validation" {
  input = var.gitops_project_group_id

  lifecycle {
    precondition {
      condition     = contains(keys(local.managed_groups_by_id), var.gitops_project_group_id)
      error_message = "gitops_project_group_id must reference a configured gitlab_managed_groups id."
    }

    precondition {
      condition = alltrue([
        for group in values(local.child_groups) :
        contains(keys(local.root_groups), group.parent_id)
      ])
      error_message = "Child managed groups may only reference root groups in this version."
    }
  }
}

resource "gitlab_group" "root" {
  for_each = local.root_groups

  name             = each.value.name
  path             = each.value.path
  visibility_level = each.value.visibility_level
}

resource "gitlab_group" "child" {
  for_each = local.child_groups

  name             = each.value.name
  path             = each.value.path
  parent_id        = gitlab_group.root[each.value.parent_id].id
  visibility_level = each.value.visibility_level

  depends_on = [terraform_data.gitops_config_validation]
}

resource "gitlab_project" "gitops" {
  for_each = var.gitops_projects

  name             = each.value.name
  path             = each.value.path
  description      = each.value.description
  namespace_id     = local.gitops_project_namespace_id
  visibility_level = each.value.visibility_level

  depends_on = [terraform_data.gitops_config_validation]
}

data "gitlab_user" "gitops_platform_maintainer" {
  username = var.gitops_platform_maintainer_username
}

resource "gitlab_group_membership" "gitops_platform_maintainer" {
  group_id     = local.gitops_project_namespace_id
  user_id      = data.gitlab_user.gitops_platform_maintainer.id
  access_level = "maintainer"

  depends_on = [terraform_data.gitops_config_validation]
}

resource "gitlab_group_deploy_token" "argocd_repo_read" {
  group    = local.gitops_project_namespace_id
  name     = var.argocd_deploy_token.name
  username = var.argocd_deploy_token.username
  scopes   = var.argocd_deploy_token.scopes

  depends_on = [terraform_data.gitops_config_validation]
}
