# Add one GitHub repository through a draft pull request

Draft. Live validation is pending.

Run `config0-hub:::aws::github_actions_ecr_pr` in an AI workflow run_definition
after the infrastructure run_definition exports its day-one code.

- Set `repository_url` to the HTTPS GitOps repository. Set
  `repository_credential_set_name` to the input variable set for writing
  the attempt branch and opening pull requests.
- Supply `ecr_repo`, `role_name` and `github_subjects` in order, first
  the only current subject A, then the exact new subject B.
- Supply the AI server's `hostname`, S3 `artifact_prefix`, `adapter`,
  `model`, `key_set_name`, `max_turns` and `max_budget_usd`.
- Attach the selector `ecr_group` to the workflow. Match
  `filter.resource_type` to `attempt_group` and `keys.name` to `ecr_trust`.

The work call gets one attempt on a branch from `main`. No second model
reviews it. The GitHub connection compares the commit with current main
and reads both versions of the exported terraform.tfvars. An attempt that
changed nothing opens no draft. Only the single-line JSON list of subjects
may change from A to A and B. A stale base, a different role or
repository, or a second file stops the draft. This check reads code.
Use the plan and the push tests to verify effective IAM permissions.

Comment `tf plan pipeline <name>` on the draft to get the Terraform plan.
`<name>` is the file name under `.openci_tf/pipelines/` without `.yaml`.
Review the draft's pending checks and the plan before merge. The workflow stops
at the draft. A person approves apply through Replay. Follow the push,
denial and drift checks in `github_actions_ecr`.

The run stops after 4500 seconds, 75 minutes. That covers the work, up to
4 minutes to record what was done, the check and the draft. To change it, set
`run_timeout` in seconds beside `workflow:` in `config0.yaml`, not inside
`arguments:`.

After merge, keep managing trust through Git. A Rerun with only A in
the infrastructure run_definition's arguments removes B. Supply all current
subjects before any Rerun or new export. Reject plans that change the
push policy or provider. Replay cannot make those IAM writes.
