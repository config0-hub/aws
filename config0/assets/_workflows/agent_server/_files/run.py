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

import re

from config0_publisher.terraform import TFConstructor


class Main(newSchedWorkflow):
    """Create one agent server (provisional) and its own SQS queue.

    The `server` job runs one Terraform order on the `agent_server` execgroup:
    the instance role and profile, the security group, the instance and the
    queue. By default the server sits in a private subnet with no inbound
    port, no key pair and no public address, and is reached over Session
    Manager. A private subnet without NAT egress fails the plan before the
    server exists. The port 22 option first uploads a key pair through
    `ec2_ssh_upload`, from the SSH set's `public_key` in wf.inputvars.

    Every server is a t3.micro. Another instance_type fails the run before
    any order, and the Terraform plan refuses it too.

    Every server runs the runner daemon (provisional). The run asks saas-api
    for the presigned daemon link (`wf.get_daemon_link()`), and the user
    data fetches it once at first boot, installs the two agent CLIs and the
    daemon, and starts it on the server's own queue. Later boots start the
    installed copy; delete and re-add a server to take a newer release.

    With Ovis chat on, the same server also carries signed-in order
    conversations through the runner's own outbound HTTPS. It opens no port.

    With Tailscale on, the server joins the customer's tailnet at first boot:
    its instance role reads the `tailscale_join` set by name, and its user
    data carries the parameter path, never a secret. After the server order,
    a `tailscale_device` subworkflow order reads the device with the
    `tailscale_admin` client from wf.inputvars; its row is newer than the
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

        self.workflow.add_execgroup("config0-hub:::aws::agent_server",
                                    "tf_execgroup")

        self.workflow.add_subworkflow('config0-hub:::config0_core::tf_executor')
        self.workflow.add_subworkflow('config0-hub:::aws::ec2_ssh_upload')
        self.workflow.add_subworkflow('config0-hub:::aws::tailscale_device')

    def _declare_common_inputs(self):
        wf = self.wf

        # Names the instance and its role, profile, security group and queue.
        wf.required("hostname", tags="tfvar,db", types="str")

        # Private by default: the run fails before the server exists unless
        # the subnet's route table sends 0.0.0.0/0 to a NAT gateway.
        wf.required("subnet_id", tags="tfvar,db", types="str")

        # The public-subnet option: a public address, no NAT egress check.
        # aws_ec2_server defaults its public address to true; this workflow does not.
        wf.optional("public_subnet", default="false", tags="tfvar", types="bool")
        wf.required("aws_default_region", tags="tfvar,resource,db,tf_exec_env", types="str")

        # Instance inputs, as aws_ec2_server takes them. run_server accepts
        # only t3.micro.
        wf.optional("instance_type", default="t3.micro", tags="tfvar,db", types="str")
        wf.optional("ami_filter",
                    default='ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*',
                    tags="tfvar",
                    types="str")

        # default is canonical
        wf.optional("ami_owner", default='099720109477', tags="tfvar", types="str")
        wf.optional("disktype", default="gp2", tags="tfvar", types="str")
        wf.optional("disksize", default="20", tags="tfvar", types="int")

        # The port 22 option, off by default. On, it needs the CIDR and the
        # name of the SSH input variable set saas-api references on the
        # schedule; the public key arrives in wf.inputvars, never as an
        # argument.
        wf.optional("ssh_enabled", default="false", types="bool")
        wf.optional("ssh_cidr", types="str")
        wf.optional("ssh_set_name", types="str")

        # The key input variable sets the instance role may read, each by
        # name, never the input-variable prefix.
        wf.optional("key_set_names", types="str")

        # The customer's bucket prefix, s3://<bucket>/<prefix>/, the server
        # reads its briefs from and writes each order's artifacts under. FIRE
        # refuses an order whose artifact prefix lies outside it. Unset, the
        # server's only grant is its done prefix, so it takes no order.
        wf.optional("artifact_prefix", types="str")

        # The runner daemon's worktree pruning age, in days (design A3).
        wf.optional("prune_age_days", default=7, tags="tfvar", types="int")

        # The orders the daemon runs at once. Unset, it runs one per two vCPUs.
        wf.optional("max_concurrent", tags="tfvar", types="int")

        # Tailscale, off by default; the add-on route turns it on. On, the
        # instance role also reads the join set by name and the server joins
        # at boot. The admin set reaches workflow orders only, through the
        # reference row saas-api writes on the schedule; the join set is never
        # a reference.
        wf.optional("tailscale_enabled", default="false", types="bool")

        # One shared T3 Code service behind Tailscale Serve on this server.
        wf.optional("t3_enabled", default="false", tags="tfvar", types="bool")

        # Order chat uses a local T3 service without a private workspace.
        wf.optional("t3_chat_enabled", default="false", tags="tfvar", types="bool")

        # Order chat uses the runner's local Ovis and Herdr runtime. Off by
        # default, and only one chat runtime fits on a server.
        wf.optional("ovis_chat_enabled", default="false", tags="tfvar", types="bool")

        wf.optional("tailscale_join_set_name", default="tailscale_join", types="str")
        wf.optional("tailscale_admin_set_name", default="tailscale_admin", types="str")
        wf.optional("tailscale_tag", default="tag:config0", types="str")

        # The server row's labels_lifetime (provisional): a selection
        # convention, permanent for the add-on's servers.
        wf.required("lifetime", default="permanent", choices=["per_run", "permanent"], types="str")

        # The add-on identity run_complete and the notifier route read. Set
        # only when saas-api places the server from the add-on card; an
        # author's composition leaves them unset and no addon record is written.
        wf.optional("workflow_id", default=None, types="str")
        wf.optional("attempt_id", default=None, types="str")
        wf.optional("owner_id", default=None, types="str")

    def _addon_identity_set(self):
        """True only when the add-on route set the identity.

        The legacy "null"/"None" strings are TRUTHY, so they count as unset
        (the ssm_ec2_exec_eventbridge_install guard).
        """
        wf = self.wf
        attempt_id = str(wf.vars.attempt_id or "")
        return attempt_id.lower() not in ("", "none", "null")

    def _addon_key(self):
        """The server's owner_state.addons key: the add-on's key with the hostname."""
        wf = self.wf
        return f"{self.ADDON}:{wf.vars.hostname}"

    def _addon_resource_id(self):
        """The addon-record id (records contract): ``md5("addon:" + key)``."""
        import hashlib

        return hashlib.md5(f"addon:{self._addon_key()}".encode()).hexdigest()

    def _chat_option(self):
        """The order chat argument that is on, or None. Refuses what chat cannot share a server with."""
        wf = self.wf

        if wf.vars.ovis_chat_enabled:
            option, others = "ovis_chat_enabled", ("t3_chat_enabled", "t3_enabled", "tailscale_enabled", "ssh_enabled")
        elif wf.vars.t3_chat_enabled:
            option, others = "t3_chat_enabled", ("t3_enabled", "tailscale_enabled", "ssh_enabled")
        else:
            return None
        if wf.vars.lifetime != "permanent":
            raise ValueError(f"{option} needs lifetime=permanent")
        if any(wf.get_attr(other) for other in others):
            raise ValueError(f"{option} cannot use {', '.join(others[:-1])} or {others[-1]}")
        if not re.fullmatch(r"s3://[^/\s*?]+/[^/\s*?][^\s*?]*", wf.get_attr("artifact_prefix") or ""):
            raise ValueError(f"{option} needs artifact_prefix s3://<bucket>/<prefix>")
        return option

    def _inputvars_path(self, name):
        """One input variable set's SSM path, /config0/{owner_id}/inputvars/{name}."""
        import os

        owner_id = os.environ.get("CONFIG0_OWNER_ID")
        if not owner_id:
            raise ValueError("CONFIG0_OWNER_ID environment variable is required")
        return f"/config0/{owner_id}/inputvars/{name}"

    def _key_parameter_paths(self, chat_option):
        """The SSM paths of the named sets the instance role reads, comma-delimited for the tfvar.

        The key sets, and the join set with Tailscale on. A name that could
        widen the grant fails loud, and so does the admin set: the instance
        role never reads it.
        """
        wf = self.wf

        sets = wf.get_attr("key_set_names")
        if sets is None:
            sets = "" if chat_option else "CLAUDE_CODE_OAUTH_TOKEN,ANTHROPIC_API_KEY,OPENAI_API_KEY"
        names = [("key_set_names", name.strip()) for name in sets.split(",")]
        if chat_option:
            if ("key_set_names", "OPENAI_API_KEY") not in names:
                raise ValueError(f"{chat_option} needs OPENAI_API_KEY in key_set_names")
            if any(name in ("tailscale_join", "tailscale_admin", wf.vars.tailscale_join_set_name)
                   or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name) for _, name in names):
                raise ValueError(f"{chat_option} needs named input variable sets without Tailscale credentials")
        if wf.vars.tailscale_enabled:
            names.append(("tailscale_join_set_name", wf.vars.tailscale_join_set_name))
        for argument, name in names:
            if not name or any(char in name for char in "*?/"):
                raise ValueError(
                    f"{argument} must name each set, never a prefix or pattern: {name!r}"
                )
            if name == wf.vars.tailscale_admin_set_name:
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
        wf = self.wf
        return f"s3://{wf.tmp_bucket}/executions/agent/{wf.vars.hostname}/"

    def _artifact_prefix(self):
        """The artifact prefix argument, or None; an s3:// prefix ending in /."""
        wf = self.wf
        prefix = wf.get_attr("artifact_prefix")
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
        wf = self.wf

        for key in self.TAILSCALE_ADMIN_KEYS:
            if not wf.inputvars.get(key):
                raise ValueError(
                    f"input variable set {wf.vars.tailscale_admin_set_name} has no {key}"
                )

        wf.set_variable("tailscale_join_parameter_path",
                        self._inputvars_path(wf.vars.tailscale_join_set_name),
                        tags="tfvar",
                        types="str")
        wf.parse.tag_key(key="tailscale_tag", tags="tfvar")

    def _insert_key_pair(self):
        """The port 22 option: upload the key pair, then open 22 to the CIDR.

        ec2_ssh_upload reads the public key from the SSH set's wf.inputvars,
        as it does for any workflow order of the schedule, so the key never rides
        an argument.
        """
        wf = self.wf

        for key in ("ssh_cidr", "ssh_set_name"):
            if not wf.get_attr(key):
                raise ValueError(f"ssh_enabled needs {key}")

        if not wf.inputvars.get("public_key"):
            raise ValueError(
                f"input variable set {wf.vars.ssh_set_name} has no public_key"
            )

        key_name = f"agent-server-{wf.vars.hostname}"
        wf.workflows.ec2_ssh_upload.insert(
            display=True,
            arguments={"key_name": key_name,
                       "aws_default_region": wf.vars.aws_default_region},
            human_description=f"Upload the SSH key pair {key_name}")

        wf.set_variable("ssh_key_name",
                        key_name,
                        tags="tfvar",
                        types="str")
        wf.parse.tag_key(key="ssh_cidr", tags="tfvar")

    def run_server(self):
        wf = self.wf
        self._declare_common_inputs()
        wf.verify_variables()

        # Raised here, not as choices, which would replace another size with the default without saying so.
        if wf.vars.instance_type != "t3.micro":
            raise ValueError(f"agent_server needs instance_type=t3.micro, got {wf.vars.instance_type!r}")

        chat_option = self._chat_option()
        key_parameter_paths = self._key_parameter_paths(chat_option)
        wf.set_variable("key_parameter_paths",
                        ",".join(key_parameter_paths),
                        tags="tfvar",
                        types="str")

        artifact_prefix = self._artifact_prefix()
        wf.set_variable("done_prefix",
                        self._done_prefix(),
                        tags="tfvar",
                        types="str")
        if artifact_prefix:
            wf.set_variable("artifact_prefix",
                            artifact_prefix,
                            tags="tfvar",
                            types="str")

        if wf.vars.tailscale_enabled:
            self._set_tailscale_boot()
        elif wf.vars.t3_enabled:
            raise ValueError("t3_enabled needs tailscale_enabled for private HTTPS access")

        if wf.vars.ssh_enabled:
            self._insert_key_pair()
        elif wf.get_attr("ssh_cidr") or wf.get_attr("ssh_set_name"):
            raise ValueError("ssh_cidr and ssh_set_name need ssh_enabled")

        # The presigned daemon link, minted for this run; the user data fetches it once.
        wf.set_variable("daemon_pkg_url",
                        wf.get_daemon_link(),
                        tags="tfvar",
                        types="str")

        tf = TFConstructor(workflow=wf,
                           execgroup_name=wf.execgroups.tf_execgroup.name,
                           provider="aws",
                           resource_name=wf.vars.hostname,
                           resource_type="server")

        # The grants FIRE checks an order against (gap G4), as lists on the
        # row: the artifact prefix and the done prefix, and the named sets.
        values = {
            "aws_default_region": wf.vars.aws_default_region,
            "hostname": wf.vars.hostname,
            "artifact_prefixes": [prefix for prefix in (artifact_prefix, self._done_prefix()) if prefix],
            "key_parameter_paths": key_parameter_paths,
        }
        if self._addon_identity_set():
            # The add-on identity stamp: the same addon_id the server's addon
            # record carries.
            values["addon_id"] = self._addon_resource_id()
        if wf.vars.tailscale_enabled:
            # On the server row from its own order, so uninstall's refusal
            # sees it even if the device capture fails.
            values["tailscale"] = True
        tf.include(values=values)

        labels = {"lifetime": wf.vars.lifetime}
        if chat_option:
            # FIRE checks the row value and, for Ovis, the label. An order can select by the label.
            tf.include(values={chat_option: True})
            labels[chat_option] = "true"
        tf.include(values={"labels": labels})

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

        wf.workflows.tf_executor.insert(display=True, **tf.get())

        if wf.vars.tailscale_enabled:
            # After the server order, so its row is newer than the server row.
            wf.workflows.tailscale_device.insert(
                display=True,
                arguments={"hostname": wf.vars.hostname,
                           "tailscale_tag": wf.vars.tailscale_tag,
                           "admin_set_name": wf.vars.tailscale_admin_set_name},
                human_description=f"Capture the Tailscale device {wf.vars.hostname}")

        return True

    def _record_tailscale_device(self):
        """Copy the device row's Tailscale fields onto the server row (gap G3).

        Through the resource upsert, which keeps the server row's created_at,
        so the device row stays the newer one for the newest-first destroy.
        """
        wf = self.wf

        device = wf.get_resource(resource_type="tailscale_device",
                                 name=wf.vars.hostname,
                                 ref_schedule_id=wf.schedule_id,
                                 must_be_one=True,
                                 overlay_tfstate=False)[0]
        server = wf.get_resource(resource_type="server",
                                 name=wf.vars.hostname,
                                 ref_schedule_id=wf.schedule_id,
                                 must_be_one=True,
                                 overlay_tfstate=False)[0]

        # tailscale rides again as a JSON true, the value uninstall's scan matches.
        wf.update_resource({"tailscale": True,
                            **{key: device[key] for key in self.TAILSCALE_DEVICE_KEYS}},
                           **server)

    def _notify(self, status, error=None):
        """Emit the gitops status-producer order (`config0 gitops notify`).

        Without the add-on identity, workflow_id is empty and the notify
        command states there is nothing to write.
        """
        import shlex

        wf = self.wf
        parts = [
            "config0", "gitops", "notify",
            f"workflow_id={wf.vars.workflow_id or ''}",
            f"owner={wf.vars.owner_id or ''}",
            "kind=addon_result",
            f"key={self._addon_key()}",
            f"attempt_id={wf.vars.attempt_id or ''}",
            f"status={status}",
            f"resource_id={self._addon_resource_id()}",
        ]
        if error:
            parts.append(f"error={error}")

        wf.add_external_cmd(
            cmd=" ".join(shlex.quote(part) for part in parts),
            role="gitops/notifier/execute",
            human_description=f"AI workflows server {status} notifier",
            display=True)

    def run_notify_success(self):
        """The Tailscale fields onto the server row, then the server's addon record, INLINE.

        The addon record is written only on the add-on path, and last, so it
        never stands without the server row's Tailscale fields.
        """
        wf = self.wf
        self._declare_common_inputs()
        wf.verify_variables()

        if wf.vars.tailscale_enabled:
            self._record_tailscale_device()

        if self._addon_identity_set():
            addon_id = self._addon_resource_id()
            wf.record_resource(values={
                "_id": addon_id,
                "addon_id": addon_id,
                "resource_type": "addon",
                "provider": "aws",
                "name": wf.vars.hostname,
                "addon": self.ADDON,
                "hostname": wf.vars.hostname,
                "attempt_id": wf.vars.attempt_id,
                "workflow_id": wf.vars.workflow_id or "",
            })
        return True

    def run_notify_failure(self):
        wf = self.wf
        self._declare_common_inputs()
        wf.verify_variables()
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
