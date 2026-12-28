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
    """Create one agent server (provisional) and its own SQS queue.

    The `server` job runs one Terraform order on the `agent_server` execgroup:
    the instance role and profile, the security group, the instance and the
    queue. By default the server sits in a private subnet with no inbound
    port, no key pair and no public address, and is reached over Session
    Manager. A private subnet without NAT egress fails the plan before the
    server exists. The port 22 option first uploads a key pair through
    `ec2_ssh_upload`, from the SSH set's `public_key` in workflow.inputvars.

    Every server runs the runner daemon (provisional). The run asks saas-api
    for the presigned daemon link (`workflow.get_daemon_link()`), and the user
    data fetches it once at first boot, installs the two agent CLIs and the
    daemon, and starts it on the server's own queue. Later boots start the
    installed copy; delete and re-add a server to take a newer release.

    With Tailscale on, the server joins the customer's tailnet at first boot:
    its instance role reads the `tailscale_join` set by name, and its user
    data carries the parameter path, never a secret. After the server order,
    a `tailscale_device` subworkflow order reads the device with the
    `tailscale_admin` client from workflow.inputvars; its row is newer than the
    server row, so delete a server deletes the device first.

    `notify_success` copies the device's Tailscale fields onto the server row
    and records the server's addon record only when the add-on route set the
    identity; `notify_failure` reports a failed run through
    `config0 gitops notify`. Delete a server is the add-on run_definition's
    `callback_delete` destroy, which never walks this workflow's jobs, so no job
    has an `on_delete` edge.
    """

    # The add-on whose servers this workflow records (provisional), the
    # ai_workflows_install workflow's ADDON. A server's key adds its hostname.
    ADDON = "ai_workflows"

    # The tailscale_admin set's keys, which tailscale_device passes as ssm_obj.
    TAILSCALE_ADMIN_KEYS = ("TAILSCALE_OAUTH_CLIENT_ID", "TAILSCALE_OAUTH_CLIENT_SECRET")

    # The device fields notify_success copies onto the server row.
    TAILSCALE_DEVICE_KEYS = ("tailscale_hostname", "tailscale_tag", "tailscale_node_id")

    def __init__(self, workflowargs):
        newSchedWorkflow.__init__(self, workflowargs)

        # Names the instance and its role, profile, security group and queue.
        self.parse.add_required(key="hostname",
                                tags="tfvar,db",
                                types="str")

        # Private by default: the run fails before the server exists unless
        # the subnet's route table sends 0.0.0.0/0 to a NAT gateway.
        self.parse.add_required(key="subnet_id",
                                tags="tfvar,db",
                                types="str")

        # The public-subnet option: a public address, no NAT egress check.
        # aws_ec2_server defaults its public address to true; this workflow does not.
        self.parse.add_optional(key="public_subnet",
                                default="false",
                                tags="tfvar",
                                types="bool")

        self.parse.add_required(key="aws_default_region",
                                tags="tfvar,resource,db,tf_exec_env",
                                types="str")

        # Instance size inputs, as aws_ec2_server takes them.
        self.parse.add_optional(key="instance_type",
                                default="t3.micro",
                                tags="tfvar,db",
                                types="str")

        self.parse.add_optional(key="ami_filter",
                                default='ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*',
                                tags="tfvar",
                                types="str")

        # default is canonical
        self.parse.add_optional(key="ami_owner",
                                default='099720109477',
                                tags="tfvar",
                                types="str")

        self.parse.add_optional(key="disktype",
                                default="gp2",
                                tags="tfvar",
                                types="str")

        self.parse.add_optional(key="disksize",
                                default="20",
                                tags="tfvar",
                                types="int")

        # The port 22 option, off by default. On, it needs the CIDR and the
        # name of the SSH input variable set saas-api references on the
        # schedule; the public key arrives in workflow.inputvars, never as an
        # argument.
        self.parse.add_optional(key="ssh_enabled",
                                default="false",
                                types="bool")

        self.parse.add_optional(key="ssh_cidr",
                                types="str")

        self.parse.add_optional(key="ssh_set_name",
                                types="str")

        # The key input variable sets the instance role may read, each by
        # name, never the input-variable prefix.
        self.parse.add_optional(key="key_set_names",
                                default="CLAUDE_CODE_OAUTH_TOKEN,ANTHROPIC_API_KEY,OPENAI_API_KEY",
                                types="str")

        # The customer's bucket prefix, s3://<bucket>/<prefix>/, the server
        # reads its briefs from and writes each order's artifacts under. FIRE
        # refuses an order whose artifact prefix lies outside it. Unset, the
        # server's only grant is its done prefix, so it takes no order.
        self.parse.add_optional(key="artifact_prefix",
                                types="str")

        # The runner daemon's worktree pruning age, in days (design A3).
        self.parse.add_optional(key="prune_age_days",
                                default=7,
                                tags="tfvar",
                                types="int")

        # The orders the daemon runs at once. Unset, it runs one per two vCPUs.
        self.parse.add_optional(key="max_concurrent",
                                tags="tfvar",
                                types="int")

        # Tailscale, off by default; the add-on route turns it on. On, the
        # instance role also reads the join set by name and the server joins
        # at boot. The admin set reaches workflow orders only, through the
        # reference row saas-api writes on the schedule; the join set is never
        # a reference.
        self.parse.add_optional(key="tailscale_enabled",
                                default="false",
                                types="bool")

        # One shared T3 Code service behind Tailscale Serve on this server.
        self.parse.add_optional(key="t3_enabled",
                                default="false",
                                tags="tfvar",
                                types="bool")

        self.parse.add_optional(key="tailscale_join_set_name",
                                default="tailscale_join",
                                types="str")

        self.parse.add_optional(key="tailscale_admin_set_name",
                                default="tailscale_admin",
                                types="str")

        self.parse.add_optional(key="tailscale_tag",
                                default="tag:config0",
                                types="str")

        # The server row's labels_lifetime (provisional): a selection
        # convention, permanent for the add-on's servers.
        self.parse.add_required(key="lifetime",
                                default="permanent",
                                choices=["per_run", "permanent"],
                                types="str")

        # The add-on identity run_complete and the notifier route read. Set
        # only when saas-api places the server from the add-on card; an
        # author's composition leaves them unset and no addon record is written.
        self.parse.add_optional(key="workflow_id", default=None, types="str")
        self.parse.add_optional(key="attempt_id", default=None, types="str")
        self.parse.add_optional(key="owner_id", default=None, types="str")

        self.workflow.add_execgroup("config0-hub:::aws::agent_server",
                                    "tf_execgroup")

        self.workflow.add_subworkflow('config0-hub:::config0_core::tf_executor')
        self.workflow.add_subworkflow('config0-hub:::aws::ec2_ssh_upload')
        self.workflow.add_subworkflow('config0-hub:::aws::tailscale_device')

        self.workflow.init_execgroups()
        self.workflow.init_subworkflows()

    def _addon_identity_set(self):
        """True only when the add-on route set the identity.

        The legacy "null"/"None" strings are TRUTHY, so they count as unset
        (the ssm_ec2_exec_eventbridge_install guard).
        """
        attempt_id = str(self.workflow.attempt_id or "")
        return attempt_id.lower() not in ("", "none", "null")

    def _addon_key(self):
        """The server's owner_state.addons key: the add-on's key with the hostname."""
        return f"{self.ADDON}:{self.workflow.hostname}"

    def _addon_resource_id(self):
        """The addon-record id (records contract): ``md5("addon:" + key)``."""
        import hashlib

        return hashlib.md5(f"addon:{self._addon_key()}".encode()).hexdigest()

    def _inputvars_path(self, name):
        """One input variable set's SSM path, /config0/{owner_id}/inputvars/{name}."""
        import os

        owner_id = os.environ.get("CONFIG0_OWNER_ID")
        if not owner_id:
            raise ValueError("CONFIG0_OWNER_ID environment variable is required")
        return f"/config0/{owner_id}/inputvars/{name}"

    def _key_parameter_paths(self):
        """The SSM paths of the named sets the instance role reads, comma-delimited for the tfvar.

        The key sets, and the join set with Tailscale on. A name that could
        widen the grant fails loud, and so does the admin set: the instance
        role never reads it.
        """
        workflow = self.workflow

        names = [("key_set_names", name.strip()) for name in workflow.key_set_names.split(",")]
        if workflow.tailscale_enabled:
            names.append(("tailscale_join_set_name", workflow.tailscale_join_set_name))
        for argument, name in names:
            if not name or any(char in name for char in "*?/"):
                raise ValueError(
                    f"{argument} must name each set, never a prefix or pattern: {name!r}"
                )
            if name == workflow.tailscale_admin_set_name:
                raise ValueError(
                    f"{argument} names the admin set {name}; the instance role never reads it"
                )
        return [self._inputvars_path(name) for _, name in names]

    def _done_prefix(self):
        """The server's own done-marker prefix in the hub tmp bucket.

        The bucket the run publisher's WATCH reads, as host orders use it;
        the submit order's fire pass puts each done endpoint under it
        (config0_cli ``handlers/agent_submit.py`` ``_done_prefix``).
        """
        return f"s3://{self.workflow.tmp_bucket}/executions/agent/{self.workflow.hostname}/"

    def _artifact_prefix(self):
        """The artifact prefix argument, or None; an s3:// prefix ending in /."""
        prefix = self.workflow.get_attr("artifact_prefix")
        if not prefix:
            return None
        if not prefix.startswith("s3://") or "/" not in prefix[len("s3://"):] or any(c in prefix for c in "*?"):
            raise ValueError(f"artifact_prefix must be s3://<bucket>/<prefix>, never a pattern: {prefix!r}")
        return prefix.rstrip("/") + "/"

    def _set_tailscale_boot(self):
        """Tailscale on: the boot join's tfvars, after checking the admin client.

        The admin keys are checked before any order, so a server never stands
        joined with no device order that could delete its device.
        """
        workflow = self.workflow

        for key in self.TAILSCALE_ADMIN_KEYS:
            if not workflow.inputvars.get(key):
                raise ValueError(
                    f"input variable set {workflow.tailscale_admin_set_name} has no {key}"
                )

        workflow.set_variable("tailscale_join_parameter_path",
                              self._inputvars_path(workflow.tailscale_join_set_name),
                              tags="tfvar",
                              types="str")
        workflow.parse.tag_key(key="tailscale_tag", tags="tfvar")

    def _insert_key_pair(self):
        """The port 22 option: upload the key pair, then open 22 to the CIDR.

        ec2_ssh_upload reads the public key from the SSH set's workflow.inputvars,
        as it does for any workflow order of the schedule, so the key never rides
        an argument.
        """
        workflow = self.workflow

        for key in ("ssh_cidr", "ssh_set_name"):
            if not workflow.get_attr(key):
                raise ValueError(f"ssh_enabled needs {key}")

        if not workflow.inputvars.get("public_key"):
            raise ValueError(
                f"input variable set {workflow.ssh_set_name} has no public_key"
            )

        key_name = f"agent-server-{workflow.hostname}"
        workflow.ec2_ssh_upload.insert(
            display=True,
            arguments={"key_name": key_name,
                       "aws_default_region": workflow.aws_default_region},
            human_description=f"Upload the SSH key pair {key_name}")

        workflow.set_variable("ssh_key_name",
                              key_name,
                              tags="tfvar",
                              types="str")
        workflow.parse.tag_key(key="ssh_cidr", tags="tfvar")

    def run_server(self):
        workflow = self.workflow

        workflow.init_variables()
        workflow.verify_variables()

        key_parameter_paths = self._key_parameter_paths()
        workflow.set_variable("key_parameter_paths",
                              ",".join(key_parameter_paths),
                              tags="tfvar",
                              types="str")

        artifact_prefix = self._artifact_prefix()
        workflow.set_variable("done_prefix",
                              self._done_prefix(),
                              tags="tfvar",
                              types="str")
        if artifact_prefix:
            workflow.set_variable("artifact_prefix",
                                  artifact_prefix,
                                  tags="tfvar",
                                  types="str")

        if workflow.tailscale_enabled:
            self._set_tailscale_boot()
        elif workflow.t3_enabled:
            raise ValueError("t3_enabled needs tailscale_enabled for private HTTPS access")

        if workflow.ssh_enabled:
            self._insert_key_pair()
        elif workflow.get_attr("ssh_cidr") or workflow.get_attr("ssh_set_name"):
            raise ValueError("ssh_cidr and ssh_set_name need ssh_enabled")

        # The presigned daemon link, minted for this run; the user data fetches it once.
        workflow.set_variable("daemon_pkg_url",
                              workflow.get_daemon_link(),
                              tags="tfvar",
                              types="str")

        tf = TFConstructor(workflow=workflow,
                           execgroup_name=workflow.tf_execgroup.name,
                           provider="aws",
                           resource_name=workflow.hostname,
                           resource_type="server")

        # The grants FIRE checks an order against (gap G4), as lists on the
        # row: the artifact prefix and the done prefix, and the named sets.
        values = {
            "aws_default_region": workflow.aws_default_region,
            "hostname": workflow.hostname,
            "artifact_prefixes": [prefix for prefix in (artifact_prefix, self._done_prefix()) if prefix],
            "key_parameter_paths": key_parameter_paths,
        }
        if self._addon_identity_set():
            # The add-on identity stamp: the same addon_id the server's addon
            # record carries.
            values["addon_id"] = self._addon_resource_id()
        if workflow.tailscale_enabled:
            # On the server row from its own order, so uninstall's refusal
            # sees it even if the device capture fails.
            values["tailscale"] = True
        tf.include(values=values)

        tf.include(values={"labels": {"lifetime": workflow.lifetime}})

        # The server record's ids, as aws_ec2_server promotes them, with the
        # instance role and the server's own queue URL beside them.
        tf.include(keys=["account_id",
                         "region",
                         "instance_id",
                         "instance_profile",
                         "iam_role_arn",
                         "queue_url"])

        # resource output to show on saas ui
        tf.output(keys=["instance_id", "private_ip", "public_ip", "queue_url"])

        workflow.tf_executor.insert(display=True, **tf.get())

        if workflow.tailscale_enabled:
            # After the server order, so its row is newer than the server row.
            workflow.tailscale_device.insert(
                display=True,
                arguments={"hostname": workflow.hostname,
                           "tailscale_tag": workflow.tailscale_tag,
                           "admin_set_name": workflow.tailscale_admin_set_name},
                human_description=f"Capture the Tailscale device {workflow.hostname}")

        return True

    def _record_tailscale_device(self):
        """Copy the device row's Tailscale fields onto the server row (gap G3).

        Through the resource upsert, which keeps the server row's created_at,
        so the device row stays the newer one for the newest-first destroy.
        """
        workflow = self.workflow

        device = workflow.get_resource(resource_type="tailscale_device",
                                       name=workflow.hostname,
                                       ref_schedule_id=workflow.schedule_id,
                                       must_be_one=True,
                                       overlay_tfstate=False)[0]
        server = workflow.get_resource(resource_type="server",
                                       name=workflow.hostname,
                                       ref_schedule_id=workflow.schedule_id,
                                       must_be_one=True,
                                       overlay_tfstate=False)[0]

        # tailscale rides again as a JSON true, the value uninstall's scan matches.
        workflow.update_resource({"tailscale": True,
                                  **{key: device[key] for key in self.TAILSCALE_DEVICE_KEYS}},
                                 **server)

    def _notify(self, status, error=None):
        """Emit the gitops status-producer order (`config0 gitops notify`).

        Without the add-on identity, workflow_id is empty and the notify
        command states there is nothing to write.
        """
        import shlex

        parts = [
            "config0", "gitops", "notify",
            f"workflow_id={self.workflow.workflow_id or ''}",
            f"owner={self.workflow.owner_id or ''}",
            "kind=addon_result",
            f"key={self._addon_key()}",
            f"attempt_id={self.workflow.attempt_id or ''}",
            f"status={status}",
            f"resource_id={self._addon_resource_id()}",
        ]
        if error:
            parts.append(f"error={error}")

        self.workflow.add_external_cmd(
            cmd=" ".join(shlex.quote(part) for part in parts),
            role="gitops/notifier/execute",
            human_description=f"AI workflows server {status} notifier",
            display=True)

    def run_notify_success(self):
        """The Tailscale fields onto the server row, then the server's addon record, INLINE.

        The addon record is written only on the add-on path, and last, so it
        never stands without the server row's Tailscale fields.
        """
        workflow = self.workflow
        workflow.init_variables()
        workflow.verify_variables()

        if workflow.tailscale_enabled:
            self._record_tailscale_device()

        if self._addon_identity_set():
            addon_id = self._addon_resource_id()
            workflow.record_resource(values={
                "_id": addon_id,
                "addon_id": addon_id,
                "resource_type": "addon",
                "provider": "aws",
                "name": workflow.hostname,
                "addon": self.ADDON,
                "hostname": workflow.hostname,
                "attempt_id": workflow.attempt_id,
                "workflow_id": workflow.workflow_id or "",
            })
        return True

    def run_notify_failure(self):
        self.workflow.init_variables()
        self.workflow.verify_variables()
        self._notify("FAILED", error="agent_server failed")
        return True

    def run(self):
        self.add_job("server")
        self.add_job("notify_success")
        self.add_job("notify_failure")

        return self.finalize_jobs()

    def schedule(self):
        sched = self.new_schedule()
        sched.job = "server"
        sched.archive.run_timeout = 1800
        sched.archive.timewait = 120
        sched.human_description = "Create the agent server and its queue"
        sched.on_success = ["notify_success"]
        sched.on_failure = ["notify_failure"]
        self.add_schedule()

        sched = self.new_schedule()
        sched.job = "notify_success"
        sched.archive.run_timeout = 300
        sched.archive.timewait = 30
        sched.human_description = "AI workflows server success notifier"
        sched.on_failure = ["notify_failure"]
        self.add_schedule()

        sched = self.new_schedule()
        sched.job = "notify_failure"
        sched.archive.run_timeout = 300
        sched.archive.timewait = 30
        sched.human_description = "AI workflows server failure notifier"
        self.add_schedule()

        return self.get_schedules()
