# Testing Astra

Run the offline suite from the repository root with `uv run python -m pytest -q`.
HTTP responses, user records and AI interpretations in these tests are synthetic.
Passing tests verify application behavior. They establish no security findings
about a running website.

| Test module | Coverage |
| --- | --- |
| `test_schemas.py` | Validation, nested serialization and independent defaults |
| `test_http_client.py` | Timeouts, connection errors, allowed origins and redirects |
| `test_rest_api.py` | Mock response parsing, deduplication and HTTP classification |
| `test_nodes.py` | Node updates, rejection and AI failure handling |
| `test_graph.py` | Execution order, conditional routing and finalization |
| `test_reporting.py` | Console and JSON completeness using a temporary directory |

The two tests marked `live` contact the local WordPress lab at
`http://localhost:8080`. Run them separately with
`uv run python -m pytest -m live -q` when the lab is running.
They check reachability and response format. An HTTP 200 alone does not establish
user disclosure.
