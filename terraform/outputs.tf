# outputs.tf
# Values that Azure decides. Shown at the end of apply, or again with: terraform output
# frontend_url lives in frontend.tf.

output "backend_url" {
  description = "The FastAPI backend. /health is open, everything else needs the X-API-Key header."
  value       = "https://${azurerm_container_app.backend.ingress[0].fqdn}"
}

# ===== For the CD workflow: copy these into the repo's Actions variables =====

output "login_server" {
  description = "ACR_LOGIN_SERVER: the registry that Terraform and CD push the images to."
  value       = azurerm_container_registry.acr.login_server
}

output "resource_group" {
  description = "RESOURCE_GROUP: everything lives here. Delete it to remove everything."
  value       = azurerm_resource_group.main.name
}

output "backend_app" {
  description = "BACKEND_APP: the Container App that CD switches to each new backend image."
  value       = azurerm_container_app.backend.name
}

output "frontend_app" {
  description = "FRONTEND_APP: the Web App that CD switches to each new frontend image."
  value       = azurerm_linux_web_app.frontend.name
}