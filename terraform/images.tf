# images.tf
# Terraform BUILDS and PUSHES all three images itself, between the registry and the apps.
# REQUIRES that DOCKER DESKTOP IS RUNNING and that az login is done!
# One command PER provisioner so it works the same in CMD, PowerShell and Bash.

locals {
  backend_image  = "${azurerm_container_registry.acr.login_server}/study-buddy-backend:${var.image_tag}"
  frontend_image = "${azurerm_container_registry.acr.login_server}/study-buddy-frontend:${var.image_tag}"
  postgres_image = "${azurerm_container_registry.acr.login_server}/study-buddy-postgres:${var.image_tag}"
}

resource "terraform_data" "images" {
  # Runs again ONLY when the registry or the TAG changes. Bump image_tag AFTER a code change.
  triggers_replace = [azurerm_container_registry.acr.id, var.image_tag]

  # Docker gets a token for the registry from your az login, once.
  provisioner "local-exec" {
    command = "az acr login --name ${azurerm_container_registry.acr.name}"
  }

  # Build from the REPO ROOT, the same context as our docker-compose.yml.
  # linux/amd64 is what Azure runs, also when building on an ARM Mac.

  # ===== BACKEND: FastAPI =====
  provisioner "local-exec" {
    command     = "docker build --platform linux/amd64 -f docker/Dockerfile.backend -t ${local.backend_image} ."
    working_dir = "${path.module}/.."
  }

  provisioner "local-exec" {
    command = "docker push ${local.backend_image}"
  }

  # ===== FRONTEND: Streamlit =====
  provisioner "local-exec" {
    command     = "docker build --platform linux/amd64 -f docker/Dockerfile.frontend -t ${local.frontend_image} ."
    working_dir = "${path.module}/.."
  }

  provisioner "local-exec" {
    command = "docker push ${local.frontend_image}"
  }

  # ===== POSTGRES: postgres:18 with sql/schema.sql built in =====
  provisioner "local-exec" {
    command     = "docker build --platform linux/amd64 -f docker/Dockerfile.postgres -t ${local.postgres_image} ."
    working_dir = "${path.module}/.."
  }

  provisioner "local-exec" {
    command = "docker push ${local.postgres_image}"
  }
}