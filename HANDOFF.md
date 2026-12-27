# First handoff: Antigravity

Open the Atlas-Orchestrator repository in a dedicated desktop workspace.
Read AGENTS.md, README.md and queue.json. Use the Python CLI to verify the
implementation, claim AO-002 and complete it with actual evidence.

Once AO-002 is accepted, GPT can claim AM-001 using the desktop findings.
Antigravity and GPT then continue through the dependency graph. When a role
has no ready task, it should report that status rather than take ownership
of another role's work.

## Evidence format
- Task ID and assigned role
- Changes made and commit link, if applicable
- Commands/tests actually executed and their results
- Remaining limitations or blockers
- Next ready task (if any)

Use the official tools already available in each environment. No paid
service or credential is required for the first queue smoke test. GitHub
authentication on the desktop remains a prerequisite for publishing.
