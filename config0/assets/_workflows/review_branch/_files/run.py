"""Lint the starting branch, then allow one test-driven repair before the person decides."""

import json


def run(wf):
    wf.run_timeout = 72000
    task = wf.required("task", types="str")
    wf.optional("builder_instructions", types="str", tags="build")
    wf.required("build_command", types="str", tags="build")
    wf.required("scenarios", types="str", tags="build")
    wf.required("adapter", types="str", choices=["claude", "pi"], tags="models")
    wf.required("model", types="str", tags="models")
    wf.required("key_set_name", types="str", tags="models")
    wf.required("tester_adapter", types="str", choices=["claude", "pi"], tags="build")
    wf.required("tester_model", types="str", tags="build")
    wf.required("tester_key_set_name", types="str", tags="build")
    hostname = wf.required("hostname", types="str")
    artifact_prefix = wf.required("artifact_prefix", types="str")
    repository_url = wf.required("repository_url", types="str")
    repository_credential_set_name = wf.required("repository_credential_set_name", types="str")
    branch = wf.required("branch", types="str")

    wf.add_script("config0-hub:::aws::ai-code-check", "checker")
    wf.add_subworkflow("config0-hub:::aws::checked_build")

    server = wf.get_resource(resource_type="server", hostname=hostname,
                             must_be_one=True, overlay_tfstate=False)[0]
    wf.scripts.checker.run(display=True, timeout=600, human_description="Lint the starter files on the agent server",
                           env_vars={"AI_CHECK_PATH": json.dumps(["preparation", "zeeter", "lint"]), "AI_MODE": "lint",
                                     "AI_INSTANCE": server["instance_id"], "AI_BRANCH": branch,
                                     "AI_REPOSITORY": repository_url, "AI_SET_NAME": repository_credential_set_name})
    wf.workflows.checked_build.insert(display=True, arguments={
        "hostname": hostname, "artifact_prefix": artifact_prefix, "branch": branch,
        "repository_url": repository_url, "repository_credential_set_name": repository_credential_set_name,
        **wf.get_tagged_vars(tag="models"), "task": task + "\nRun the formatter and "
        "local tests before pushing. On repair, apply the reported formatting command to this checkout, "
        "then fix remaining failures and rerun their tests.", "check_mode": "repair",
        **wf.get_tagged_vars(tag="build"),
    }, human_description="Run tests at most twice, then ask before opening a draft")
