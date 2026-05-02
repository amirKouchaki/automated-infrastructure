terraform {
  required_version = ">= 1.5.0"

  required_providers {
    gitlab = {
      source  = "gitlabhq/gitlab"
      version = "= 18.11.0"
    }
  }
}

locals {
  gitlab_api_base_url = "${trimsuffix(var.gitlab_base_url, "/")}/api/v4/"
}

provider "gitlab" {
  base_url = local.gitlab_api_base_url
  token    = var.gitlab_token
}
