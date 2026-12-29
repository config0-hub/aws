variable "hostname" {
  description = "Hostname the agent server used to join the tailnet."
  type        = string
}

variable "tailscale_tag" {
  description = "Required tag on the matching device, for example tag:config0."
  type        = string
}
