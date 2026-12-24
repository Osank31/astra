# Astra | WordPress user exposure assessment

Astra is a Python CLI built for the Astra Security SDE internship assignment.
It checks whether a self-hosted WordPress lab returns identifiable author
records to an unauthenticated visitor.
Astra records the HTTP evidence, extracts user IDs and slugs, and presents the
result in the terminal and a JSON file. Groq adds a structured interpretation
that reviewers can compare with the original response.

> [!WARNING]
> **The full CLI can attempt logins automatically.** The sample branch in
> [nodes.py](src/agent/nodes.py) uses a fixed destination of `http://localhost:8080`,
> even if the REST target changes. It uses returned slugs without verifying
> administrator roles. There is no CLI switch to disable this branch.
> Use only an isolated, authorized lab with synthetic accounts. The offline
> walkthrough below exercises reporting without contacting WordPress or Groq.

1. [Approach and rationale](#approach-and-rationale)
2. [Architecture overview](#architecture-overview)
3. [Setup and usage instructions](#setup-and-usage-instructions)
4. [How to test the tool](#how-to-test-the-tool)
5. [Known limitations and trade-offs](#known-limitations-and-trade-offs)

## Approach and rationale

Astra uses the WordPress REST API because its structured responses make it
possible to compare the public data with the site's intended privacy policy.
A reviewer can inspect the returned fields directly. A public author profile
may be intentional, and its slug alone does not establish the login name or role.

The assessment separates three questions.

| Question | How Astra answers it |
| --- | --- |
| What did WordPress return? | HTTPX captures the status and the application preserves the decoded JSON when available. |
| What does the evidence establish? | Python rules classify the response and normalize usable records. The same response produces the same classification. |
| What should a reviewer consider? | Groq summarizes the evidence, describes possible impact, and suggests actions. Pydantic validates the response structure. |

### How Astra classifies a response

The REST tool determines the finding before any model call. This keeps the
classification reproducible and lets the report preserve evidence when Groq
is unavailable. The tool checks both the HTTP status and the response body.

| Finding | What the tool observed |
| --- | --- |
| `exposed` | HTTP 200 with a list containing at least one usable user record. The parser requires a positive integer ID and nonblank slug and deduplicates IDs. |
| `not_exposed` | HTTP 401 or 403, an empty list on HTTP 200, or HTTP 200 with a WordPress `rest_forbidden` body carrying status 401 or 403. |
| `inconclusive` | An unexpected response, unusable records, or an ambiguous status such as 404 or 429. |
| `error` | A request failure, such as a timeout, or a server response with HTTP 5xx. |

For example, an HTTP 200 response can carry this denial.

```json
{"code":"rest_forbidden","message":"Authentication is required.","data":{"status":401}}
```

Astra preserves `status_code: 200`, records the embedded 401 in the evidence,
and reports `not_exposed` for this request. An empty list also means no users
were observed, but only the explicit denial provides evidence of access control.


## Architecture overview

Astra uses LangGraph to coordinate a fixed workflow. Python code makes the
classification before the model sees the response. This lets a reviewer trace
each finding to a status code and body, even when the model fails.

```mermaid
flowchart TD
    A[Load settings and validate target] -->|Rejected| F[Finalize report]
    A -->|Accepted| B[Collect and classify REST response]
    B --> C{Evidence available?}
    C -->|No| F
    C -->|Yes| D[Groq analysis]
    C -->|Yes| E[Sample branch]
    D --> J[Collect both results and errors]
    E --> J
    J --> F
    F --> G[Render terminal report and save JSON]
```

| Module | Responsibility |
| --- | --- |
| [CLI](src/main.py) | Parse arguments, load configuration, run the agent, and deliver both reports. |
| [Graph](src/agent/graph.py), [state](src/agent/state.py), [nodes](src/agent/nodes.py) | Compile the workflow, initialize fresh state, accumulate errors, route between steps, and measure elapsed time. |
| [HTTP client](src/services/http_client.py), [REST tool](src/tools/rest_api.py) | Enforce the lab boundary, fetch the response, classify it, and extract user records. |
| [Prompts](src/agent/prompts.py), [Groq service](src/services/llm.py) | Separate trusted instructions from untrusted JSON and request structured `AIAnalysis`. |
| [Schemas](src/schemas/result.py), [console](src/reporting/console.py), [JSON writer](src/reporting/json_report.py) | Define, render, and serialize the final report without making network requests. |

Any valid JSON body can reach analysis, including a JSON server error. Without
JSON, the graph can still analyze a non-error result with an HTTP status or
other evidence. A rejected target or a connection failure skips analysis.


The analysis and sample branches run in parallel. A missing Groq key does
**not** disable the sample branch. The model receives the REST findings,
so its summary does not cover the sample branch's result.

## Setup and usage instructions

### 1. Install the project

Install Python 3.12 or newer and uv. From the repository root, install the
locked dependencies and inspect the command interface.

```powershell
uv sync --locked
uv run astra --help
```

### 2. Configure the environment

From the repository root, create a local configuration file if one does
not already exist. The offline report example works without this step.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

For live AI analysis, replace the placeholder in `.env` with a private
**Groq API key**. Astra uses the Groq client even when the model name starts
with `openai/`. An OpenAI API key is not required. Keep the real key out of
commits, screenshots, and reports.

```dotenv
GROQ_API_KEY=replace_with_your_groq_key
GROQ_MODEL=openai/gpt-oss-20b
TEMPERATURE=0.0
```

[Pydantic Settings](src/config.py) reads environment variables and the
[example configuration](.env.example) once copied to `.env`. Environment
variables take precedence. The CLI loads settings by component so a missing
model credential does not prevent local collection or reporting.

| Setting | Default | Purpose |
| --- | --- | --- |
| `TARGET_URL` | `http://localhost:8080` | WordPress base URL and REST client origin |
| `ALLOWED_TARGETS` | `["localhost","127.0.0.1"]` | JSON array of permitted local hostnames |
| `REQUEST_TIMEOUT` | `10` | HTTP timeout in seconds |
| `GROQ_API_KEY` | Required for AI | Groq credential |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Model for structured analysis |
| `TEMPERATURE` | `0.0` | Low randomness for factual summaries |
| `LLM_TIMEOUT` | `30` | Model request timeout in seconds |
| `LLM_MAX_RETRIES` | `2` | Retry limit for model requests |
| `REPORT_DIRECTORY` | `reports` | Output directory, created when needed |
| `LOG_LEVEL` | `INFO` | Application logging threshold |

For REST collection, the CLI accepts a WordPress base URL. It appends the REST path itself.
`--target` must match the scheme, host, and port in `TARGET_URL`. For example,
switching from `localhost` to `127.0.0.1` requires updating `TARGET_URL` too.
The HTTP client checks redirects against the same origin. Adding a remote
hostname to the allowlist cannot enable external testing.


### 3. Start the local WordPress lab

With Docker running, start both services from the repository root and check
their status.

```powershell
docker compose up -d
docker compose ps
```

Open [WordPress](http://localhost:8080) once MySQL is healthy. On first
launch, complete the installer with a synthetic administrator account.
In the dashboard, go to **Users → Add New User** to create additional
test accounts. Use fictional details and unique passwords for each account.

> [!WARNING]
> The full CLI can automatically attempt logins against this lab. It has
> no read-only mode. The report walkthrough below runs offline.

When finished, run `docker compose down` from the repository root.

The [Compose file](docker-compose.yml) defines WordPress on loopback port
8080 and MySQL 8.0. Named volumes retain both services' data across restarts.
The repository's [restriction plugin](restrict-users.php) is not mounted by
Compose. Its presence in the repository says nothing about the lab's policy.

**Data handling.** The analysis prompt includes the complete decoded JSON,
including fields omitted from the user table. Only use data approved for
sharing with Groq. The terminal and saved file also contain the decoded body.
Keep credentials out of version control and review reports before sharing.

### 4. Generate a local report

To see how Astra presents a finding, run this PowerShell example. It creates a
synthetic report in memory and passes it to the same renderer and JSON writer
used by the CLI. No API key, Docker containers, or network requests are needed
after installation.

```powershell
@'
from datetime import UTC, datetime
from pathlib import Path
from src.reporting.console import display_report
from src.reporting.json_report import save_report
from src.schemas.result import EnumerationResult, FinalReport

now = datetime.now(UTC)
url = "http://localhost:8080"
result = EnumerationResult(
    target_url=url, status="not_exposed", status_code=200,
    has_response_json=True, response_json=[], evidence=["Empty list."],
)
report = FinalReport(
    target_url=url, enumeration_result=result,
    started_at=now, completed_at=now, duration_seconds=0,
)
display_report(report)
print(save_report(report, Path("reports/demo")))
'@ | uv run python -
```

Look for **NOT EXPOSED**, **HTTP 200**, and **No user records returned**.
The final line gives the file path. The AI section is unavailable because the
example supplies no model response. An empty list tells us what was returned
on this request. It leaves the site's access policy unknown.

### 5. Interpret the output

A second synthetic example illustrates the difference between the HTTP status
and the status inside a WordPress error object. Timestamps and some fields
are omitted for readability.

```json
{
  "enumeration_result": {
    "technique": "rest_api",
    "status": "not_exposed",
    "status_code": 200,
    "has_response_json": true,
    "response_json": {
      "code": "rest_forbidden",
      "data": { "status": 401 }
    },
    "users": [],
    "evidence": ["The response body reports an authentication requirement."]
  },
  "ai_analysis": null,
  "simple_passwords": null
}
```

Each file uses the execution timestamp and a unique suffix. In the saved JSON,
`enumeration_result` contains the tool's status, HTTP code, evidence, normalized
users, and decoded `response_json`. The flag `has_response_json` distinguishes
JSON `null` from a missing or invalid JSON body. `ai_analysis` is separate and
can be null. The top level includes the target, timestamps, duration, and errors.

Exit code **0** means the run finished without recorded errors. An exposed or
inconclusive result can still exit successfully. Inspect the finding directly
in automation. Code **1** indicates recorded errors or output failure. Code
**2** indicates invalid CLI arguments or configuration rejected at startup.


### Troubleshooting

| Symptom | What to check |
| --- | --- |
| No enumeration result | Review target validation errors and compare the configured origin with the supplied URL. |
| HTTP 200 with an inconclusive finding | Check whether the body was JSON and whether records had valid IDs and slugs. |
| AI analysis unavailable | Check whether the graph had evidence, then inspect `errors` for configuration, provider, or validation failures. The placeholder key in `.env.example` is not a credential. |
| Terminal report appears but no file is saved | Check the configured output path and directory permissions. Rendering happens before the write. |

## How to test the tool

### Run the focused offline suite

These tests need neither a running WordPress site nor a real Groq key.
Run them from the project root after installing dependencies.

```powershell
uv run python -m pytest -q tests/test_config.py tests/test_llm.py tests/test_console.py tests/test_schemas.py tests/test_prompts.py tests/test_json_report.py
```

**Verified result** — 25 tests passed across these six modules.

| Tests | What they check |
| --- | --- |
| [Configuration](tests/test_config.py) | Settings defaults, environment overrides, and invalid values |
| [Groq client](tests/test_llm.py) | Client settings and structured analysis using a simulated model response |
| [Prompts](tests/test_prompts.py) | How evidence is passed to the model |
| [Schemas](tests/test_schemas.py) | Validation of the data used in reports |
| [Console](tests/test_console.py) | Complete results, rejected targets, and tool failures |
| [JSON writer](tests/test_json_report.py) | Saving complete and partial reports to temporary files |

### Check the AI configuration locally

After editing `.env`, run this check from the repository root. It loads the
settings and prints only the model name. It does not send a request or verify
that Groq will accept the key. A nonempty placeholder can pass this check.

```powershell
uv run python -c "from src.config import GroqSettings; print(GroqSettings().groq_model)"
```

The default model is `openai/gpt-oss-20b`. If validation fails, check for
an empty key, a temperature outside 0–2, or a nonpositive timeout.

### Scope of verification

The [test guide](tests/README.md) lists the broader suite. The default pytest
configuration excludes tests marked `live`. The two live checks in
[test_rest_api_integration.py](tests/test_rest_api_integration.py) cover lab
reachability and the response format. Neither verifies model output or
administrator identity.

## Known limitations and trade-offs

- **Fixed workflow.** The graph is easy to trace, but it cannot choose a
  fallback technique when the REST response is inconclusive.
- **Target consistency.** The sample branch has its own fixed destination.
  Its results cannot reliably be attributed to a different configured site.
- The REST check covers one page of one endpoint. It cannot establish how
  many accounts exist, whether a slug is a login name, or who has administrator
  privileges. The assignment's administrator identification requirement remains
  unverified.
- The report preserves decoded JSON values. Original whitespace, headers,
  and non-JSON body text are outside the report. Large responses can exceed
  the model's input limit or make terminal output lengthy.
- Structured output validates the shape of AI commentary. Review its claims
  against the evidence, especially when a response contains untrusted text.
- Reports may contain personal data. Restrict access to the output directory
  and review files before sharing them.
