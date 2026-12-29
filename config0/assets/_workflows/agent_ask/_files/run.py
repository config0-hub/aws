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


def run(workflowargs):
    """Emit one ask order: the last order of an attempt in layer 2 (design J2, J3).

    The order has the role agent/ask and two passes (config0_cli
    handlers/agent_ask.py). Its fire pass reads the attempt_groups row:
    work that succeeded with no review, or a score at or above threshold,
    closes the attempt succeeded with no person; otherwise it composes
    brief n+1 by rule from the review's findings or the failed check, or,
    when interactive is yes, parks for the person. A failed build check
    never asks: the next attempt starts by rule, and on the last attempt
    the run fails. The last attempt's failed work closes the attempt
    failed. Its finalize pass applies the person's answer: accept, stop,
    or brief n+1 while another attempt remains. A person's text alone is
    brief n+1 on the row then. attempt_with_review adds it to the task.

    threshold set means the composition reviews the work; unset, it does
    not. retries=1, one run: no answer by the park's expire_at settles the
    order timed_out with no second park. The park lasts answer_wait_seconds
    from the fire pass; the order's own timeout stays the short pass.

    Author warning: answer_wait_seconds, every submit order's
    phase2complete_timeout, every evaluation pass and the finalize passes
    must fit inside the run's run_timeout; no clock is ever extended, and a
    longer value is the author's mistake.
    """

    workflow = newWorkflow(workflowargs)

    # The attempt_groups row's _id and this order's attempt number. Both ride
    # the order's top level, so the run publisher's sweep finds the order.
    workflow.parse.add_required(key="attempt_group_id",
                                types="str")

    workflow.parse.add_required(key="attempt",
                                types="int")

    # The score from 0 to 10 at or above which the attempt succeeds with no
    # person. Unset: the composition has no review.
    workflow.parse.add_optional(key="threshold",
                                types="int")

    # yes: below the threshold, or failed work with attempts left, parks
    # for the person. A failed build check never asks: the next attempt
    # starts by rule, and on the last attempt the run fails.
    # A string: a bare YAML yes would arrive as a boolean.
    workflow.parse.add_optional(key="interactive",
                                default="no",
                                choices=["yes", "no"],
                                types="str")

    # How long the park waits for the person: 8 h (decided 2026-10-25).
    workflow.parse.add_optional(key="answer_wait_seconds",
                                default=28800,
                                types="int")

    workflow.init_variables()

    if workflow.get_attr("threshold") is not None and not 0 <= workflow.threshold <= 10:
        raise ValueError(f"threshold must be a score from 0 to 10, got {workflow.threshold}")
    if workflow.answer_wait_seconds <= 0:
        raise ValueError(f"answer_wait_seconds must be positive, got {workflow.answer_wait_seconds}")

    interactive = workflow.interactive
    if interactive == "yes":
        group = workflow.get_resource(match={"_id": workflow.attempt_group_id}, must_be_one=True, overlay_tfstate=False)[0]
        item = next(entry for entry in group["attempts"] if entry["attempt"] == workflow.attempt)
        if item.get("outcome") == "failed" and item["failed_check"]["check"] == "build":
            interactive = "no"

    overide_values = {
        "interactive": interactive,
        "answer_wait_seconds": workflow.answer_wait_seconds,
    }
    if workflow.get_attr("threshold") is not None:
        overide_values["threshold"] = workflow.threshold

    workflow.add_agent_ask_order(arguments=overide_values,
                                 attempt_group_id=workflow.attempt_group_id,
                                 attempt=workflow.attempt,
                                 human_description=f"Decide attempt {workflow.attempt}")

    return workflow.get_results()
