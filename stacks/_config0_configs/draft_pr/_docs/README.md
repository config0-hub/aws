# Open a draft pull request for the accepted attempt

The draft changes adding `review_checklist` and `title` are pending live validation.

Use `draft_pr` after the publisher accepts a change. Supply `task_name`,
`repository_url`, `branch` and `repository_credential_set_name`. The
optional `title` is the pull request title. Without it the title is the
task name. The body names the Config0 run.

Set the optional `answer_wait_seconds` to ask a person before the draft
opens. It is how long the run waits for the answer. The question names the
commit and shows the result of each check. Without it nobody is asked.

The optional `review_checklist` appears in the pull request body. Include
only instructions safe to share with repository readers. Verify the
head matches the accepted change and review the plan before approval.
