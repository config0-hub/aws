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
    """Run one day-2 pipeline action (plan phase 6, "Execution, one model").

    One work job plus the gitops status-producer notifiers (the same shape as
    ``gitops_day_one_code``):

        pipeline_run     `config0 gitops pipeline-run ...` — the CLI verb does
                         everything: reads the `pipeline` / `pipeline_run` /
                         addon records from QHost, binds the commit per the
                         PR-activation contract, dispatches read actions
                         (plan/drift/report) as one SigV4 POST /runs with the
                         status polled from openci-tf's run registry, drives
                         mutations (apply/destroy) through the PR state
                         machine on the day-one code PR, and mints steps of kind
                         ssm_ec2_exec onto the existing `orders add host`
                         path. Every openci run id / comment id / order id is
                         persisted on the `pipeline_run` record before the
                         next side effect, so a killed run resumes from the
                         failed step when the order retries.
        notify_success / notify_failure
                         one typed run_result row through `config0 gitops
                         notify` (plan "Status producer"), key
                         `pipeline_run:<run_definition_id>:<request_id>`; the work
                         job fails into notify_failure through on_failure.

    The user's PAT never rides this workflow: the CLI verb reads it from the SSM
    clone-token path recorded on the openci-tf addon record.
    """

    def __init__(self, workflowargs):
        newSchedWorkflow.__init__(self, workflowargs)

        # The SOURCE run_definition's identity — saas-api resolves it at dispatch and
        # writes the pipeline_run record before placing this order.
        # Not "run_definition_id" / "run_definition_name": both are Workflow built-ins bound to
        # the DISPATCH run_definition (the internal run_definition this workflow runs under)
        # and the runtime refuses declared keys that shadow one (defect 34).
        self.parse.add_required(key="gitops_run_definition_id", types="str")
        self.parse.add_required(key="gitops_run_definition_name", types="str")
        self.parse.add_required(key="owner_id", types="str")
        self.parse.add_required(key="action", types="str",
                                choices=["plan", "drift", "report",
                                         "apply", "destroy"])
        self.parse.add_required(key="request_id", types="str")

        # Optional single-step targeting (read actions only; the verb refuses
        # it on mutations).
        self.parse.add_optional(key="step", default=None, types="str")

        # Status-producer identity (plan "Status producer" contract).
        self.parse.add_required(key="workflow_id", types="str")
        self.parse.add_required(key="attempt_id", types="str")

    def _init_common(self):
        import hashlib

        # The pipeline_run record's deterministic id — the same recipe the
        # config0_cli record builder applies
        # (md5("pipeline_run:" + run_definition_id + ":" + request_id)).
        self.workflow.set_variable(
            "run_resource_id",
            hashlib.md5(
                f"pipeline_run:{self.workflow.gitops_run_definition_id}:{self.workflow.request_id}"
                .encode()).hexdigest())

    def _notify(self, status, error=None):
        """Emit the gitops status-producer order (`config0 gitops notify`)."""
        import shlex

        parts = [
            "config0", "gitops", "notify",
            f"workflow_id={self.workflow.workflow_id}",
            f"owner={self.workflow.owner_id}",
            "kind=run_result",
            f"key=pipeline_run:{self.workflow.gitops_run_definition_id}:{self.workflow.request_id}",
            f"attempt_id={self.workflow.attempt_id}",
            f"status={status}",
            f"resource_id={self.workflow.run_resource_id}",
        ]
        if error:
            parts.append(f"error={error}")

        self.workflow.add_external_cmd(
            cmd=" ".join(shlex.quote(part) for part in parts),
            role="gitops/notifier/execute",
            human_description=f"gitops pipeline run {status} notifier",
            display=True)

    def run_pipeline_run(self):
        import shlex

        self.workflow.init_variables()
        self.workflow.verify_variables()
        self._init_common()

        parts = [
            "config0", "gitops", "pipeline-run",
            f"run_definition_id={self.workflow.gitops_run_definition_id}",
            f"run_definition_name={self.workflow.gitops_run_definition_name}",
            f"owner_id={self.workflow.owner_id}",
            f"action={self.workflow.action}",
            f"request_id={self.workflow.request_id}",
        ]
        if self.workflow.step:
            parts.append(f"step={self.workflow.step}")
        self.workflow.add_external_cmd(
            cmd=" ".join(shlex.quote(part) for part in parts),
            role="gitops/tenant/execute",
            human_description=f"gitops pipeline run: {self.workflow.action}",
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
        self._notify("FAILED", error="gitops pipeline run failed")
        return True

    def run(self):
        self.add_job("pipeline_run")
        self.add_job("notify_success")
        self.add_job("notify_failure")

        return self.finalize_jobs()

    def schedule(self):
        # pipeline_run -> notify_success; every failure exit reaches
        # notify_failure through on_failure. Nothing to destroy: the PR
        # comments and openci runs are retained history, and minted ssm host
        # orders settle inside this job's stage (they are its child orders).
        sched = self.new_schedule()
        sched.job = "pipeline_run"
        sched.archive.run_timeout = 4800
        sched.archive.timewait = 30
        sched.human_description = "gitops pipeline run: dispatch and drive"
        sched.on_success = ["notify_success"]
        sched.on_failure = ["notify_failure"]
        self.add_schedule()

        sched = self.new_schedule()
        sched.job = "notify_success"
        sched.archive.run_timeout = 300
        sched.archive.timewait = 30
        sched.human_description = "gitops pipeline run: success notifier"
        sched.on_failure = ["notify_failure"]
        self.add_schedule()

        sched = self.new_schedule()
        sched.job = "notify_failure"
        sched.archive.run_timeout = 300
        sched.archive.timewait = 30
        sched.human_description = "gitops pipeline run: failure notifier"
        self.add_schedule()

        return self.get_schedules()
