# GitHub PR Review Agent

FastAPI service that performs pull request code reviews using GitHub as the repository source and OpenRouter as the LLM provider.

## Project structure

```text
src/
  agent_reviewer_server.py
  code_review_config.py
skills/
  manjoya/
    SKILL.md
    references/backend-api.md
tests/
  test_agent_skill.py
Dockerfile
docker-compose.yml
requirements.txt
majoya_test.py
.env.example
```

## Environment configuration

Create `.env` from the example:

```bash
cp .env.example .env
```

Configure:

```env
GITHUB_TOKEN=github_pat_or_token
OPEN_ROUTER_API_KEY=your_openrouter_api_key
MODEL=openai/gpt-4o-mini
```

- `GITHUB_TOKEN`: classic or fine-grained token with read access to repository contents and pull requests.
- `OPEN_ROUTER_API_KEY`: OpenRouter API key.
- `MODEL`: OpenRouter model identifier, for example `openai/gpt-4o-mini`.

`.env` is ignored by Git. Do not commit tokens or API keys.

## Run locally

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn src.agent_reviewer_server:app --host 127.0.0.1 --port 8000 --reload
```

The service is available at `http://localhost:8000`.

Endpoints:

- `GET /health`: service health.
- `POST /review`: code review request.
- `GET /docs`: interactive Swagger documentation.
- `GET /redoc`: ReDoc documentation.
- `GET /openapi.json`: OpenAPI 3 specification.

## Build and run with Docker Compose

Compose reads `.env`, builds the image, publishes port `8000`, and enables a container health check:

```bash
docker compose up --build -d
```

View logs or stop the service:

```bash
docker compose logs -f pr-review-agent
docker compose down
```

## Build and run with Docker directly

```bash
docker build -t github-pr-review-agent .
docker run --name github-pr-review-agent --env-file .env -p 8000:8000 github-pr-review-agent
```

## Test the service

### Health check

With the local server or container running:

```bash
curl http://localhost:8000/health
```

The expected response is:

```json
{"status":"ok"}
```

### Python smoke check

Verify that the server module and FastAPI application can be imported:

```bash
.venv/bin/python -c "from src.agent_reviewer_server import app; print(app.title)"
```

### Code review request

Start the service and send a review request with the test script:

```bash
.venv/bin/python majoya_test.py jke94 weather-station 30
```

The script sends this JSON payload:

```json
{
  "owner": "jke94",
  "repo": "weather-station",
  "pr_number": 30
}
```

The service obtains the pull request base and head references from GitHub, runs the review through OpenRouter, and returns the Markdown report in `review`.

Example response:

```json
{
  "status": "ok",
  "pr": 30,
  "review": "# Code review report"
}
```

## manjoya Agent Skill

The repository includes an [Agent Skill](skills/manjoya/SKILL.md) named `manjoya` that lets compatible coding agents request a review through the existing FastAPI service. The backend remains responsible for reading the PR, running its existing review workflow, and producing the Markdown report; the skill only submits the request and presents the result.

### Install the skill

Copy the `skills/manjoya` directory from this repository into the desired agent skill directory. Use a project-level directory to share the skill with a repository, or the home-directory location for personal use:

| Agent | Project-level location | Personal location |
| --- | --- | --- |
| Claude Code | `.claude/skills/manjoya/` | `~/.claude/skills/manjoya/` |
| Codex | `.agents/skills/manjoya/` | `~/.agents/skills/manjoya/` |
| Cursor | `.cursor/skills/manjoya/` or `.agents/skills/manjoya/` | `~/.cursor/skills/manjoya/` or `~/.agents/skills/manjoya/` |

Copy the skill into the desired location. These commands are from the repository root on macOS/Linux:

```bash
mkdir -p ~/.claude/skills
cp -R skills/manjoya ~/.claude/skills/

mkdir -p ~/.agents/skills
cp -R skills/manjoya ~/.agents/skills/

mkdir -p ~/.cursor/skills
cp -R skills/manjoya ~/.cursor/skills/
```

The matching destinations above are Claude Code's personal path, the shared Codex/Cursor personal path, and Cursor's personal path. Project installs use the paths in the table. Official documentation describes Agent Skills support and these paths for [Claude Code](https://code.claude.com/docs/en/skills), [Codex](https://developers.openai.com/codex/skills/), and [Cursor](https://cursor.com/docs/agents-window/skills). Cursor's documentation URL currently redirects to its Agent Skills documentation under the Grok Build documentation site, which lists `.cursor/skills` and `.agents/skills`. These paths and file formats are documented, but this repository has not been run inside the three agent clients; actual discovery/invocation there is unverified. Installation is file-based and does not require a vendor-specific API. Reload or restart the agent if it does not discover the newly copied skill.

On Windows PowerShell, for example, install it for Codex with:

```powershell
New-Item -ItemType Directory -Force "$HOME\.agents\skills" | Out-Null
Copy-Item -Recurse skills\manjoya "$HOME\.agents\skills\"
```

For Claude Code or Cursor, substitute the desired personal destination from the table.

Invoke it using natural language, for example:

- Claude Code: `/manjoya Review PR #42 in owner/repository.`
- Codex: `$manjoya Review PR #42 in owner/repository.`
- Cursor: In Agent chat, type `/`, select `manjoya`, then ask: `Review PR #42 in owner/repository.`

The user must identify the repository and PR. The agent must also be able to reach the service from its execution environment; the skill defaults to `http://127.0.0.1:8000` and uses the optional client-side `MANJOYA_API_URL` setting when configured. For a remote/isolated agent, configure an API base URL reachable from that agent.

### Credentials and API interaction

Configure `GITHUB_TOKEN`, `OPEN_ROUTER_API_KEY`, and `MODEL` on the backend host as described above and in [.env.example](.env.example). The agent sends only `owner`, `repo`, and `pr_number` to `POST /review`; it does not need either API key. `MANJOYA_API_URL` configures the client endpoint and is not an API credential. Do not expose the current unauthenticated API publicly; use a trusted network or an independently configured access-control layer.

The skill checks and reports API failures rather than inventing a result. See [the skill's backend API reference](skills/manjoya/references/backend-api.md) for response and error details. It only retrieves a review report; it never posts comments or submits GitHub reviews.

### Skill and API tests

Run the offline contract tests from the repository root:

```bash
python -m unittest discover -s tests -v
```

These tests validate the skill metadata/instructions and exercise the FastAPI route with mocked GitHub and LLM calls. They do not contact GitHub/OpenRouter or modify a pull request.
