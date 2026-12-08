# providers.tf
# azurerm translates the resources in this folder into calls against Azure's API.

terraform {
  required_version = ">= 1.9"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 5.0"
    }
  }
}

provider "azurerm" {
  features {}

  # The subscription of whoever deploys, from terraform.tfvars.
  subscription_id = var.subscription_id
}