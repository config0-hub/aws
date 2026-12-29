# Set up GitHub Actions OIDC once

Draft. Live validation is pending.

Use `config0-hub:::aws::github_actions_oidc` only if the AWS account lacks
the GitHub provider. Run it in a separate run_definition that owns shared IAM
resources. Set `aws_default_region` to the run_definition's region. IAM uses one
provider across regions.

The workflow creates the issuer `https://token.actions.githubusercontent.com`
with audience `sts.amazonaws.com` and returns `provider_arn`. It cannot
adopt an existing provider. If the provider already exists, check that its
owner has enabled the AWS audience and go straight to `github_actions_ecr`.

Keep the provider run_definition while any role depends on it. Destroying that
run_definition breaks sign-in for every role that trusts this provider.

Replay cannot create, change or remove the provider with the current
executor permissions. Use the owning infrastructure run_definition for its
lifecycle. Review every dependent role before using Remove Run Workflow.
