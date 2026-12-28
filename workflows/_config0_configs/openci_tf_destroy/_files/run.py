"""
Copyright (C) 2026 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""


def _init_common(workflow):
    """Derive the values every stage shares - byte-identical to
    openci_tf_install._init_common (the clone-token path and trigger id MUST
    resolve to the names the install wrote)."""
    import hashlib
    import re

    if not workflow.remote_stateful_bucket:
        workflow.set_variable("remote_stateful_bucket",
                              workflow.bucket_names["stateful"])

    gh_owner, gh_repo = workflow.repo.split("/", 1)

    slug = re.sub(r"[^a-z0-9]+", "-",
                  f"{workflow.owner_id}-{gh_owner}-{gh_repo}".lower()).strip("-")
    digest = hashlib.sha256(
        f"{workflow.owner_id}/{gh_owner}/{gh_repo}".encode()).hexdigest()[:8]
    workflow.set_variable("clone_token_ssm_path",
                          f"/openci-tf/clone-token/{slug[:40]}-{digest}")

    if not workflow.trigger_id:
        workflow.set_variable(
            "trigger_id",
            hashlib.sha256(
                f"openci-tf-trigger:{workflow.owner_id}/{workflow.repo}".encode()
            ).hexdigest()[:16])

    # The add-on identity every install row is stamped with (= the addon
    # record's _id; byte-identical to openci_tf_install._init_common).
    workflow.set_variable("addon_resource_id",
                          hashlib.md5(b"addon:openci_tf").hexdigest())


# Byte-identical to config0_cli.gitops.records.ADDON_DESTROY_ORDER (pinned by
# pkg-config0-cli:parity + its test): registration first, SSM parameters LAST.
ADDON_DESTROY_ORDER = (
    "github_webhook",
    "settings_item",
    "openci_tf_deploy",
    "ecr_image",
    "ecr_repository",
    "ssm_parameter",
)


def _addon_rows_by_type(workflow):
    """QUERY the add-on's rows (addon_id == the addon record id) and group them
    by resource_type. The rows are the truth of what to delete; nothing is
    read from a saved field list.

    An install recorded before identity stamping (an ``addon`` row without
    ``addon_id``) cannot be enumerated: fail loud instead of reporting REMOVED
    over leaked infrastructure."""
    rows = workflow.get_resource(
        match={"addon_id": workflow.addon_resource_id},
        overlay_tfstate=False,
    )
    if not rows:
        legacy = workflow.get_resource(
            match={"_id": workflow.addon_resource_id},
            overlay_tfstate=False,
        )
        if legacy:
            raise ValueError(
                "openci-tf addon record exists without addon_id-stamped rows: "
                "the install predates identity stamping; reinstall (converge) "
                "before removing"
            )
    grouped = {}
    for row in rows:
        grouped.setdefault(row["resource_type"], []).append(row)
    unknown = set(grouped) - set(ADDON_DESTROY_ORDER) - {"addon"}
    if unknown:
        raise ValueError(
            f"openci-tf addon rows of unknown resource_type {sorted(unknown)}: "
            "no deleter is known for them"
        )
    return grouped


def _stage_stateful_id(workflow, stage):
    """The CodeBuild stage's own execution identity - byte-identical to
    openci_tf_install._stage_stateful_id, so each destroy stage lands on the
    execution slot, share dir and evidence files of the install stage it
    reverses, and never on another stage's (defect 24: the ecr destroy reused
    the deploy stage's id, hit its "existing run in progress", never ran, and
    passed on the deploy stage's leftover evidence)."""
    import hashlib

    seed = (
        f"openci-tf:{workflow.owner_id}:{workflow.repo}:"
        f"{workflow.install_name}:{workflow.aws_default_region}:{stage}"
    )
    return hashlib.md5(seed.encode()).hexdigest()[:16]


def _stage_env_vars(workflow, stage):
    """The env one openci-tf-addon stage order carries (install recipe plus
    METHOD=destroy: the CLI's execgroup runtime and the stage script both
    read METHOD from the order env, and this workflow only ever tears down)."""
    return {
        "STAGE": stage,
        "METHOD": "destroy",
        "OPENCI_TF_REGION": workflow.aws_default_region,
        "OPENCI_TF_PROJECT": workflow.openci_tf_project,
        "OPENCI_TF_REPO_URL": workflow.openci_tf_repo_url,
        "OPENCI_TF_GIT_REF": workflow.openci_tf_git_ref,
        "STATE_BUCKET": workflow.remote_stateful_bucket,
        "ENGINE_NAME": workflow.engine_name,
        "TRIGGER_ID": workflow.trigger_id,
        "GITOPS_REPO": workflow.repo,
        "ACCOUNT_ALIAS": workflow.account_alias,
        "CLONE_TOKEN_SSM_PATH": workflow.clone_token_ssm_path,
        "ADDON_ID": workflow.addon_resource_id,
        "API_CALLER_ROLE_ARNS": workflow.api_caller_role_arns,
        "AWS_DEFAULT_REGION": workflow.aws_default_region
    }


def _insert_stage(workflow, stage, timeout, human_description):
    """One Lambda-side openci-tf-addon-stage destroy order (token, register)."""
    import json

    inputargs = {
        "name": f"openci-tf-{workflow.install_name}-{stage}",
        "env_vars": json.dumps(_stage_env_vars(workflow, stage)),
        "timeout": timeout,
        "human_description": human_description
    }
    if workflow.cloud_tags_hash:
        inputargs["cloud_tags_hash"] = workflow.cloud_tags_hash

    workflow.addon_execgroup.insert(**inputargs)


def _insert_tofu_stage(workflow, stage, build_timeout, human_description):
    """One CodeBuild order running openci-tf-addon-tofu.py with METHOD=destroy
    (same codebuild-srcfile framing as the install; the script prints the
    CONFIG0_DESTROY_*_STATE_COUNT evidence the CLI finalizer reads)."""
    import json
    import os

    stateful_id = _stage_stateful_id(workflow, stage)
    run_share_dir = os.path.join(workflow.share_dir, stateful_id)

    build_envs = _stage_env_vars(workflow, stage)
    build_envs.update({
        "TOFU_VERSION": workflow.tofu_version,
        "STATEFUL_ID": stateful_id,
        "TMP_BUCKET": workflow.tmp_bucket,
        "SHARE_DIR": workflow.share_dir,
        "WORKING_SUBDIR": "var/tmp/openci-tf",
        "RUN_SHARE_DIR": run_share_dir,
        "CHROOTFILES_DEST_DIR": run_share_dir,
        "WORKING_DIR": run_share_dir,
        "SCRIPT_NAME": "openci-tf-addon-tofu.py",
        "BUILD_TIMEOUT": build_timeout,
    })
    if workflow.get_attr("compute_type"):
        build_envs["BUILD_COMPUTE_TYPE"] = workflow.compute_type

    env_vars = {
        "CODEBUILD_PARAMS_HASH": workflow.serialize({
            "env_vars": build_envs,
            "build_env_vars": build_envs}, json=False),
        "CHROOTFILES_DEST_DIR": run_share_dir,
        "AWS_DEFAULT_REGION": workflow.aws_default_region,
        "WORKING_DIR": run_share_dir,
        "APP_NAME": "openci-tf",
        "APP_DIR": "var/tmp/openci-tf"
    }

    inputargs = {
        "name": f"openci-tf-{workflow.install_name}-{stage}",
        "env_vars": json.dumps(env_vars),
        "timeout": int(build_timeout) + 600,
        "human_description": human_description
    }
    if workflow.cloud_tags_hash:
        inputargs["cloud_tags_hash"] = workflow.cloud_tags_hash

    workflow.tofu_execgroup.insert(**inputargs)


def _insert_image_copy(workflow):
    """The CodeBuild image-copy order with METHOD=destroy (copy-ghcr-to-ecr.sh
    deletes the pushed tag and prints the destroy evidence markers)."""
    import json
    import os

    stateful_id = _stage_stateful_id(workflow, "image-copy")
    run_share_dir = os.path.join(workflow.share_dir, stateful_id)

    build_envs = {
        "METHOD": "destroy",
        "GHCR_IMAGE": workflow.ghcr_image,
        "ECR_IMAGE_TAG": workflow.image_tag,
        "OPENCI_TF_PROJECT": workflow.openci_tf_project,
        "STATEFUL_ID": stateful_id,
        "TMP_BUCKET": workflow.tmp_bucket,
        "SHARE_DIR": workflow.share_dir,
        "WORKING_SUBDIR": "var/tmp/docker",
        "RUN_SHARE_DIR": run_share_dir,
        "CHROOTFILES_DEST_DIR": run_share_dir,
        "WORKING_DIR": run_share_dir,
        "SCRIPT_NAME": "copy-ghcr-to-ecr.sh",
        "BUILD_TIMEOUT": workflow.build_timeout,
        "DIRECT": "True",
        "AWS_DEFAULT_REGION": workflow.aws_default_region,
    }
    if workflow.get_attr("compute_type"):
        build_envs["BUILD_COMPUTE_TYPE"] = workflow.compute_type

    env_vars = {
        "CODEBUILD_PARAMS_HASH": workflow.serialize({
            "env_vars": build_envs,
            "build_env_vars": build_envs}, json=False),
        "CHROOTFILES_DEST_DIR": run_share_dir,
        "AWS_DEFAULT_REGION": workflow.aws_default_region,
        "WORKING_DIR": run_share_dir,
        "APP_NAME": "docker",
        "APP_DIR": "var/tmp/docker"
    }

    inputargs = {
        "name": f"openci-tf-{workflow.install_name}-image-copy",
        "env_vars": json.dumps(env_vars),
        "timeout": int(workflow.build_timeout) + 600,
        "human_description": "openci-tf addon: delete the tenant ECR image tag"
    }
    if workflow.cloud_tags_hash:
        inputargs["cloud_tags_hash"] = workflow.cloud_tags_hash

    workflow.image_copy_execgroup.insert(**inputargs)


def run(workflowargs):
    """Tear an openci-tf add-on install down: the destroy INSTRUCTION the
    addon run_definition's destroy anchor executes (saas-api ``ADDON_DESTROY_WORKFLOWS``;
    the anchor's schedule_vars carry the install's persistent arguments plus
    the removal attempt identity).

    The install recorded every thing it created as a resource row stamped
    with ``addon_id`` (user rule 2026-09-06: cleanup by identity query). This
    Method Helper QUERIES those rows, groups them by resource_type, and
    places each type's deleter as ONE sequential order chain in the contract
    order (registration first, SSM parameters - the clone token among them -
    LAST, so every earlier stage and a retry of a failed one still finds it):

        github_webhook, settings_item -> register  (Lambda: close pipeline
                     PRs, delete each webhook, delete each settings item)
        (always)   -> deploy (CodeBuild tofu destroy of every non-ECR address
                     in the deploy root, then the foundation root; the stage
                     skips itself when nothing it owns is left in state)
        openci_tf_deploy -> the Lambda row-delete order
        ecr_image  -> image_copy (CodeBuild: delete the pushed tag) + row delete
        ecr_repository -> ecr (CodeBuild tofu destroy) + row delete
        ssm_parameter -> token (Lambda: delete each parameter)

    The CodeBuild destroy order tears the thing down through the same provider
    that created it; the Lambda order right after it only unrecords the rows
    (the engine's CodeBuild has no QHost access). The Lambda order runs only if
    the CodeBuild order succeeded - the workflow sequences them and must_succeed
    defaults to stop-on-failure - so its exit 0 is the confirmation, with no
    separate is-it-gone re-check.

    A type with no rows places no order (a prior attempt already removed
    those things and their rows), so a retry converges. The deploy-stage
    destroy is the exception: it is scheduled from the tofu state, not from
    the openci_tf_deploy row, because a removal that left deploy-root
    addresses behind already deleted that row; the stage converges on its
    own when the state holds nothing it owns. A failed order stops
    the chain; saas-api's run_complete destroy gate keeps every remaining row
    (the addon record included) and reports FAILED, and the next DELETE
    re-arms the deterministic anchor and re-queries. The addon record is NOT
    unrecorded here - it is the durable cleanup identity until the run
    succeeds; run_complete's atomic by-run-definition sweep removes it together with
    the schedule rows, then reports REMOVED.
    """
    import os

    # This instruction only ever tears down. The hub renders DESTROY=True into
    # a destroy run's environment (the worker's isDestroyRun flag), and the
    # resource-order role is picked from METHOD at build time (config0_workflow_runtime
    # _default_resource_role: destroy -> resource/remove/execgroup, which the
    # worker routes to `config0 resource remove` -> the execgroup runs with
    # METHOD=destroy and its destroy evidence is verified). `workflow run` sets
    # METHOD=create for the instruction load, so the destroy instruction
    # declares its own method here - and refuses to build under anything but a
    # destroy run (a normal dispatch of this workflow would emit CREATE orders).
    if os.environ.get("DESTROY", "").lower() not in ("true", "1"):
        raise ValueError(
            "openci_tf_destroy is the openci-tf add-on's destroy instruction and "
            "runs only under a destroy run (DESTROY=True in the run environment)"
        )
    os.environ["METHOD"] = "destroy"

    workflow = newWorkflow(workflowargs)
    workflow.archive.run_timeout = 3600

    # The install's persistent argument base (the same required keys as
    # openci_tf_install; saas-api overlays the removal workflow_id /
    # attempt_id / owner_id).
    workflow.parse.add_required(key="repo", types="str")
    workflow.parse.add_required(key="ghcr_image", types="str")
    workflow.parse.add_required(key="image_tag", types="str")
    workflow.parse.add_required(key="workflow_id", types="str")
    workflow.parse.add_required(key="attempt_id", types="str")
    workflow.parse.add_required(key="owner_id", types="str")
    workflow.parse.add_required(key="account_alias", types="str")
    workflow.parse.add_required(key="api_caller_role_arns", types="str")

    workflow.parse.add_optional(key="engine_name", default="config0-xe", types="str")
    workflow.parse.add_optional(key="remote_stateful_bucket", default=None, types="str")
    workflow.parse.add_optional(key="openci_tf_project", default="openci-tf", types="str")
    workflow.parse.add_optional(key="install_name", default="main", types="str")
    workflow.parse.add_optional(key="aws_default_region", default="ap-northeast-1", types="str")
    workflow.parse.add_optional(key="trigger_id", default=None, types="str")
    workflow.parse.add_optional(key="openci_tf_repo_url",
                                default="https://github.com/config0-hub/openci-tf.git",
                                types="str")
    workflow.parse.add_optional(
        key="openci_tf_git_ref",
        default="7a9978c2b84fb109570c110bbeb7be6f5d9403ef",
        types="str",
    )
    workflow.parse.add_optional(key="build_timeout", types="int", default=1200)
    # CodeBuild compute size for the image copy and the tofu stages (AWS
    # values: BUILD_GENERAL1_SMALL|MEDIUM|LARGE|XLARGE|2XLARGE); no default,
    # the engine's own project default applies when unset.
    workflow.parse.add_optional(key="compute_type", types="str")
    workflow.parse.add_optional(key="tofu_version", types="str", default="1.13.11")
    workflow.parse.add_optional(key="cloud_tags_hash", default='null')
    workflow.parse.add_optional(key="share_dir", default="/var/tmp/share")

    workflow.add_execgroup("config0-hub:::aws::openci-tf-addon", "addon_execgroup")
    workflow.add_execgroup("config0-hub:::aws::openci-tf-image-copy", "image_copy_execgroup")
    workflow.add_execgroup("config0-hub:::aws::openci-tf-addon-tofu", "tofu_execgroup")

    workflow.init_variables()
    workflow.init_execgroups()
    workflow.verify_variables()
    _init_common(workflow)

    rows = _addon_rows_by_type(workflow)

    if rows.get("github_webhook") or rows.get("settings_item"):
        _insert_stage(workflow, "register", 1200,
                      "openci-tf addon: close pipeline PRs and remove registration")
    # Always scheduled: the state, not the row, decides what the deploy stage
    # owns (it skips itself when nothing is left), so addresses orphaned by a
    # removal that already deleted the openci_tf_deploy row are still destroyed.
    _insert_tofu_stage(workflow, "deploy", 2400,
                       "openci-tf addon: destroy deploy and foundation")
    if rows.get("openci_tf_deploy"):
        _insert_stage(workflow, "openci_tf_deploy", 600,
                      "openci-tf addon: delete the deploy row")
    if rows.get("ecr_image"):
        _insert_image_copy(workflow)
        _insert_stage(workflow, "ecr_image", 600,
                      "openci-tf addon: delete the image row")
    if rows.get("ecr_repository"):
        _insert_tofu_stage(workflow, "ecr", 900,
                           "openci-tf addon: destroy the ECR repository")
        _insert_stage(workflow, "ecr_repository", 600,
                      "openci-tf addon: delete the repository row")
    if rows.get("ssm_parameter"):
        _insert_stage(workflow, "token", 900,
                      "openci-tf addon: delete the SSM parameters (clone token last)")

    return workflow.get_results()
