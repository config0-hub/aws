terraform {
  required_version = ">= 1.5"

  required_providers {
    tailscale = {
      source  = "tailscale/tailscale"
      version = "0.29.2"
    }
  }
}

# The engine loads the environment file from SSM and exports
# TAILSCALE_OAUTH_CLIENT_ID and TAILSCALE_OAUTH_CLIENT_SECRET for the provider.
# delete_device.py uses the same credentials on destroy.
provider "tailscale" {}
