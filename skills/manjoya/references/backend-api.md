# manjoya backend API

The Agent Skill is a client of the existing FastAPI service. It does not contain or replace the GitHub retrieval, tool-calling loop, prompts, or OpenRouter integration.

## Request and response

`POST /review` accepts:

```json
{
  "owner": "owner",
  "repo": "repository",
  "pr_number": 42
}
```

On success it returns `status`, `pr`, and `review`; `review` is the backend-generated Markdown report. The report includes file-specific findings with impacts and severities, then an executive summary with severity counts, integration-risk score, and recommendation.

`GET /health` returns `{"status":"ok"}` when the API process is available. This is a process health check, not proof that GitHub or OpenRouter credentials work.

## Credentials and configuration

Configure secrets on the backend host, not in the skill or request:

| Variable | Purpose |
| --- | --- |
| `GITHUB_TOKEN` | GitHub bearer token used by the service to read pull requests, comparisons, and repository file contents. Grant only the necessary read access. |
| `OPEN_ROUTER_API_KEY` | OpenRouter API key used by the service to call chat completions. |
| `MODEL` | OpenRouter model identifier sent by the service, for example `openai/gpt-4o-mini`. |

The repository's `.env.example` shows the names and example values. Keep real values in the backend's ignored `.env` or deployment secret store; never commit or forward them to the agent. `MANJOYA_API_URL` is an optional skill-client setting for the API base URL and is not a backend credential.

The current `/review` route does not implement client authentication. Run it only on a trusted local/private network or behind an independently configured access-control layer; do not expose the unauthenticated endpoint publicly.

## Errors and side effects

- FastAPI request validation rejects a non-positive `pr_number` with HTTP 422.
- Missing `GITHUB_TOKEN`, `OPEN_ROUTER_API_KEY`, or `MODEL` yields HTTP 500 with the missing variable's name.
- GitHub and OpenRouter failures are returned by the current route as HTTP 500. GitHub 404 lookup errors are also wrapped as HTTP 500 rather than HTTP 404.
- The route returns a report; it does not submit a GitHub review or comment.

Do not repeat a timed-out POST automatically: the backend may already have completed and billed the LLM request.
