"""Record the epic, add one Run Workflow per open ticket at once, then wait for each ticket's run."""

import copy
import json
import time

import yaml


def run(wf):
    epic_key = wf.required("epic_key", types="list")
    ticket_key = wf.required("ticket_key", types="list")
    owner = wf.required("owner", types="str")
    wait_seconds = wf.required("wait_seconds", types="int")
    ticket_config = wf.required("ticket_config", types="dict")
    parent_ticket = wf.optional("parent_ticket", types="str", default="")
    parent_run_id = wf.optional("parent_run_id", types="str", default="")
    wf.add_script("config0-hub:::aws::record-ticket", "record_ticket")
    wf.add_script("config0-hub:::aws::add-run-definition", "start_run_definition")

    epic = wf.run_store.get(epic_key)
    if not epic:
        raise ValueError(f"No epic was read from Linear at {epic_key}")
    workflows = ticket_config.get("workflows") or {}
    if len(workflows) != 1:
        raise ValueError(f"ticket_config must name exactly one workflow, the one that works a ticket. It names {len(workflows)}")
    (name,) = workflows

    wf.scripts.record_ticket.run(display=True, timeout=60, human_description="Record the epic's ticket",
                                 env_vars={"TICKET_REF": epic["identifier"], "PARENT_TICKET": parent_ticket,
                                           "PARENT_RUN_ID": parent_run_id})

    # One deadline for every add and every wait. A run id ends in its own random part, so a second
    # start of the epic gives each ticket a new Run Workflow name.
    deadline = int(time.time()) + wait_seconds
    suffix = wf.run_id.rsplit("_", 1)[-1]
    wf.set_parallel()
    for ticket in epic["tickets"]:
        config = copy.deepcopy(ticket_config)
        arguments = config["workflows"][name].setdefault("arguments", {})
        arguments.update(ticket_ref=ticket["identifier"], parent_ticket=epic["identifier"],
                         parent_run_id=wf.run_id)
        request = {"owner": owner, "run_definition_name": f"{ticket['identifier']}-{suffix}".lower(),
                   "yml_content": yaml.safe_dump(config, sort_keys=False), "project": epic["identifier"]}
        wf.scripts.start_run_definition.run(
            display=True, retries=1, timeout=600,
            human_description=f"Add the Run Workflow for {ticket['identifier']}",
            env_vars={"RUN_DEFINITION_PATH": json.dumps([*ticket_key, ticket["identifier"]]),
                      "RUN_DEFINITION_DEADLINE": str(deadline), "RUN_DEFINITION_REQUEST": json.dumps(request)})
    wf.unset_parallel()

    # A wait on a run that already closed returns at once, so waiting one after another costs no time.
    for ticket in epic["tickets"]:
        wf.add_run_wait_order(run_definition_path=[*ticket_key, ticket["identifier"]],
                              run_definition_deadline=deadline,
                              human_description=f"Wait for the run of {ticket['identifier']}")
