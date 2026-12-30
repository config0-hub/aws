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


def run(wf):
    """Emit one evaluation order: the deterministic verdict on one call of an attempt (design I5, J2).

    agent_call inserts this workflow after its submit order. The order has the
    role agent/evaluate and runs one pass (config0_cli handlers/agent_evaluate.py).
    It reads the attempt_groups row and the call's result and event log under
    the call's artifact prefix, runs the deterministic checks, and writes the
    row once.

    call work, writes_evaluated yes: evaluated with outcome succeeded;
    attempt n+1 with brief n+1; or, on the last attempt, evaluated with
    outcome failed, which exits non-zero. call work, writes_evaluated no:
    the outcome and the refs on attempts[n], exit 0 either way; the ask
    order decides. call review (writes_evaluated no): the score, review_ref
    and log_ref, only after the review's checks; a bad review writes
    nothing and exits non-zero. call judge (writes_evaluated no): the
    judge's checked task result at run_store_key in the run store, found
    through the agent_result row named call_name; the row is never written.

    retries=2 is two passes, one retry (design I7): the retry reads the row
    first, so a write that landed is never repeated.
    """

    # The attempt_groups row's _id and this order's attempt number. Both ride
    # the order's top level, so the run publisher's sweep finds the order.
    attempt_group_id = wf.required("attempt_group_id", types="str")
    attempt = wf.required("attempt", types="int")

    # Which attempts[n] sub-entry the evaluation reads (design J).
    call = wf.required("call", choices=["work", "review", "judge"], types="str")

    # yes: this order is the attempt's last order and writes evaluated.
    # no: an ask order follows and writes it; a review is always no.
    writes_evaluated = wf.required("writes_evaluated", choices=["yes", "no"], types="str")

    # The author's rules over the task result, a JSON Schema as a JSON
    # string (provisional). Unset, the acceptance check passes.
    acceptance_schema = wf.optional("acceptance_schema", types="str")

    # A judge: its submit order's agent_result row name, and the run store
    # path its verdict is written at, a JSON list whose attempt is an int.
    call_name = wf.optional("call_name", types="str")
    run_store_key = wf.optional("run_store_key", types="str")

    if call != "work" and writes_evaluated == "yes":
        raise ValueError(f"a {call} call never writes evaluated: the ask order after it does "
                         "(writes_evaluated no)")

    overide_values = {
        "call": call,
        "writes_evaluated": writes_evaluated,
    }
    if wf.get_attr("acceptance_schema"):
        overide_values["acceptance_schema"] = acceptance_schema
    if call == "judge":
        if not wf.get_attr("call_name") or not wf.get_attr("run_store_key"):
            raise ValueError("a judge's evaluation needs call_name and run_store_key")
        overide_values.update(call_name=call_name, run_store_key=run_store_key)

    wf.add_agent_evaluate_order(arguments=overide_values,
                                attempt_group_id=attempt_group_id,
                                attempt=attempt,
                                human_description=f"Evaluate the {call} of attempt {attempt}")
