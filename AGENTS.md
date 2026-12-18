# Comptech Document Reader

The shared Bangla and English document reader serves digidoc and DataMesh.

- [Product scope](CLAUDE.md)
- [Integration contract](docs/integration.md)
- [Design study](docs/design.md)
- [First build plan](docs/plan-1.md)

## Working on one change

Start with the [handoff](docs/handoff.md), [roadmap](docs/roadmap.md)
and the relevant [decisions](docs/decisions.md). Check the branch,
recent commits and local edits. Use a dedicated feature branch.
For status or diagnosis requests, inspect existing results first.
Identify the failing stage and rank possible fixes by impact, effort
and risk before making changes. Keep investigation-only requests read-only.

State an observable outcome and a stopping rule. Use the
[acceptance cases](docs/acceptance.md) to write a failing behavior test
before a fix. Confirm why it fails, make the smallest change, then
rerun it and a counterexample. Check earlier supported behavior.

Use Sol at low effort for ordinary tasks. Reserve Astra for specific
design or diagnosis questions. Leave Persistent mode off by default.
Extend an existing [benchmark](bench/README.md) for repeated work. Save
private results and use compact summaries in later sessions. Run focused
tests first. Keep required integration, release and accessibility checks.

## Reviews

Use Codex models for planning, implementation and review. Codex starts an
independent review of each plan and finished step. Use one reviewer at
a time and reuse that reviewer to check the finished change. Ask for a
counterexample and any risk of silent loss or disclosure. Record the
revision, findings and test results. The owner does not need to start a
review session.

Commit verified milestones locally by named paths and give a rollback
step. Obtain explicit approval before pushing, publishing or deploying.
Report changes, checks, remaining risks and the next decision. Update
the handoff on a status change, the roadmap on a milestone change and
the decision log on a material choice.
