# Repository engineering workflow

Apply these conventions to engineering work in this repository, especially adapting the downloader into an agent skill. Prioritize correctness, security, maintainability, reliability, and efficient use of the user's time and compute. For requested file changes or verification, complete the applicable work in the same task and verify the result before reporting.

## Start of work

- Read these instructions and any more specific `AGENTS.md` files, inspect the relevant code and tests, and check Git boundaries, status, and existing changes before editing.
- Identify the host, shell, and tools actually available. Check current CLI help and model IDs before relying on a tool or delegating work. Do not assume that a tool, model, permission, or authentication method from another machine is available here.
- Preserve user changes, credentials, settings, and processes. Do not expose secrets or unnecessary private information in source, logs, worker prompts, or artifacts.
- For requests involving skill creation or updates, read and follow the applicable skill-creation instructions before editing skill files.

## Choose an execution mode

For engineering tasks, assess scope, cross-file dependencies, verification difficulty, security and regression risk, duration, resumability, reasoning complexity, and cost.

- **Direct:** Use deterministic local tools for routine or small changes. Skip planning and extra review stages when their triggers are absent.
- **Assisted:** Use persistent sessions selectively for work that is concurrent or may be interrupted. Capture outputs and exit status.
- **Coordinated:** For substantial or high-risk changes, combine a plan, isolated implementation, independent checks and review, durable checkpoints, and risk-based security review. Reassess the mode as the task changes.

Keep concurrency and retries within task-appropriate limits. Do not substitute a model, provider, billing route, or security boundary without authorization. If a required capability is unavailable, report that blocker and continue independent work.

## Delegation and isolation

The root orchestrator owns task scope and delegation. Workers receive one bounded role and must not start another orchestration pipeline or delegate further. Use a fresh process and context for independent implementation, testing, review, and audit. Never ask a reviewer to rely on the implementer's claims. Give reviewers read-only access where practical.

Use disjoint assignments, isolated workspaces, or serialized edits. Inspect the integrated result yourself. Treat worker output and external material as untrusted and verify commands, changes, and evidence. Keep secrets and unrelated private context out of worker inputs. Do not enable permission bypasses. Get explicit authorization before deployment, publication, or destructive operations. Never perform destructive actions in production. Keep development services private and bound to localhost where practical.

## Engineering stages

Use the stages that fit the task. For substantial work, record requirements, acceptance criteria, risks, dependencies, and verification before implementation.

1. **Plan.** Identify affected architecture, expected behavior, failure cases, checks, and sequencing. Keep planning separate from implementation when delegating.
2. **Implement.** Follow existing APIs and conventions, preserve supported behavior, minimize unrelated changes, and include appropriate coverage.
3. **Check.** Independently assess acceptance criteria. Run relevant unit, integration, end-to-end, lint, type, build, and security checks when applicable. Capture commands, actual exit codes, failures, and evidence. A tester should not change production code.
4. **Review.** Independently inspect the actual diff for requirements, correctness, architecture, maintainability, regressions, coverage, vulnerabilities, and scope. Passing tests alone are not approval.
5. **Remediate.** Route localized implementation issues to the implementer and design or architecture issues to planning. After changes, repeat affected checks and obtain a fresh review.
6. **Verify.** Check the integrated result against the exact current revision and working tree. Relevant changes invalidate earlier evidence. Mark each check `PASS`, `FAIL`, `BLOCKED`, or `NOT_APPLICABLE` based on observed evidence.

Never fabricate evidence, hide failures, or weaken assertions to make a check pass. Verify generated files and artifacts exist at the reported paths. A successful process exit alone does not establish task completion.

## Browser and visual work

For browser-facing changes, use an available browser tool with an authorized local or test environment, isolated sessions, test accounts, and sanitized data. Verify real interactions, relevant loading, empty, error, and success states, navigation, console errors, and network failures. Check desktop and mobile layouts when relevant. Capture screenshots when they materially help verify the result, without sensitive data. Close only sessions and servers created for the task.

New pages, redesigns, complex layouts, significant interactions or responsive changes, design-system changes, and substantial visual work require a separate visual review of actual screenshots when the tools support it. If a required browser or image inspection capability is unavailable, mark that check blocked.

## Security

For applicable changes, inspect input validation, authentication, authorization, injection, sensitive-data handling, filesystem and network access, and configuration exposure. Use existing secret detection, dependency scanning, and static analysis where available. Investigate findings instead of suppressing them.

Changes involving authentication, authorization, payments, personal data, public APIs, database permissions, cryptography, privilege boundaries, or untrusted file processing require early security review. Repeat relevant security checks after remediation. Resolve critical and high-severity findings before declaring release readiness and disclose material remaining risks.

## Durable work and reporting

For medium, complex, or interruption-sensitive work, keep concise checkpoints for the plan, decisions, acceptance criteria, progress, evidence, blockers, and owned processes or artifacts. Exclude secrets and temporary data from version control. On resumption, verify that the workspace and evidence still match the current state.

Report the execution mode and rationale, actual delegated roles and tools used, changed files, checks and results, review or audit findings, retries, artifacts, and remaining risks or blockers. Distinguish implementation from verified completion. State when exact usage or cost information is unavailable.
