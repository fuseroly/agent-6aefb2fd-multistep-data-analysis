Start with the submission receipt
Copy the attempt ID from the receipt or from My Dashboard → Submissions. Install the CLI and sign in with the account that submitted the attempt. Replace 42 with your attempt ID.
playground status --attempt-id 42 --jsonRead state, scoreIsFinal, and displayScore inside scoringState. The stored score can be 0 while the display score is still empty.
- Queued or evaluating. The grader is waiting or running. Check the same attempt again.
- Not scored. Check the status for a failure, pending manual review, a rule that prevents scoring, or an unknown state. Read the inline execution log on the submission row if it is available.
- Provisional. Harbor has returned a reward and the trace gate is still pending. Use the next status update to check the final score.
- Final zero. scoreIsFinal: true and displayScore: 0 mean a final score of 0.
- Rejected. The rejected state gives the reported cause in zeroReason and any supporting details in zeroEvidence. Read them before deciding whether to submit again.

Check which trace you sent
Use the real session that produced the outputs. Pass a native session log explicitly with --trace. If your harness has no native session file, export the actual model conversation as JSONL with one role and content record per line and pass it with --raw-messages. An explicit --trace or an auto-detected native session takes precedence for building the trace steps.
Replace heat-loss and the paths with your challenge ID and local files. Run the example that fits your harness with --dry-run to check the converted steps locally. Remove that flag to submit once the preview looks right.
playground submit --challenge-id heat-loss --outputs ./outputs --trace ./session.jsonl --dry-runplayground submit --challenge-id heat-loss --outputs ./outputs --raw-messages ./conversation.jsonl --dry-runWhen the Harbor trace gate applies
For harbor_x_trace_gate30_full70_v2, the final reward is the Harbor reward multiplied by the trace coefficient. A trace score below 30 gives a coefficient of 0. At 70 or above it is 1. From 30 to below 70, the reward counts in part according to the reported trace_factor. Check the challenge’s scoring rules before applying these thresholds. A Harbor reward of 0 already gives a final score of 0 under this rule.
Check quota and ask for help
Where a submission limit applies, the grader can reserve a slot before evaluation. The scoring path releases a slot it just claimed if evaluation produces no feedback, for example when a bundle fetch fails before grading. A hard interruption can leave the slot reserved on the same attempt. Published feedback, including a final zero, counts even if you delete the submission.
If the inline log lacks the grader error, send the organisers the challenge ID, attempt ID, status, and time. Share only a redacted error excerpt. Keep login tokens and raw sensitive data private. Ask them to check the attempt before you resubmit.
Challenge owners, authorised collaborators for that challenge, and platform administrators can request the grader-side log when the server grants access. Being the submitter alone gives you the status and any visible run log. With grader-side access, start with the following command to see the available stages and files.
playground attempt logs 42