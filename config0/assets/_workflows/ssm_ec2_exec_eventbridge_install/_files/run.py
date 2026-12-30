"""
Copyright (C) 2025 Gary Leong <gary@config0.com>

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

from config0_publisher.terraform import TFConstructor


class Main(newSchedWorkflow):
    """Install the EventBridge SSM EC2 executor in the tenant account.

    The bucket job creates the artifact bucket. The install job builds the
    Lambda packages in CodeBuild, then deploys them through tf_executor.
    For add-on installs, notify_success records the add-on and run_complete
    reports Installed. Failures go to notify_failure. Onboarding supplies
    no workflow ID and writes no add-on result.
    """

    def __init__(self, workflowargs):
        newSchedWorkflow.__init__(self, workflowargs)

        self.workflow.add_execgroup("config0-hub:::aws::ssm_ec2_exec_eventbridge_lambda_build",
                                    "lambda_build")

        self.workflow.add_execgroup("config0-hub:::aws::ssm_ec2_exec_eventbridge_install",
                                    "tf_execgroup")

        self.workflow.add_subworkflow('config0-hub:::config0_core::tf_executor')
        self.workflow.add_subworkflow(
            'config0-hub:::aws_storage::aws_s3_bucket',
            'lambda_artifacts_bucket',
        )

    def _declare_common_inputs(self):
        wf = self.wf

        # The Terraform module uses aws_region. The state key uses aws_default_region.
        wf.optional("aws_region", default="ap-northeast-1", tags="tfvar", types="str")

        # The bucket job creates this bucket. Declaring a second workflow for
        # the same name would fail the duplicate check.
        wf.required("s3_bucket", tags="tfvar", types="str")

        # Use a distinct name for each executor installed in the same account.
        wf.optional("install_name", default="main", tags="tfvar", types="str")

        # CodeBuild settings for all three Lambda packages.
        wf.optional("runtime", default="python3.15", types="str")

        # Scan evaluates the declaration without module constants. Keep the literal.
        wf.optional("build_timeout", types="int", default=600)

        # CodeBuild compute size for the lambda_build order (AWS values:
        # BUILD_GENERAL1_SMALL|MEDIUM|LARGE|XLARGE|2XLARGE); no default, the
        # engine's own project default applies when unset.
        wf.optional("compute_type", types="str")

        wf.optional("cloud_tags_hash", default='null')

        # A single evaluation can run several jobs. Generate the default only once.
        if not hasattr(wf.vars, "stateful_id"):
            wf.optional("stateful_id", default="_random")

        # A truthy string such as "null" would bypass execution ID resolution.
        wf.optional("execution_id", default=None)

        wf.optional("share_dir", default="/var/tmp/share")

        wf.optional("script_name", default="docker-to-lambda.sh")  # script name to run in codebuild

        # gitops status-producer context (plan "Status producer" contract).
        # Present only when saas-api places the install as an add-on
        # (POST /addons/ssm-ec2-executor); the onboarding placement leaves
        # them unset and the notifier writes nothing.
        wf.optional("workflow_id", default=None, types="str")
        wf.optional("attempt_id", default=None, types="str")
        wf.optional("owner_id", default=None, types="str")

    def run_bucket(self):
        """Create the region-local Lambda artifact bucket before CodeBuild."""
        wf = self.wf
        self._declare_common_inputs()
        wf.verify_variables()

        # Pass bucket settings in arguments, not as keywords to insert.
        arguments = {
            "bucket": wf.vars.s3_bucket,
            "acl": "private",
            "versioning": "true",
            "force_destroy": "true",
            "aws_default_region": wf.vars.aws_region,
        }
        wf.workflows.lambda_artifacts_bucket.insert(
            display=True,
            arguments=arguments,
            human_description=f"Create s3 bucket {wf.vars.s3_bucket} for Lambda artifacts",
        )
        return True

    def run_install(self):
        """Build the three zip files before Terraform references their S3 keys."""
        import json
        import os

        wf = self.wf
        self._declare_common_inputs()
        wf.verify_variables()

        if not wf.vars.execution_id and os.environ.get("EXECUTION_ID"):
            wf.vars.execution_id = os.environ["EXECUTION_ID"]
        elif not wf.vars.execution_id:
            wf.vars.execution_id = wf.vars.stateful_id

        wf.vars.run_share_dir = os.path.join(wf.vars.share_dir, wf.vars.stateful_id)

        # Each new execution changes the S3 keys so Terraform redeploys the code.
        key_prefix = f"{wf.vars.execution_id}/"

        # One CodeBuild order packages the starter, callback and fallback.
        build_envs = {
            'PYTHON_VERSION': wf.vars.runtime.split("python")[1],
            'S3_BUCKET': wf.vars.s3_bucket,
            'KEY_PREFIX': key_prefix,
            'UPLOAD_TO_S3': "true",  # renamed: the submitter strips reserved ^CODEBUILD_* vars
            'STATEFUL_ID': wf.vars.stateful_id,
            'EXECUTION_ID': wf.vars.execution_id,
            'TMP_BUCKET': wf.tmp_bucket,
            'SHARE_DIR': wf.vars.share_dir,
            'WORKING_SUBDIR': 'var/tmp/lambda',
            'RUN_SHARE_DIR': wf.vars.run_share_dir,
            'CHROOTFILES_DEST_DIR': wf.vars.run_share_dir,
            'WORKING_DIR': wf.vars.run_share_dir,
            'SCRIPT_NAME': wf.vars.script_name,  # rides the SOPS-sealed env; the engine build
                                                # runs ${SCRIPT_NAME:-docker-to-lambda.sh}
                                                # (codebuild_srcfile_helper.py SRCFILE_BUILD_CMDS)
            'BUILD_TIMEOUT': wf.vars.build_timeout,
            'DIRECT': "True",  # Docker needs privileged CodeBuild execution.
            "AWS_DEFAULT_REGION": wf.vars.aws_region,
            # CodeBuild receives the sealed environment, not the parent
            # process environment, so the lifecycle method must be explicit.
            "METHOD": "create",
        }

        # Rides the CODEBUILD_PARAMS_HASH channel beside BUILD_TIMEOUT; the
        # publisher sends it as the engine payload's compute_type.
        if wf.get_attr("compute_type"):
            build_envs['BUILD_COMPUTE_TYPE'] = wf.vars.compute_type

        env_vars = {
            'CODEBUILD_PARAMS_HASH': wf.serialize({
                "env_vars": build_envs,
                "build_env_vars": build_envs}, json=False),
            'CHROOTFILES_DEST_DIR': wf.vars.run_share_dir,
            "AWS_DEFAULT_REGION": wf.vars.aws_region,
            'WORKING_DIR': wf.vars.run_share_dir,
            'APP_NAME': "lambda",
            'APP_DIR': "var/tmp/lambda"
        }

        # The order's timeout drives BOTH the worker's done-marker watch deadline
        # and the target-account session it mints (config0-worker
        # internal/consumer: engineWatchTimeout / targetCredsDuration - deadline
        # plus margin, bounded by the 3600s AWS role-chaining cap (the hub mints
        # chained sessions, so max_session_duration does not lift it), fail loud
        # past it). Ask for the build's own timeout plus queue/provisioning
        # headroom; no clamp here.
        order_timeout = int(wf.vars.build_timeout) + 600

        inputargs = {
            "name": "ssm_ec2_exec_eventbridge_lambdas",
            "env_vars": json.dumps(env_vars),
            "timeout": order_timeout
        }

        if wf.vars.cloud_tags_hash:
            inputargs["cloud_tags_hash"] = wf.vars.cloud_tags_hash

        wf.execgroups.lambda_build.insert(**inputargs)

        # The tfvar tag passes the keys to Terraform. The include call below
        # records the same keys on the installation for later queries.
        wf.set_variable("s3_key_starter", f"{key_prefix}starter.zip", tags="tfvar")
        wf.set_variable("s3_key_callback", f"{key_prefix}callback.zip", tags="tfvar")
        wf.set_variable("s3_key_fallback", f"{key_prefix}fallback.zip", tags="tfvar")

        tf = TFConstructor(workflow=wf,
                           execgroup_name=wf.execgroups.tf_execgroup.name,
                           provider="aws",
                           resource_name=f"ssm_ec2_exec_eventbridge-{wf.vars.install_name}",
                           resource_type="ssm_ec2_exec_eventbridge_install")

        tf.include(values={
            # The add-on identity stamp (user rule 2026-09-06): the same
            # addon_id the parent addon row carries, so one query finds the
            # terraform row and the parent together.
            "addon_id": self._addon_resource_id(),
            "aws_region": wf.vars.aws_region,
            "aws_default_region": wf.vars.aws_region,
            "s3_bucket": wf.vars.s3_bucket,
            "s3_key_starter": f"{key_prefix}starter.zip",
            "s3_key_callback": f"{key_prefix}callback.zip",
            "s3_key_fallback": f"{key_prefix}fallback.zip",
            "install_name": wf.vars.install_name
        })

        # Host orders read the install record. The EC2 workflow uses instance_profile_name.
        tf.include(keys=["state_machine_arn",
                         "bucket_name",
                         "payload_key_layout",
                         "instance_profile_name",
                         "managed_tag_key",
                         "managed_tag_value",
                         "kms_key_arn"])

        tf.output(keys=["state_machine_arn",
                        "bucket_name",
                        "instance_profile_name",
                        "dynamodb_table_name",
                        "kms_key_arn"])

        wf.workflows.tf_executor.insert(display=True, **tf.get())

        return True

    def _addon_resource_id(self):
        """The deterministic per-region addon-record id (records contract):
        ``_id = md5("addon:ssm_ec2_exec:" + region)``."""
        import hashlib

        wf = self.wf
        return hashlib.md5(
            f"addon:ssm_ec2_exec:{wf.vars.aws_region}".encode()
        ).hexdigest()

    def _notify(self, status, error=None):
        """Emit the gitops status-producer order (`config0 gitops notify`).

        The addon key is the region (`ssm_ec2_exec:<region>` — one SSM EC2
        executor add-on per region); the resource_id is the deterministic
        addon-record id for that key. When the install was not placed by an
        add-on workflow, workflow_id is empty and the notify command states
        there is nothing to write.
        """
        import shlex

        wf = self.wf
        region = wf.vars.aws_region
        parts = [
            "config0", "gitops", "notify",
            f"workflow_id={wf.vars.workflow_id or ''}",
            f"owner={wf.vars.owner_id or ''}",
            "kind=addon_result",
            f"key=ssm_ec2_exec:{region}",
            f"attempt_id={wf.vars.attempt_id or ''}",
            f"status={status}",
            f"resource_id={self._addon_resource_id()}",
        ]
        if error:
            parts.append(f"error={error}")

        wf.add_external_cmd(
            cmd=" ".join(shlex.quote(part) for part in parts),
            role="gitops/notifier/execute",
            human_description=f"SSM EC2 executor add-on {status} notifier",
            display=True)

    def _record_addon(self):
        """Record the regional add-on only after the install job succeeds."""
        wf = self.wf
        wf.record_resource(values={
            "_id": self._addon_resource_id(),
            "addon_id": self._addon_resource_id(),
            "resource_type": "addon",
            "provider": "aws",
            "name": f"ssm_ec2_exec_eventbridge-{wf.vars.install_name}",
            "addon": "ssm_ec2_exec",
            "region": wf.vars.aws_region,
            "attempt_id": wf.vars.attempt_id,
            "workflow_id": wf.vars.workflow_id or "",
        })

    def run_notify_success(self):
        wf = self.wf
        self._declare_common_inputs()
        wf.verify_variables()

        # An onboarding placement (no attempt_id) records nothing, matching
        # the notifier's no-subscriber rule. The legacy "null"/"None" strings
        # are TRUTHY (the execution_id gotcha above), so they count as unset.
        attempt_id = str(wf.vars.attempt_id or "")
        if attempt_id.lower() not in ("", "none", "null"):
            self._record_addon()
        # run_complete reports Installed after the run is terminal.
        return True

    def run_notify_failure(self):
        wf = self.wf
        self._declare_common_inputs()
        wf.verify_variables()
        self._notify("FAILED", error="ssm_ec2_exec_eventbridge_install failed")
        return True

    def run(self):
        self.add_job("bucket")
        self.add_job("install")
        self.add_job("notify_success")
        self.add_job("notify_failure")

        return self.finalize_jobs()

    def schedule(self):
        # Create the artifact bucket, install, then record the add-on.
        sched = self.new_schedule()
        sched.job = "bucket"
        sched.archive.run_timeout = 720
        sched.archive.timewait = 120
        sched.human_description = "Create SSM executor Lambda artifact bucket"
        sched.on_success = ["install"]
        sched.on_failure = ["notify_failure"]
        self.add_schedule()

        sched = self.new_schedule()
        sched.job = "install"
        sched.archive.run_timeout = 1200
        sched.archive.timewait = 120
        sched.human_description = "Install SSM EC2 executor (eventbridge)"
        sched.on_success = ["notify_success"]
        sched.on_failure = ["notify_failure"]
        self.add_schedule()

        sched = self.new_schedule()
        sched.job = "notify_success"
        sched.archive.run_timeout = 300
        sched.archive.timewait = 30
        sched.human_description = "SSM EC2 executor add-on success notifier"
        sched.on_failure = ["notify_failure"]
        self.add_schedule()

        sched = self.new_schedule()
        sched.job = "notify_failure"
        sched.archive.run_timeout = 300
        sched.archive.timewait = 30
        sched.human_description = "SSM EC2 executor add-on failure notifier"
        self.add_schedule()

        return self.get_schedules()
