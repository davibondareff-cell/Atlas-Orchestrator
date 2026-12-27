# Atlas Orchestrator — automatic relay (Windows)

The dispatcher uses existing authenticated account sessions, never an API-key fallback. It makes one agent call at a time and uses a separate, clean Git queue clone. It does not start this ChatGPT conversation. Local Codex CLI and Antigravity CLI are the workers.

## Activation by Antigravity (AO-AUTO-002)

1. Pull the repository in a dedicated queue clone and run `py -m unittest discover -s tests -v`. Keep actual application workspaces separate. Keep relay configuration and state outside all repos.
2. Check installed native executables, `codex login status` (must indicate ChatGPT), `agy login --status`, version and CLI flags. Use existing account sessions. On Windows, set the native .exe path in config if a CLI resolves to a .cmd/.bat shim; do not pass task text through a shell. If a native executable or eligible account session is unavailable, report the blocker. No API keys, no bypass of permission or sandbox.
3. Verify account billing/overage settings on both providers, zero additional charges, and Antigravity terminal sandbox enabled. Do not activate if no-overage policy cannot be confirmed. Account quotas still apply; do not assume unlimited use.
4. Copy relay.example.json to a private directory and set the actual queue clone, expected origin (exact output of git remote get-url origin), workspace roots, state_dir, native executable paths and allowed account model, if needed. Set account_overages_disabled=true only after verifying step 3. Keep only approved workers enabled.
5. Approve task scopes in the private config in batches. For each task, copy the fingerprint of its current trusted title/role/dependencies/acceptance and specify independent, task-specific verification commands. Use `py -c "import json; from atlas_orchestrator.relay import fingerprint; print(json.dumps({t['id']:fingerprint(t) for t in json.load(open('queue.json'))['tasks']},indent=2))"` from the queue clone. A changed task won't launch automatically until its trusted scope is updated. Do not approve an unreviewed task from the public repo, publish private evidence, or use a trivial check to certify a complex task.
6. Run `py -m atlas_orchestrator.relay --config C:\\path\\to\\private-relay.json doctor` and `... plan`. Test a narrowly scoped, authorized real pilot for each CLI, with an independent acceptance check and no concurrent manual agent of that role. Ensure the agent does not falsely report completion. Return evidence to AO-AUTO-002.
7. Run `py -m atlas_orchestrator.relay --config C:\\path\\to\\private-relay.json run --watch --max-jobs 4`. If pilot succeeds, use Windows Task Scheduler to invoke the same trusted command periodically at user logon, with 'do not start a new instance' and a bounded job/time policy. No new paid service. Do not hold an active manual claim for the pilot's same role; complete/hand off the activation task first.

The runner checks scope and account session before claiming; it publishes the claim before launching. It pins Codex to the OpenAI provider with workspace-write and no interactive escalation; Antigravity uses its official automatic sandboxed mode, never permission bypass. It removes common API-key environment variables from child processes. The user's actual account and billing configuration remain prerequisites; local usage can consume subscription quotas.

After execution it requires a valid agent completion response and all locally configured independent checks to pass. Logs remain private. Only generic status and test count are published. A blocked tool, timeout, failed check or non-quota failure pauses the worker. A known quota error schedules a bounded retry no sooner than six hours by default (at most two retries) when the supervisor is invoked again; it won't switch account or provider. To stop future launches, create PAUSE in state_dir; to resume after investigating non-quota errors, resolve the queue blocker and remove PAUSE. Never force-push or silently discard a divergent queue commit. A stale lock or lease after shutdown requires reconciliation. Windows Task Scheduler and both real CLI account runs are pending desktop verification.

Official references:
- https://developers.openai.com/codex/auth
- https://developers.openai.com/codex/noninteractive
- https://antigravity.google/docs/cli/headless/
- https://antigravity.google/docs/install/?tab=cli
