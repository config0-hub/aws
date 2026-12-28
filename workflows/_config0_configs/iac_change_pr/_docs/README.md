# Review an infrastructure change

Draft. Live validation is pending.

Run `config0-hub:::aws::iac_change_pr` in an AI workflow run_definition.
Use a trusted repository with protected main. The runner pushes every
changed attempt before review, including failed attempts. Restrict the
server, repository and S3 artifacts to trusted participants. Keep
credentials, state, saved plans and logs out of the checkout and request.

Supply the GitHub HTTPS `repository_url`, the name of the input variable
set `repository_credential_set_name` for branch pushes and draft PRs,
`hostname`, `artifact_prefix`, `adapter`, `model`, `key_set_name`,
`review_adapter`, `review_model`, `review_key_set_name`, `max_turns` and
`max_budget_usd`. `max_attempts` defaults to one.
Set `phase2complete_timeout` in seconds for each model call. It defaults
to 1200. Budget for both the work and review calls on every attempt.

The run stops after 39600 seconds, 11 hours. That covers one attempt with
an 8 hour wait for your answer. To change it, set `run_timeout` in seconds
beside `workflow:` in `config0.yaml`, not inside `arguments:`. Allow for work,
checks, review and up to 4 minutes to record what was done, for each
attempt. Then allow for the draft. The longest limit is 86400 seconds.
Attach selector `iac_group` with `filter.resource_type` set to
`attempt_group` and `keys.name` set to `iac_change`.

Describe the approved scope and expected result in `change_request`.
The runner starts from main. The change check requires a new commit.
The reviewer must score the complete diff 10, unless you accept a lower
score yourself. The gate and draft step
check the accepted head. The score cannot prove the plan is safe.
The draft includes the workflow author's pending checks. Inspect the
attempt result privately for the diagnosis or address mapping. The
connection does not copy model output into the PR body. No accepted change
means no draft. A person reviews the draft and the actual plan separately.

## Decide on a low score yourself

By default a score below 10 on the last attempt ends the run without a
draft. Set `interactive: "yes"`, with the quotes, to decide yourself. The
run then waits, and its page shows the score, the findings and the branch.
Accept keeps the change. Stop ends the run without a draft. With attempts
left you can also send text for the next attempt. Your text is added to the
request. It does not replace it. The change, build and import checks still
have to pass after you accept. The run asks nothing more before it opens
the draft.

`answer_wait_seconds` is how long the run waits for you. It defaults to
28800, 8 hours. With no answer by then the run fails. The wait counts
against `run_timeout`, and the run stops there even while it waits for you.
With more than one attempt, raise `run_timeout` so it covers that wait for
each attempt, on top of the calls and checks. Config0
sends no message when the run starts to wait. It never asks about a failed
build. It does ask about a failed work call when attempts are left.

## Check the code with your own tool

Set `build_command` to have a tool read the Terraform before the review.
Without it, no Terraform tool reads the code before the draft opens. Write
one bash command that validates the code. It runs in CodeBuild at the root
of the attempt checkout. Exit code 0 passes the check.

- Pick the tool and its version. Do not count on the build image to have
  it. Fetch it in the command, for example into `$HOME`. The command does
  not run as root.
- The command gets only `PATH` and `HOME`. It has no cloud or repository
  credentials, so skip the backend.
- You write the command before the agent picks a file. Cover every folder
  the request can touch.
- Config0 saves the command with the run and prints it in the draft. Keep
  secrets out of it.

Set `max_attempts` to 2 with a `build_command`. The second attempt gets the
request, the first attempt's own summary and up to 4000 characters of the
failed command's output. With one attempt, a failed build ends the run
without a draft. A failed build skips the review. If the attempt branch has
no change, the command runs on the starting code. If it passes, the change
check fails with "The attempt branch is still at the starting commit." No
draft opens unless a later attempt changes the branch. If the command fails,
you get only its error. When you set `run_timeout`, add up to 40 minutes for
the build of each attempt.

## Maintain a connected run_definition

Set `change_kind=maintenance`, `gitops_run_definition_id` and the connected
GitOps repository. For drift, open the completed drift check on the
Run Workflow page. Copy the ID from its `run #` link into `drift_run_id`.
Use the Config0 run ID. The individual folder runs have separate IDs.
Include sanitized evidence of the attribute difference and the owner's
intended value. For example, ask to retain an approved change to an ARC
scale set's maximum runner count.

The workflow checks the active pipeline and that the drift record belongs
to this run_definition. It sends folder names, the checked commit and drift
flags. A flag alone cannot identify the cause. Repeat the drift check if
main has moved. If Git already describes the desired state, inspect the
diagnosis and use Replay directly. The change check fails an unchanged
branch and the run ends without a draft. Do not add a cosmetic edit.

Inspect the code before requesting a plan. For a connected openci-tf
repository, comment `tf plan pipeline <name>` on the draft using the
exported pipeline name. Verify the plan used the accepted head.
Require a plan limited to the approved in-place change. After merge,
Replay the latest main, compare the plan, approve, verify the live
result and check for zero drift in every folder.

Rerun reapplies the original infrastructure workflow and can undo a merged
change. Create Replay can overwrite the exported folders. Reconcile
the workflow and its arguments with Git before using either command.

## Map existing Terraform

Set `change_kind=adopt_terraform` and `source_path` to the tracked
Terraform directory on main. For a repository root use `.`. Describe
the approved roots, workspace names and nonsecret placement information
in the request. Include the location of reviewed backend metadata when
the configuration is partial.

The draft check refuses edits inside Config0 exports. Review one entry
point per root, the output dependencies, selectors and
the ordered workflow. Confirm the existing owner's plan shows no changes
and the state location is identical. Config0 derives one state key for
each placement. If an external backend or workspace cannot be addressed
by that key, the draft can only map the proposed workflow. Keep using the
original state writer. Do not start a second one. Neither adoption mode
registers a Config0 run_definition, Replay pipeline, state pairs or drift checks.
The original owner's tooling runs the plans and checks drift.

## Adopt cloud resources

Set `change_kind=adopt_cloud`. Name a separate, owner-controlled
Terraform root and the approved resources in `change_request`.
Never import into a Config0 export. Rerun can destroy resources
absent from the original workflow. Create Replay can overwrite the code.
Reject drafts targeting those folders. Choose one source of evidence.

Before live discovery the workflow checks the selected account for a
Terraform or unconfirmed install record with the repository name or VPC ID.
For both adoption modes, the GitHub connection compares the complete
trees of main and the accepted commit. An incomplete tree or any edit
under an export marker (`.openci_tf/config.yaml`) or active Terraform
pipeline target stops the draft.

Cloud adoption adds Terraform JSON files to a separately owned root.
Prepare the provider, lock and backend there first. The checker reads
the proposed resource and import blocks without executing the code.
Each resource needs one direct address and a literal ID. Live imports
must match discovery. For either input, the checker looks up the
accepted ECR names and VPC IDs again in the target account before the
draft. For other types, accounts and states, the owner must verify
ownership separately.

For example, this file shows the address mapping for a repository with
default encryption, no scanning and no tags. Match the actual settings
and check the plan before approving an import.

```json
{
  "resource": {
    "aws_ecr_repository": {
      "images": {"name": "team/images", "image_tag_mutability": "MUTABLE"}
    }
  },
  "import": [{"to": "aws_ecr_repository.images", "id": "team/images"}]
}
```

- For live AWS discovery, supply `aws_default_region` and `ecr_repo`,
  `vpc_id` or both. The default target connection must already allow
  ECR DescribeRepositories and ListTagsForResource for a repository,
  or EC2 DescribeVpcs and DescribeVpcAttribute for a VPC.
  The workflow reads only those resources. It checks ownership and rejects
  the default VPC. The model receives selected settings, IDs, KMS key
  references, image tag exclusions, CIDR associations and tag keys.
  Tag values stay private. Restore them through the owner's existing
  inputs before planning. CIDR associations remain separately owned.
- For other resources set `source_path` to a reviewed, sanitized inventory
  file on main. Include owner, location, provider type, import ID and
  observed configuration. No cloud call runs on this path.

Check the proposed [ECR repository](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ecr_repository#import)
and [VPC](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/vpc#import)
imports by name and ID respectively. Verify tags, encryption keys, tag
exclusions and any other settings missing from discovery. Confirm no
other state manages these objects. The AI workflow cannot prove this.

Use the intended state owner's trusted plan. Reject anything beyond the
approved imports, including updates from provider defaults. Approve
imports separately. Verify identity and require a new zero-change plan
and zero drift. The AI workflow never executes imports or applies.

## Customize a marketplace workflow or author new IaC

Use a private authoring repository you own. Put the relevant contracts
and examples on main first. The model can inspect its checkout. It has
no route to fetch missing catalog assets.

- Set `change_kind=customize` and `source_path` to the checked-out workflow
  directory. Request a change such as composing an existing repository
  workflow with a scanning setting and a named downstream selector.
- Set `change_kind=new_iac` and describe the required resources, region,
  ownership boundaries, dependencies and acceptance tests. The draft
  should reuse existing assets before adding an execution group.

Check the diff and run the repository's trusted generator and test
tasks. Scan the reviewed commit and verify that its entry version,
orders, waits and outputs match the request. A draft is not a scan or
a trial. Authorize a separate isolated trial only after reviewing the
code and intended changes. Review its evidence before merging. Verify
the merged code on main, approve the kept run_definition separately, check
the live result and export its day-one code. Replay future changes
from the latest main and verify drift.
