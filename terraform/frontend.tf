# frontend.tf
# Streamlit in a WEB APP, like dashboard.tf in our DW repo, ticket #91.
# The plan is the "machine", the web app is the app that runs on it.

# ===== APP SERVICE PLAN =====
# B1 is the smallest tier that reliably runs a container.
# It is billed per hour while it exists, so terraform destroy after the demo!
resource "azurerm_service_plan" "frontend" {
  name                = "asp-study-buddy-frontend"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  os_type             = "Linux"
  sku_name            = "B1"
}

# ===== WEB APP =====
# The name becomes <name>.azurewebsites.net, global across Azure, so the suffix.
resource "azurerm_linux_web_app" "frontend" {
  name                = "app-study-buddy-${var.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  service_plan_id     = azurerm_service_plan.frontend.id
  https_only          = true

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.apps.id]
  }

  site_config {
    # one replica that never sleeps, so the first click isn't slow
    always_on = true

    # pulls from the registry with the identity, no password
    container_registry_use_managed_identity       = true
    container_registry_managed_identity_client_id = azurerm_user_assigned_identity.apps.client_id

    # Streamlit talks to the browser over websockets
    websockets_enabled = true

    application_stack {
      # same image as local.frontend_image, without the registry in front
      docker_image_name   = replace(local.frontend_image, "${azurerm_container_registry.acr.login_server}/", "")
      docker_registry_url = "https://${azurerm_container_registry.acr.login_server}"
    }
  }

  app_settings = {
    # Streamlit listens on 8501
    WEBSITES_PORT = "8501"
    # the backend's public address, read by frontend/config.py
    API_URL = "https://${azurerm_container_app.backend.ingress[0].fqdn}"
    # the same key as the backend, so every call gets through (#94)
    API_KEY = var.app_env["API_KEY"]
  }

  lifecycle {
    # CD switches the web app to each new image. Without this, the next
    # terraform apply would put the old image_tag back and undo the deploy
    ignore_changes = [site_config[0].application_stack[0].docker_image_name]
  }

  # the image must be in the registry, and the identity must be allowed to pull it
  depends_on = [terraform_data.images, azurerm_role_assignment.acr_pull]
}

output "frontend_url" {
  description = "The Streamlit app. The first start pulls the image and takes a few minutes."
  value       = "https://${azurerm_linux_web_app.frontend.default_hostname}"
}