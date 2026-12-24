# Astra

Astra checks whether an unauthenticated request to a **local WordPress lab**
returns public user records through `/wp-json/wp/v2/users`. It prints a Rich
terminal report and saves the same findings as JSON. Groq can add a summary,
potential impact, recommendations, and limitations.

**Before running with Groq**, use lab data you are authorized to share. Astra
sends the complete decoded response JSON to Groq during analysis, including
fields omitted from the user table. It also prints and saves that JSON locally.

## Quick start

Use Python 3.12 or newer and `uv`. Run these PowerShell commands from the
repository root. Docker Compose is only needed for the bundled lab.

```powershell
uv sync --locked
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d
```

1. Open [the local WordPress site](http://localhost:8080) and finish the
   installation if prompted. The Compose file starts WordPress and MySQL.
   It does not install [restrict-users.php](restrict-users.php) automatically.
2. Set `GROQ_API_KEY` in `.env` to enable AI analysis. Keep the key private.
   If the key is missing, a run that reaches analysis still saves the factual
   findings, records an analysis error, and exits with code 1.
3. Run the assessment and look for the JSON path printed at the end.

```powershell
uv run python -m src.main --target http://localhost:8080
```

Use `uv run astra` to use the configured target or `uv run astra --help` to
inspect the CLI. Stop the bundled lab with `docker compose down`. Its named
volumes retain WordPress and MySQL data.

## Configuration

[Pydantic Settings](src/config.py) reads environment variables and the
[example configuration](.env.example) once copied to `.env`. Environment
variables take precedence. The CLI loads settings by component so a missing
model credential does not prevent local collection or reporting.

| Setting | Default | Purpose |
| --- | --- | --- |
| `TARGET_URL` | `http://localhost:8080` | WordPress base URL and authorized origin |
| `ALLOWED_TARGETS` | `["localhost","127.0.0.1"]` | JSON array of permitted local hostnames |
| `REQUEST_TIMEOUT` | `10` | HTTP timeout in seconds |
| `GROQ_API_KEY` | Required for AI | Groq credential |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Model for structured analysis |
| `TEMPERATURE` | `0.0` | Low randomness for factual summaries |
| `LLM_TIMEOUT` | `30` | Model request timeout in seconds |
| `LLM_MAX_RETRIES` | `2` | Retry limit for model requests |
| `REPORT_DIRECTORY` | `reports` | Output directory, created when needed |
| `LOG_LEVEL` | `INFO` | Application logging threshold |

The CLI accepts a WordPress base URL. It appends the REST path itself.
`--target` must match the scheme, host, and port in `TARGET_URL`. For example,
switching from `localhost` to `127.0.0.1` requires updating `TARGET_URL` too.
The HTTP client checks redirects against the same origin. Adding a remote
hostname to the allowlist cannot enable external testing.

## Approach and interpretation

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

## Architecture and agent design

The LangGraph workflow uses fixed routes. The model interprets a snapshot of
the evidence and has no authority to choose targets or change the finding.

```mermaid
flowchart TD
    A[Validate target] --> B{Authorized?}
    B -->|No| F[Finalize report]
    B -->|Yes| C[Run REST API check]
    C --> D{Evidence available?}
    D -->|No| F
    D -->|Yes| E[Request structured AI analysis]
    E -->|Success or failure| F
    F --> G[Display and save report]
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

## Reading a report

Each file uses the execution timestamp and a unique suffix. In the saved JSON,
`enumeration_result` contains the tool's status, HTTP code, evidence, normalized
users, and decoded `response_json`. The flag `has_response_json` distinguishes
JSON `null` from a missing or invalid JSON body. `ai_analysis` is separate and
can be null. The top level includes the target, timestamps, duration, and errors.

Exit code **0** means the run finished without recorded errors. An exposed or
inconclusive result can still exit successfully. Inspect the finding directly
in automation. Code **1** indicates recorded errors or output failure. Code
**2** indicates invalid CLI arguments or configuration rejected at startup.

## Testing

```powershell
uv run python -m pytest -q
uv run ruff check src tests
```

The offline suite passed **96 tests** with two live tests deselected. It uses
pytest, RESPX, HTTPX mock transports, and mocked model responses. Coverage
includes schema validation, blocked redirects, timeouts, duplicate records,
embedded denials, routing, model failures, CLI behavior, and report round trips.
Tests also compare the decoded body across the prompt, terminal, and saved JSON.
Synthetic fixtures demonstrate application behavior and provide no evidence
about a deployed site.

With the local lab running, opt into the two reachability and response-format
checks with `uv run python -m pytest -m live -q`. These checks do not verify Groq.
See [the testing guide](tests/README.md) for the test modules.

## Limitations and trade-offs

- One unauthenticated request covers one endpoint and the returned page only.
  Astra does not paginate, verify account privileges, or assess other routes.
  Public author information alone does not establish account compromise.
- The report preserves decoded JSON values. Original whitespace, headers,
  and non-JSON body text are outside the report. Large responses can exceed
  the model's input limit or make terminal output lengthy.
- Structured output validates the shape of AI commentary. Review its claims
  against the evidence, especially when a response contains untrusted text.
- Reports may contain personal data. Restrict access to the output directory
  and review files before sharing them.
