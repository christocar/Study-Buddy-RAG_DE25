# variables.tf
# Personal values have no default, so plan STOPS if one is missing.
# Everything else has a default that works for everyone.

# ===== PERSONAL - set in terraform.tfvars =====

variable "subscription_id" {
  description = "Your Azure subscription id: az account show --query id -o tsv"
  type        = string
}

variable "suffix" {
  description = "Your initials. Makes the registry and web app names UNIQUE across all of Azure."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]{2,6}$", var.suffix))
    error_message = "Suffix must be 2-6 lowercase letters or digits, for example \"cc\"."
  }
}

variable "app_env" {
  description = "The values from your .env. Each app only gets the keys it needs."
  type        = map(string)
  sensitive   = true
}

# ===== SHARED - the defaults work for everyone =====

variable "location" {
  description = "Azure region. Change it if your student subscription does NOT allow this one."
  type        = string
  default     = "norwayeast"
}

variable "resource_group_name" {
  description = "The resource group that owns everything else. Delete it to remove everything."
  type        = string
  default     = "rg-study-buddy"
}

variable "image_tag" {
  description = "Tag for all images. Bump it (v2, v3 ...) to rebuild and redeploy after a code change."
  type        = string
  default     = "v1"
}