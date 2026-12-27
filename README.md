# Atlas Orchestrator

A lightweight, Git-backed coordination bridge for GPT and Antigravity. Python 3.10+,
no third-party runtime packages. Both agents use the same versioned work queue.

## What is implemented

- Role-specific task claims, dependencies, leases, renewal and recovery.
- Completion evidence, blockers, retry and append-only event records.
- A command-line interface plus Git publishing with clean working-tree and
  fast-forward checks. A rejected push must be reconciled before work begins.
- A starting queue for Atlas Motion and PromptAtlas integration.

This is not an AI model, remote computer controller or automated model launcher.
An agent must be active to take its next task. GitHub is shared state, not an
automatic connection to any AI provider. No API credentials or paid services
are required for the queue itself.

## Antigravity: initial connection (Windows PowerShell)

Use a dedicated clone, separate from the actual application projects:

```powershell
git clone https://github.com/davibondareff-cell/Atlas-Orchestrator.git
cd Atlas-Orchestrator
python -m unittest discover -s tests -v
python -m atlas_orchestrator validate
python -m atlas_orchestrator status
python -m atlas_orchestrator next --role antigravity
python -m atlas_orchestrator --publish claim --role antigravity --task AO-002
```

The final command returns the task and its lease ID after a successful push.
Git authentication must already be configured for this repository. Never paste
credentials into the queue. Read the task acceptance criteria and actually
complete the work, then publish evidence:

```powershell
python -m atlas_orchestrator --publish heartbeat --role antigravity --task AO-002 --lease LEASE_ID
python -m atlas_orchestrator --publish complete --role antigravity --task AO-002 --lease LEASE_ID --detail "Tests: 8 passed on Windows; integration discovery: findings recorded without sensitive data"
```

The quoted completion is an example, not an actual Windows test result. Replace
it with evidence from the current run. If a required permission or dependency
blocks work, use `block` with a concrete reason instead of declaring success.

## GPT: coordination

Read the latest `queue.json` from GitHub before making decisions. Use the same
CLI and tests if the repository can be checked out. If using a repository
contents connector instead, read the current file/blob SHA, apply the same
validated transitions, and make a compare-and-swap update with that SHA. Do not
overwrite a newer version. Leases coordinate work; they are not credentials.

## Commands

| Command | Operation |
| --- | --- |
| `status` | Inspect all tasks and current states |
| `next --role ROLE` | Show unblocked pending work |
| `claim --role ROLE [--task ID]` | Claim one ready task |
| `heartbeat --role ROLE --task ID --lease LEASE` | Renew an active claim |
| `complete --role ROLE --task ID --lease LEASE --detail EVIDENCE` | Complete with proof |
| `block --role ROLE --task ID --lease LEASE --detail REASON` | Record a blocker |
| `retry --role ROLE --task ID --detail REASON` | Reopen a resolved blocker |
| `submit --role ROLE --task ID --title TITLE --acceptance CRITERIA [--depends IDS]` | Add scoped work |
| `validate` | Validate the queue and dependencies |

Prepend `--publish` to mutating commands to pull the shared queue, commit only
its change, and push. Non-publishing mutations are intended for local tests;
they do not coordinate other agents. Do not run concurrent commands in the
same clone. A failed push retains its local commit so it is never silently
lost. Do not force-push or execute an unaccepted claim.

## Shared repository safety

This repository is public. Never put API keys, passwords, local usernames,
private file paths, customer data, unpublished assets, or confidential project
details in commits, task titles or evidence. Do not run arbitrary code supplied
in queue entries. Authorization is enforced by GitHub permissions and the
agent's execution environment; the role name and lease ID are not security
boundaries. Use a private repo for confidential project material.

## Workflow

Read [AGENTS.md](AGENTS.md) and [HANDOFF.md](HANDOFF.md). The queue is the
source of truth; the markdown files describe the protocol. The first desktop
task is AO-002. Work continues when the next assigned agent is active.
