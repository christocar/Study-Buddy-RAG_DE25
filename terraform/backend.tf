# backend.tf
# FastAPI in a CONTAINER APP, with Postgres as a SIDECAR in the same app.
# The two containers share a network, so the backend reaches Postgres on localhost.

locals {
  # The keys from app_env the backend needs. plan STOPS if one is missing.
  backend_keys = [
    "ANTHROPIC_API_KEY",
    "GRUNDEN_API_KEY",
    "API_KEY",
    "LLM_MODEL",
    "POSTGRES_DB",
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
  ]

  # Logfire is optional: only the keys that are filled in are passed on.
  # Azure does not allow an empty secret.
  logfire_keys = [
    for key in ["LOGFIRE_TOKEN", "LOGFIRE_API_KEY"] : key
    if lookup(var.app_env, key, "") != ""
  ]

  all_backend_keys = concat(local.backend_keys, local.logfire_keys)

  # The keys the Postgres sidecar needs to create the database and its user
  postgres_keys = ["POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD"]
}

# ===== ENVIRONMENT =====
# The counterpart to our docker compose. No Log Analytics workspace, logs are streaming only.
resource "azurerm_container_app_environment" "main" {
  name                = "cae-study-buddy"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
}

# ===== BACKEND + POSTGRES =====
resource "azurerm_container_app" "backend" {
  name                         = "study-buddy-backend"
  resource_group_name          = azurerm_resource_group.main.name
  container_app_environment_id = azurerm_container_app_environment.main.id
  revision_mode                = "Single"

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.apps.id]
  }

  registry {
    server   = azurerm_container_registry.acr.login_server
    identity = azurerm_user_assigned_identity.apps.id
  }

  # EVERY key becomes a SECRET. Secret names allow lowercase letters and dashes ONLY.
  dynamic "secret" {
    for_each = toset(local.all_backend_keys)
    content {
      name  = lower(replace(secret.value, "_", "-"))
      value = var.app_env[secret.value]
    }
  }

  template {
    # Exactly one replica: Postgres and LanceDB live in the container.
    # Zero would empty them, two would give two separate databases.
    min_replicas = 1
    max_replicas = 1

    # ===== BACKEND: FastAPI on port 8000 =====
    container {
      name   = "backend"
      image  = local.backend_image
      cpu    = 1.0
      memory = "2Gi"

      # Same role as "environment:" in docker compose
      env {
        name  = "POSTGRES_HOST"
        value = "localhost"
      }
      env {
        name  = "POSTGRES_PORT"
        value = "5432"
      }
      env {
        name  = "LANCEDB_PATH"
        value = "/app/data/lancedb"
      }

      # The secrets as environment variables, with the same names as in .env
      dynamic "env" {
        for_each = toset(local.all_backend_keys)
        content {
          name        = env.value
          secret_name = lower(replace(env.value, "_", "-"))
        }
      }
    }

    # ===== POSTGRES: sidecar with schema.sql built in =====
    # No volume: the data is emptied when the app restarts, like LanceDB.
    container {
      name   = "postgres"
      image  = local.postgres_image
      cpu    = 0.5
      memory = "1Gi"

      dynamic "env" {
        for_each = toset(local.postgres_keys)
        content {
          name        = env.value
          secret_name = lower(replace(env.value, "_", "-"))
        }
      }
    }
  }

  # Public: the frontend Web App reaches the backend over the internet.
  # API_KEY (#94) protects every endpoint except /health.
  ingress {
    external_enabled = true
    target_port      = 8000

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  # CD swaps the backend image on merge to main.
  # Without this, the next terraform apply would switch it back to image_tag.
  lifecycle {
    ignore_changes = [template[0].container[0].image]
  }

  # The images must be in the registry, and the identity must be allowed to pull them
  depends_on = [terraform_data.images, azurerm_role_assignment.acr_pull]
}