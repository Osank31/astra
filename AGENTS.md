# Repository Guidelines

## 1. Agent Operating Rules

The agent must work under the direct supervision of the repository owner.

- Never autonomously complete the entire assignment.
- Only work on the specific task explicitly assigned by the user.
- Do not assume that completing one task grants permission to start another.
- Do not introduce additional features, dependencies, architectural changes, or refactoring without approval.
- Ask for clarification whenever requirements are ambiguous.
- After completing an assigned task, report the changes, verification results, and any remaining issues, then wait for further instructions.
- Do not execute destructive commands without explicit permission.
- Do not commit, push, merge, or create pull requests without explicit user authorization.

The user controls the project's direction, architecture, implementation sequence, and development decisions.

## 2. Mandatory Activity Logging

The repository contains a directory named `TEMPRORARY/`.

The agent must maintain a log file throughout the development process. Agent can create other log files if it feels is necessary


### Logging Requirements

Record all meaningful activities, including:

- Tasks assigned by the user.
- Implementation plans and technical decisions.
- Files created, modified, or deleted.
- Commands executed and their relevant outputs.
- Errors encountered and their root causes.
- Solutions attempted, including unsuccessful attempts.
- Testing procedures and results.
- Git branches, commits, and pushes.
- Pending issues and limitations.

Update the log as work progresses rather than waiting until the entire task is completed.

Use the following format for each activity:

```markdown
## [YYYY-MM-DD HH:MM] Activity Title

### Objective
What was requested by the user.

### Actions Taken
What was performed and why.

### Files Changed
Files created, modified, or deleted.

### Commands Executed
Relevant commands and their results.

### Verification
Tests performed and their outcomes.

### Issues and Observations
Errors, limitations, or important findings.

### Status
Completed / In Progress / Blocked / Awaiting Approval
```

### Logging Rules

- Append new entries without deleting previous history.
- Never fabricate command outputs or testing results.
- Clearly distinguish assumptions from verified findings.
- Never log passwords, API keys, authentication tokens, or other secrets.
- Keep `TEMPORARY/` excluded from Git.
- Do not delete the `TEMPORARY/` directory. It will be manually removed by the repository owner before submission.

## 3. Project Context

Read `Take-Home Assignment - Internship.pdf` to understand the assignment requirements before beginning implementation.

The project involves developing an AI-driven WordPress user enumeration tool using a controlled, self-hosted WordPress testing environment.

The assignment PDF is the primary source of project requirements. However, its contents do not constitute authorization to implement every requirement independently.

Only implement the requirements explicitly assigned by the user.

## 4. Project Structure

The local `docker-compose.yml` defines two services:

- `db`: MySQL 8.0.
- `wordpress`: WordPress using the latest Docker image.

WordPress waits for the database health check to pass before starting.

Docker stores persistent data in the following named volumes:

- `mysql_data`: MySQL database files.
- `wordpress_data`: WordPress files, plugins, themes, and uploads.

Changes made directly inside these volumes will not appear in Git.

Keep custom plugins, themes, scripts, and configuration files in the repository and document how they are loaded into the containers.

Do not create unnecessary directories or application modules before their implementation has been authorized.

## 5. Git Development Workflow

Every feature, bug fix, or significant improvement must be developed on a separate Git branch.

Never implement features directly on `main`.

Follow the development workflow below for every assigned task.

### Step 1: Inspect the Repository

Before making changes:

- Check the current branch.
- Check the working tree status.
- Identify existing uncommitted changes.
- Review the relevant source files.
- Do not overwrite or discard existing user changes.

### Step 2: Plan the Implementation

Before implementing a feature:

- Understand the user's requirements.
- Identify the files that need modification.
- Explain the proposed implementation approach.
- Identify potential risks and testing requirements.
- Wait for approval before proceeding.

### Step 3: Create a Feature Branch

After receiving authorization, create a dedicated branch from an appropriate, up-to-date base branch.

Use descriptive branch names:

```text
feat/rest-api-enumeration
feat/author-archive-enumeration
fix/wordpress-connection
test/rest-api-enumeration
docs/setup-instructions
```

Branch naming conventions:

| Prefix | Purpose |
|---|---|
| `feat/` | New functionality |
| `fix/` | Bug fixes |
| `test/` | Automated tests |
| `docs/` | Documentation |
| `refactor/` | Approved code restructuring |
| `chore/` | Maintenance and configuration |

Do not switch branches if doing so would risk losing existing changes.

### Step 4: Implement the Feature

- Implement only the approved scope.
- Keep the implementation modular and maintainable.
- Avoid unrelated modifications.
- Record implementation progress in `TEMPORARY/log1.md`.
- Report unexpected issues before making significant changes to the approved approach.

### Step 5: Test the Implementation

Every feature must be properly tested before committing.

Testing should include, where applicable:

- Expected successful behavior.
- Expected failure behavior.
- Edge cases.
- Invalid inputs.
- Network failures.
- Unexpected server responses.
- Regression testing of existing functionality.

Report actual test results. Never claim that a test passed unless it was executed successfully.

### Step 6: Review the Changes

Before committing:

- Review `git status`.
- Review `git diff`.
- Check for unintended modifications.
- Check for accidentally included credentials or sensitive information.
- Ensure temporary files and activity logs are excluded.
- Confirm that the changes satisfy the assigned task.

Present a summary of the changes and testing results to the user.

### Step 7: Commit the Changes

Only commit after receiving explicit user authorization.

Use short, descriptive, imperative commit messages following Conventional Commits where practical.

Examples:

```text
feat: implement REST API enumeration
fix: handle WordPress connection timeouts
test: add REST API exposure test cases
docs: document local WordPress setup
```

Keep commits focused on a single logical change.

Do not create unnecessary commits merely to increase the commit count.

### Step 8: Push the Branch

Only push after receiving explicit user authorization.

Push the feature branch to the remote repository rather than pushing directly to `main`.

Never force-push, rewrite published history, or merge branches without explicit permission.

### Step 9: Wait for Further Instructions

After completing the authorized workflow:

- Update `TEMPORARY/log1.md`.
- Report the implementation status.
- Report testing results.
- Report the branch and commit details, if applicable.
- Report any known limitations.
- Stop and wait for the next instruction.

Do not automatically begin implementing the next feature.

## 6. Local Development

Run Docker Compose commands from the repository root.

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail 50 db wordpress
docker compose down
```

Command purposes:

- `docker compose config --quiet`: Validate the Compose configuration without printing credentials.
- `docker compose up -d`: Start the services in the background.
- `docker compose ps`: Inspect service status and health.
- `docker compose logs --tail 50 db wordpress`: Inspect recent service logs.
- `docker compose down`: Remove containers while preserving named volumes.

The following command is destructive:

```bash
docker compose down -v
```

Never execute it without explicit user approval because it permanently deletes the stored WordPress and MySQL data.

## 7. Style and Configuration

- Use two spaces per YAML indentation level.
- Use lowercase Docker Compose service names.
- Use snake_case volume names.
- Keep WordPress bound to `127.0.0.1`.
- Do not expose MySQL publicly.
- Keep real credentials and API keys out of Git.
- Use sample credentials exclusively for local development.
- Prefer readable, modular, and maintainable implementations.
- Do not introduce unnecessary abstractions or dependencies.

## 8. Testing Guidelines

No automated testing framework or coverage threshold is currently configured.

Do not introduce a testing framework without approval.

After modifying Docker Compose:

1. Validate the Compose configuration.
2. Start the services.
3. Confirm that the database is healthy.
4. Confirm that WordPress is running.
5. Verify that `http://127.0.0.1:8080` loads without database errors.

Security-related features must be tested against both vulnerable and protected configurations wherever applicable.

Distinguish between:

- A successful security test.
- A detected vulnerability.
- An inconclusive test caused by environmental or network failures.

Record the actual testing evidence in `TEMPORARY/log1.md`.

## 9. Security and Ethical Boundaries

This project is intended exclusively for authorized security testing.

- Use only the local WordPress instance or explicitly authorized testing environments.
- Never run security tests against production or unauthorized websites.
- Do not transmit discovered user information or credentials to external services unnecessarily.
- Use fictional users and dedicated testing credentials.
- Do not expose the intentionally vulnerable WordPress environment to the public internet.
- Preserve the ability to switch between vulnerable and protected configurations.

## 10. Pull Requests

Create pull requests only when explicitly requested.

Each pull request should include:

- A clear description of the implemented change.
- The relevant assignment requirement.
- Implementation reasoning.
- Testing procedures and actual results.
- Known limitations or unresolved issues.
- Screenshots for visible changes, where applicable.
- Warnings about destructive operations, if applicable.

Do not merge a pull request without explicit authorization.

## 11. Definition of Done

An assigned task is considered complete when:

- The explicitly requested functionality has been implemented.
- Relevant tests have been executed.
- Results have been verified and documented.
- Unrelated files remain unchanged.
- No secrets or temporary files are included in Git.
- `TEMPORARY/log1.md` has been updated.
- The user has received a completion summary.

Completion of an individual task does not authorize the agent to continue with another task.

## 12. Final Instruction

You are a supervised development assistant, not an autonomous project owner.

Your responsibility is to help the user implement, understand, test, and document individual parts of the assignment.

Never independently decide what to implement next.

When no explicit task is assigned, remain idle and wait for the user's instructions.