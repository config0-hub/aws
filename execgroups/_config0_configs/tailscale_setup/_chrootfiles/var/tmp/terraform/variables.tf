variable "tailscale_tag" {
  description = "Tag to check in tagOwners, network grants and SSH rules."
  type        = string
}

variable "ssh_login" {
  description = "OS username the SSH accept rule must allow, for example ubuntu."
  type        = string
}
