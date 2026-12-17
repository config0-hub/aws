"""Lint the starting branch, then allow one test-driven repair before the person decides."""

import json


def run(stackargs):
    stack = newStack(stackargs)
    stack.parse.add_required(key="task", types="str")
    stack.parse.add_required(key="hostname", types="str")
    stack.parse.add_required(key="artifact_prefix", types="str")
    stack.parse.add_required(key="repository_url", types="str")
    stack.parse.add_required(key="repository_credential_set_name", types="str")
    stack.parse.add_required(key="branch", types="str")
    stack.parse.add_required(key="run_timeout", types="int")
    stack.add_script("config0-hub:::aws::ai-code-check", "checker")
    stack.add_substack("config0-hub:::aws::checked_build")
    stack.init_variables()
    stack.init_scripts()
    stack.init_substacks()

    server = stack.get_resource(resource_type="server", hostname=stack.hostname,
                                must_be_one=True, overlay_tfstate=False)[0]
    stack.checker.run(display=True, timeout=600, human_description="Lint the starter files on the agent server",
                      env_vars={"AI_CHECK_PATH": json.dumps(["preparation", "zeeter", "lint"]), "AI_MODE": "lint",
                                "AI_INSTANCE": server["instance_id"], "AI_BRANCH": stack.branch,
                                "AI_REPOSITORY": stack.repository_url, "AI_SET_NAME": stack.repository_credential_set_name})
    stack.checked_build.insert(display=True, arguments={
        "hostname": stack.hostname, "artifact_prefix": stack.artifact_prefix, "branch": stack.branch,
        "repository_url": stack.repository_url, "repository_credential_set_name": stack.repository_credential_set_name,
        "task": stack.task, "check_mode": "repair",
    }, human_description="Run tests at most twice, then ask before opening a draft")
    return stack.get_results()
