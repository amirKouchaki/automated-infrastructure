output "argocd_gitlab_repo_creds_url" {
  value = "${trimsuffix(var.gitlab_base_url, "/")}/${local.gitops_project_group_full_path}"
}

output "argocd_gitlab_deploy_username" {
  value = var.argocd_deploy_token.username
}

output "argocd_gitlab_deploy_token" {
  value     = gitlab_group_deploy_token.argocd_repo_read.token
  sensitive = true
}
