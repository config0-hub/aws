# Run GitHub Actions on CodeBuild

Draft. Live validation is pending.

Use `config0-hub:::aws::github_actions_codebuild` for a trusted repository.
Authorize the [GitHub App connection](https://docs.aws.amazon.com/codebuild/latest/userguide/connections-github-app.html)
in AWS CodeConnections first. Select just the repository the project builds.
Check that the connection is available and can manage webhooks and runners.

Supply `aws_default_region`, `codebuild_name`, `github_repository` as
`owner/repository` and `connection_arn` from that account. Config0 creates
a project, role, log group and repository webhook. The project references
the connection without changing the account default.

For a project named `ci-team`, put this workflow in the selected repository.

```yaml
name: Check CodeBuild
on: workflow_dispatch
permissions: {}
jobs:
  smoke:
    runs-on: codebuild-ci-team-${{ github.run_id }}-${{ github.run_attempt }}
    steps:
      - run: test -n "$CODEBUILD_BUILD_ID"
```

Copy the exact `runs_on` output for other names. Run the job twice using
Re-run jobs. Each queued attempt should start a fresh build. Inspect
`log_group` and `project_arn` to confirm which project ran it.

A job can fetch a GitHub token for every repository the connection covers. Keep
untrusted pull requests off this runner. Use GitHub OIDC for any separate
image push permissions. The default Linux container is unprivileged.

## Maintain the runner

Protect main in the GitOps repository. Use Replay for reviewed in-place
updates such as the build image. Reject replacement, webhook removal and
inline policy changes. After approval rerun the job, verify a fresh build
in the project logs and check drift.

- Keep `codebuild_name` stable. Changing it changes the Rerun state
  identity. A rename through Git can delete the runner and log group
  before a denied IAM write.
- To rotate the connection for the same repository, authorize the new
  connection first. Rerun the infrastructure run_definition with the new ARN
  and **all** current inputs from Git. Re-export only after comparing
  the folders with main. Rerun uses run_definition inputs and Create Replay
  can overwrite merged edits. Replay cannot write the inline policy.
- For a different repository, provision a separate runner with its own
  connection. Verify queued jobs there before retiring the old runner.
  A change of source alone gives no proof of webhook delivery.
- Resources page Destroy through Replay can leave the role and policy
  behind because the apply role lacks `iam:DeleteRolePolicy`. Use
  Remove Run Workflow for intentional teardown after reviewing all resources
  it owns. Keep each runner in its own run_definition for independent removal.
