# postgres.tf
# Postgres as a managed Azure service. Our first plan, a sidecar next to the backend,
# does not work: this subscription only gets EXPRESS Container Apps environments,
# and express supports neither sidecars nor TCP. Unlike the sidecar, the data stays
# when the backend restarts.

locals {
  # Postgres is restricted for this student subscription in norwayeast, where
  # everything else lives. italynorth is one of the subscription's allowed regions.
  # The backend reaches it over the internet with a password and TLS, so the
  # region only adds a few milliseconds per query.
  postgres_location = "denmarkeast"
}

resource "azurerm_postgresql_flexible_server" "main" {
  # The name becomes <name>.postgres.database.azure.com, global across Azure, so the suffix.
  name                = "psql-study-buddy-dk-${var.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = local.postgres_location

  version    = "17"
  sku_name   = "B_Standard_B1ms" # the smallest burstable size
  storage_mb = 32768

  administrator_login    = var.app_env["POSTGRES_USER"]
  administrator_password = var.app_env["POSTGRES_PASSWORD"]

  # Reached over the internet, protected by the password and the firewall rule below
  public_network_access_enabled = true

  lifecycle {
    # Azure picks an availability zone. Without this, every plan would want to change it.
    ignore_changes = [zone]
  }
}

# The database the app uses, same name as POSTGRES_DB
resource "azurerm_postgresql_flexible_server_database" "app" {
  name      = var.app_env["POSTGRES_DB"]
  server_id = azurerm_postgresql_flexible_server.main.id
  charset   = "UTF8"
  collation = "en_US.utf8"
}

# 0.0.0.0 is Azure's way of saying "let in other Azure services", such as our backend
resource "azurerm_postgresql_flexible_server_firewall_rule" "azure_services" {
  name             = "allow-azure-services"
  server_id        = azurerm_postgresql_flexible_server.main.id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "0.0.0.0"
}