# backend.tf
# FastAPI in a CONTAINER APP. Postgres is a managed server, see postgres.tf.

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
}

# ===== ENVIRONMENT =====
# The counterpart to our docker compose. No Log Analytics workspace, logs are streaming only.
# This subscription gets an EXPRESS environment even with the Consumption profile named.
# The profile is kept so plan stays quiet, since Azure reports it either way.
resource "azurerm_container_app_environment" "main" {
  name                = "cae-study-buddy"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location

  workload_profile {
    name                  = "Consumption"
    workload_profile_type = "Consumption"
  }
}

# ===== BACKEND =====
resource "azurerm_container_app" "backend" {
  name                         = "study-buddy-backend"
  resource_group_name          = azurerm_resource_group.main.name
  container_app_environment_id = azurerm_container_app_environment.main.id
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"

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
    # Exactly one replica: LanceDB lives in the container.
    # Zero would empty it, two would give two separate vector stores.
    min_replicas = 1
    max_replicas = 1

    container {
      name   = "backend"
      image  = local.backend_image
      cpu    = 1.0
      memory = "2Gi"

      # Same role as "environment:" in docker compose
      env {
        name  = "POSTGRES_HOST"
        value = azurerm_postgresql_flexible_server.main.fqdn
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

  # The image must be in the registry, the identity must be allowed to pull it,
  # and the database must exist before the backend starts using it
  depends_on = [
    terraform_data.images,
    azurerm_role_assignment.acr_pull,
    azurerm_postgresql_flexible_server_database.app,
    azurerm_postgresql_flexible_server_firewall_rule.azure_services,
  ]
}