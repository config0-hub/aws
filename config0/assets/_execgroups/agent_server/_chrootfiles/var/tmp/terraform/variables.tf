variable "hostname" {
  description = "The server's hostname; also names its role, instance profile, security group and queue."
  type        = string
}

variable "aws_default_region" {
  description = "AWS region for the agent server."
  type        = string
}

variable "subnet_id" {
  description = "Subnet ID for the server. A private subnet needs a default IPv4 route to a target other than an internet gateway."
  type        = string
}

variable "public_subnet" {
  description = "The public-subnet option: the server gets a public address and the NAT egress check is skipped."
  type        = bool
  default     = false
}

variable "key_parameter_paths" {
  description = "Comma-delimited SSM parameter paths of the named key sets the instance may read, never a prefix."
  type        = string
}

variable "done_prefix" {
  description = "S3 prefix for this server's done markers, including the trailing slash. The instance role can write but not read these objects."
  type        = string
}

variable "artifact_prefix" {
  description = "S3 prefix for reading briefs and writing artifacts, including the trailing slash. Null omits this permission."
  type        = string
  default     = null
}

variable "tailscale_join_parameter_path" {
  description = "The tailscale_join set's SSM parameter path the server reads at boot to join the tailnet (null: no Tailscale, no join in the user data)."
  type        = string
  default     = null
}

variable "t3_enabled" {
  description = "Install T3 Code at first boot and expose it privately through Tailscale Serve."
  type        = bool
  default     = false
}

variable "t3_chat_enabled" {
  description = "Run T3 on loopback for Config0 order chat only."
  type        = bool
  default     = false
}

variable "ovis_chat_enabled" {
  description = "Run Ovis and Herdr locally for Config0 order chat only."
  type        = bool
  default     = false
}

variable "tailscale_tag" {
  description = "The tag the server joins the tailnet with, e.g. tag:config0 (Tailscale on only)."
  type        = string
  default     = null
}

variable "ssh_key_name" {
  description = "The key pair for the port 22 option (null: no key pair)."
  type        = string
  default     = null
}

variable "ssh_cidr" {
  description = "CIDR allowed to reach SSH on port 22. Null leaves all inbound ports closed."
  type        = string
  default     = null
}

variable "instance_type" {
  description = "EC2 instance type. The plan accepts only t3.micro."
  type        = string
  default     = "t3.micro"
}

variable "disktype" {
  description = "EBS volume type for the root block device."
  type        = string
  default     = "gp2"
}

variable "disksize" {
  description = "Size of the root EBS volume in GiB."
  type        = number
  default     = 20
}

variable "ami_filter" {
  description = "Name pattern for selecting the newest matching HVM image."
  type        = string
  default     = "ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"
}

variable "ami_owner" {
  description = "AWS account ID of the AMI owner. The default is Canonical."
  type        = string
  default     = "099720109477" # Canonical
}

variable "cloud_tags" {
  description = "Additional tags for resources that support tagging."
  type        = map(string)
  default     = {}
}

variable "daemon_pkg_url" {
  description = "Presigned URL the server uses to download the runner daemon at first boot."
  type        = string
}

variable "prune_age_days" {
  description = "The runner daemon's worktree pruning age in days (CONFIG0_AGENT_PRUNE_AGE_DAYS)."
  type        = number
}

variable "max_concurrent" {
  description = "The orders the runner daemon runs at once (null: one per two vCPUs)."
  type        = number
  default     = null
}

variable "claude_version" {
  description = "The Claude Code release npm installs (@anthropic-ai/claude-code); the daemon needs 2.1.277 or later."
  type        = string
  default     = "2.1.332"
}

variable "pi_package" {
  description = "The npm package of the pi coding agent CLI."
  type        = string
  default     = "@earendil-works/pi-coding-agent"
}

variable "pi_version" {
  description = "The pi release npm installs; 1.10.0 is the first with openai/gpt-6.3-astra in the model catalog."
  type        = string
  default     = "1.10.0"
}
