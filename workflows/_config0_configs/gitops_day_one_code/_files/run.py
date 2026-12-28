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


class Main(newSchedWorkflow):
    """Write a finished run_definition's execution groups into the user's GitOps
    repo as two direct commits on main: the day-one code folders, then the managed
    private replay workflow (plan "Day-one code" contract; replay plan phase 2
    build step 4, human decision 2026-09-14: no pull request).

    One work job plus the gitops status-producer notifiers:

        day_one_code        `config0 gitops day-one-code ...` — the CLI verb does
                         everything: frontier check, replay-graph join,
                         translation, repo tree from the source zips and the
                         execgroups' published blobs, the day-one code commit and
                         the managed-workflow commit pushed directly to main,
                         allowed_state_pairs registration, the `pipeline`
                         record. Idempotent on `<run_definition_id>:<frontier_hash>`
                         — a duplicate run returns the same commits.
        notify_success / notify_failure
                         one typed run_result row through `config0 gitops
                         notify` (plan "Status producer"); the work job fails
                         into notify_failure through on_failure.

    The user's PAT never rides this workflow: the CLI verb reads it from the SSM
    clone-token path recorded on the openci-tf addon record.
    """

    def __init__(self, workflowargs):
        newSchedWorkflow.__init__(self, workflowargs)

        # The SOURCE run_definition's identity, FROZEN at its first dispatch —
        # saas-api passes it from the run_definition_config row's data.gitops.
        # Not "run_definition_id" / "run_definition_name": both are Workflow built-ins bound to
        # the DISPATCH run_definition (the internal c0-day-one-code-<name> run_definition this
        # workflow runs under) and the runtime refuses declared keys that shadow
        # one. Under the built-in name the frontier check targeted the
        # dispatch run_definition and could never see itself completed (defect 34).
        self.parse.add_required(key="gitops_run_definition_id", types="str")
        self.parse.add_required(key="gitops_run_definition_name", types="str")
        self.parse.add_required(key="owner_id", types="str")
        self.parse.add_required(key="repo_owner", types="str")   # GitHub owner
        self.parse.add_required(key="repo_name", types="str")    # bare repo name

        # Status-producer identity (plan "Status producer" contract).
        self.parse.add_required(key="workflow_id", types="str")
        self.parse.add_required(key="attempt_id", types="str")

        # Tenant state bucket; falls back to the worker-derived stateful bucket.
        self.parse.add_optional(key="state_bucket", default=None, types="str")

    def _init_common(self):
        import hashlib

        if not self.workflow.state_bucket:
            self.workflow.set_variable("state_bucket",
                                       self.workflow.bucket_names["stateful"])

        # The pipeline record's deterministic id — the same recipe the
        # config0_cli record builder applies (md5("pipeline:" + run_definition_id)).
        self.workflow.set_variable(
            "pipeline_resource_id",
            hashlib.md5(f"pipeline:{self.workflow.gitops_run_definition_id}".encode()).hexdigest())

    def _notify(self, status, error=None):
        """Emit the gitops status-producer order (`config0 gitops notify`)."""
        import shlex

        parts = [
            "config0", "gitops", "notify",
            f"workflow_id={self.workflow.workflow_id}",
            f"owner={self.workflow.owner_id}",
            "kind=run_result",
            f"key=day-one-code:{self.workflow.gitops_run_definition_id}",
            f"attempt_id={self.workflow.attempt_id}",
            f"status={status}",
            f"resource_id={self.workflow.pipeline_resource_id}",
        ]
        if error:
            parts.append(f"error={error}")

        self.workflow.add_external_cmd(
            cmd=" ".join(shlex.quote(part) for part in parts),
            role="gitops/notifier/execute",
            human_description=f"gitops day-one code {status} notifier",
            display=True)

    def run_day_one_code(self):
        import shlex

        self.workflow.init_variables()
        self.workflow.verify_variables()
        self._init_common()

        parts = [
            "config0", "gitops", "day-one-code",
            f"run_definition_id={self.workflow.gitops_run_definition_id}",
            f"run_definition_name={self.workflow.gitops_run_definition_name}",
            f"owner_id={self.workflow.owner_id}",
            f"repo_owner={self.workflow.repo_owner}",
            f"repo_name={self.workflow.repo_name}",
            f"state_bucket={self.workflow.state_bucket}",
        ]
        self.workflow.add_external_cmd(
            cmd=" ".join(shlex.quote(part) for part in parts),
            role="gitops/tenant/execute",
            human_description="gitops day-one code: assemble the repo tree and commit to main",
            display=True)
        return True

    def run_notify_success(self):
        self.workflow.init_variables()
        self.workflow.verify_variables()
        self._init_common()
        self._notify("COMPLETED")
        return True

    def run_notify_failure(self):
        self.workflow.init_variables()
        self.workflow.verify_variables()
        self._init_common()
        self._notify("FAILED", error="gitops day-one code failed")
        return True

    def run(self):
        self.add_job("day_one_code")
        self.add_job("notify_success")
        self.add_job("notify_failure")

        return self.finalize_jobs()

    def schedule(self):
        # day_one_code -> notify_success; every failure exit reaches
        # notify_failure through on_failure. Nothing to destroy: the commits
        # and pipeline record outlive the run by design (plan
        # "Removal rules": retained GitHub history; records swept elsewhere).
        sched = self.new_schedule()
        sched.job = "day_one_code"
        sched.archive.run_timeout = 1200
        sched.archive.timewait = 30
        sched.human_description = "gitops day-one code: repo tree + commits on main"
        sched.on_success = ["notify_success"]
        sched.on_failure = ["notify_failure"]
        self.add_schedule()

        sched = self.new_schedule()
        sched.job = "notify_success"
        sched.archive.run_timeout = 300
        sched.archive.timewait = 30
        sched.human_description = "gitops day-one code: success notifier"
        sched.on_failure = ["notify_failure"]
        self.add_schedule()

        sched = self.new_schedule()
        sched.job = "notify_failure"
        sched.archive.run_timeout = 300
        sched.archive.timewait = 30
        sched.human_description = "gitops day-one code: failure notifier"
        self.add_schedule()

        return self.get_schedules()
