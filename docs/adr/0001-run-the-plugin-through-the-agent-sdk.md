# 0001. Run the plugin through the Agent SDK

Date: 2026-12-30

## Status
Proposed

## Context
An app needs to run this team, hold risky requests for the PM and show progress. The choices are the Agent SDK with the plugin as it is, a rebuild of the team in code, or headless `claude -p`. See the [design note](../design/agent-sdk.md).

## Decision
We will run the plugin unchanged in role design through the Agent SDK. Approvals and gate checks will be made by the app's code, never by a model. The plugin will keep working without the app.

## Consequences
- One set of role instructions serves the CLI, the desktop app and the new app.
- The plugin gains a fixed role-report format that we must keep stable.
- We depend on SDK behaviour that changes, so the version is pinned and the checks are repeated before each upgrade.
- We give up the strict ordering that a coded workflow would guarantee.
