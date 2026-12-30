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

## Authentication and configuration

Every `POST /review` request must include:

```http
Authorization: Bearer <MANJOYA_API_TOKEN>
Content-Type: application/json
```

Missing or invalid credentials return HTTP 401. Configure `MANJOYA_API_TOKEN` on the backend and provide the same value through the skill's execution environment. Keep it in a local secret manager or protected environment configuration; never put it in chat, a request body, source control, or logs. `GET /health` remains unauthenticated and returns process availability only.

Configure provider secrets on the backend host, not in the skill or review request:

| Variable | Purpose |
| --- | --- |
| `GITHUB_TOKEN` | GitHub bearer token used by the service to read pull requests, comparisons, and repository file contents. Grant only the necessary read access. |
| `OPEN_ROUTER_API_KEY` | OpenRouter API key used by the service to call chat completions. |
| `MODEL` | OpenRouter model identifier sent by the service, for example `openai/gpt-4o-mini`. |

The repository's `.env.example` shows the names and example values. Keep real values in the backend's ignored `.env` or deployment secret store; never commit or forward them to the agent. `MANJOYA_API_URL` is an optional skill-client setting for the API base URL and is not a backend credential.

## Errors and side effects

- HTTP 401: API bearer token is missing or invalid.
- HTTP 404: GitHub repository or pull request was not found.
- HTTP 422: request data is invalid; validation details do not echo the submitted body.
- HTTP 502: a GitHub or OpenRouter request failed.
- HTTP 503: API authentication or backend provider configuration is missing.
- HTTP 500: an unexpected internal failure; responses do not include exception details.
- The route returns a report; it does not submit a GitHub review or comment.

Do not repeat a timed-out POST automatically: the backend may already have completed and billed the LLM request.
