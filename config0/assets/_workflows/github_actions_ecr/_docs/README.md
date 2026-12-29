# Push images from GitHub Actions to one ECR repository

Draft. Live validation is pending.

Run `config0-hub:::aws::github_actions_ecr` in the target account. Check for
the account's GitHub Actions OIDC provider first. If missing, run
`config0-hub:::aws::github_actions_oidc` once in a separate run_definition.

| Required argument | Example |
| --- | --- |
| `aws_default_region` | `ap-northeast-1` |
| `ecr_repo` | `team/images` |
| `role_name` | `publish-images`, a new IAM role in this account |
| `github_subjects` | `["repo:acme@123/build@456:ref:refs/heads/main"]` |

Copy each job's exact [GitHub subject](https://docs.github.com/en/actions/reference/security/oidc#immutable-subject-claims).
Keep both IDs when present. Older repositories can use
`repo:acme/build:ref:refs/heads/main`. A tag uses `ref:refs/tags/v1`.
A job with an environment uses `environment:Production` instead of a ref.
Restrict deployment branches and reviewers in GitHub before trusting an
environment. Wildcards and `pull_request` subjects fail validation.

`aws_ecr_repo` creates a missing repository or records an existing one
without importing it. The role reads the repository and provider. It gets
[registry login and push permissions](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-push-iam.html)
for the selected repository. Existing image retention and repository
policies remain with their owner.

## Use the outputs

Give the job `id-token: write` and, for checkout, `contents: read`.
Pass `role_arn` to `role-to-assume` and `region` to `aws-region` in
[configure-aws-credentials](https://github.com/aws-actions/configure-aws-credentials).
Use the AWS STS audience. The job gets temporary credentials.
Use `registry` for Docker login and `repository_uri` as the image name.

## Scan and sign the pushed digest

Copy [publish.yml](publish.yml) into `.github/workflows/publish.yml` in
the protected source repository. Keep workflow and Dockerfile changes
under review. Use a GitHub-hosted Linux runner and a public build base.
Set repository variables `ECR_ROLE_ARN`, `ECR_REGION` and
`ECR_REPOSITORY_URI` from the workflow outputs. Set `ECR_VERIFY_ROLE_ARN`
to an existing read-only role in the same account that trusts the exact
main job subject. Verification needs registry login plus BatchGetImage
and GetDownloadUrlForLayer for this repository. Keep the push role scoped
to publishing. Use a registry that accepts OCI signatures.

Confirm your organization permits public Sigstore transparency records
for the workflow identity and digest. Trivy rejects high and critical
vulnerabilities before login. Cosign signs the pushed digest with GitHub
OIDC and verifies the signature against the workflow path and ref.
A signing failure can leave an unsigned image. Require the successful
verification job and deploy only the verified digest from its summary.
Check a failing scan prevents the push. Confirm verification fails with
a different workflow identity. This example does not change ECR scanning
settings, retention or IAM.

## Verify the first change

1. Connect the GitOps repository and confirm the export includes the
   `github-actions-ecr` folder. Push a unique tag from A. Check that B
   fails at role assumption.
2. Run `config0-hub:::aws::github_actions_ecr_pr` with A then B. Check
   the draft adds only B to `github_subjects` in `terraform.tfvars`.
3. Require a plan with one in-place role trust update. Reject replacements,
   provider or repository changes and any other access. Merge and Replay
   the latest `main`. Review that plan again before approving apply.
4. Push distinct tags from A and B. Check an unrelated repository still
   fails to assume the role. Check drift across all folders.

## After export

Edit trust through Git. Replay supports updating an existing role's
trust. The apply role cannot write inline IAM policies, change the OIDC
provider or delete the inline policy during Resources page Destroy.
Reject plans that require these operations, including a repository switch.
Use the owning run_definition's Remove Run Workflow for an intentional teardown
after checking every resource it owns. A shared repository owned elsewhere
has no Terraform folder or drift check in this run_definition.

If Remove Run Workflow or Resources page Destroy will delete the ECR repository
this run_definition created, stop pushes and copy wanted images elsewhere. Then
delete all images and signatures from the repository being removed, because
ECR refuses to delete a repository that still holds images.

Rerun uses the infrastructure run_definition's inputs. Supply the entire current
subject list or it can revoke access added through Git. Create Replay
overwrites exported folders. Compare them with main before re-exporting.
