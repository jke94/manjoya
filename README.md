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

Generate a unique, long API token locally (for example, with Python's `secrets` module) and set it as `MANJOYA_API_TOKEN`. Do not paste it into chat or commit it. Configure the backend:

```env
MANJOYA_API_TOKEN=your_generated_random_secret
GITHUB_TOKEN=github_pat_or_token
OPEN_ROUTER_API_KEY=your_openrouter_api_key
MODEL=openai/gpt-4o-mini
```

- `MANJOYA_API_TOKEN`: required bearer token for `POST /review`.
- `GITHUB_TOKEN`: classic or fine-grained token with read access to repository contents and pull requests.
- `OPEN_ROUTER_API_KEY`: OpenRouter API key.
- `MODEL`: OpenRouter model identifier, for example `openai/gpt-4o-mini`.

`.env` is ignored by Git and excluded from the Docker build context. The Compose `env_file` injects these values when the container starts; credentials are not copied into the image. Do not commit tokens or API keys. Configure the same `MANJOYA_API_TOKEN` in the Agent Skill's execution environment. `MANJOYA_API_URL` is a client-side setting, not a backend secret.

## Run locally

Install the dependencies:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

On Windows PowerShell, use `.venv\Scripts\python.exe` instead of `.venv/bin/python`. After setting backend variables in `.env`, start the service bound to loopback:

```bash
.venv/bin/python -m uvicorn src.agent_reviewer_server:app --host 127.0.0.1 --port 8000 --reload
```

PowerShell local startup:

```powershell
Copy-Item .env.example .env
# Set the backend values in .env using a local editor or secret manager.
.\.venv\Scripts\python.exe -m uvicorn src.agent_reviewer_server:app --host 127.0.0.1 --port 8000 --reload
```

The service is available at `http://127.0.0.1:8000`. `--reload` is for local development only.

Endpoints:

- `GET /health`: unauthenticated process health.
- `POST /review`: authenticated code review request; send `Authorization: Bearer <MANJOYA_API_TOKEN>`.
- `GET /docs`: interactive Swagger documentation.
- `GET /redoc`: ReDoc documentation.
- `GET /openapi.json`: OpenAPI 3 specification.

The review endpoint returns 401 for invalid API tokens, 404 for missing GitHub repositories/PRs, 422 for invalid request data, 502 for GitHub/OpenRouter failures, 503 for missing configuration, and 500 for unexpected failures. Error details are sanitized. See [the API reference](.github/skills/manjoya/references/backend-api.md).

## Build and run with Docker Compose

Compose reads `.env`, builds the image, binds port `8000` to localhost only, and enables a container health check:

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
docker run --name github-pr-review-agent --env-file .env -p 127.0.0.1:8000:8000 github-pr-review-agent
```

### Production deployment

Do not publish the API port directly to the public internet. Terminate HTTPS at a maintained reverse proxy or load balancer, forward traffic to the loopback-bound service over a private network, and configure the Agent Skill with the proxy's HTTPS URL. A host-based proxy can reach the Compose loopback port; for a containerized proxy, remove the host `ports` mapping and connect the API and proxy only through a private Docker network, publishing only the proxy. Keep `.env` readable only by the deployment operator; preferably inject secrets from the platform's secret manager at runtime. Do not bake secrets into image layers or pass them as Docker build arguments. Rotate the shared API token if it is exposed, and use a unique token per deployment. The bearer token is a shared secret, not per-user identity or authorization. Add upstream rate limiting, monitoring, and access controls at the proxy for internet-reachable deployments.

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

### Authenticated code review request

Set `MANJOYA_API_TOKEN` in the script's execution environment, then start the service and send a review request with the helper:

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

The helper reads `MANJOYA_API_URL` (default `http://127.0.0.1:8000`) and `MANJOYA_API_TOKEN` from its environment. The service obtains the pull request base and head references from GitHub, runs the review through OpenRouter, and returns the Markdown report in `review`.

Example response:

```json
{
  "status": "ok",
  "pr": 30,
  "review": "# Code review report"
}
```

## manjoya Agent Skill

The repository includes an [Agent Skill](.github/skills/manjoya/SKILL.md) named `manjoya` that lets compatible coding agents request a review through the existing FastAPI service. The backend remains responsible for reading the PR, running its existing review workflow, and producing the Markdown report; the skill only submits the request and presents the result.

### Install the skill

The canonical skill lives at `.github/skills/manjoya/`, VS Code's project skill directory. When this repository is open in VS Code, Copilot can discover it without any copying. To use it with another agent or install it personally, copy the entire skill directory to the desired location:

| Agent | Project-level location | Personal location |
| --- | --- | --- |
| Claude Code | `.claude/skills/manjoya/` | `~/.claude/skills/manjoya/` |
| Codex | `.agents/skills/manjoya/` | `~/.agents/skills/manjoya/` |
| Cursor | `.cursor/skills/manjoya/` or `.agents/skills/manjoya/` | `~/.cursor/skills/manjoya/` or `~/.agents/skills/manjoya/` |
| Visual Studio Code (GitHub Copilot) | `.github/skills/manjoya/` | `~/.copilot/skills/manjoya/` |

Copy the skill into the desired location. These commands are from the repository root on macOS/Linux:

```bash
mkdir -p ~/.claude/skills
cp -R .github/skills/manjoya ~/.claude/skills/

mkdir -p ~/.agents/skills
cp -R .github/skills/manjoya ~/.agents/skills/

mkdir -p ~/.cursor/skills
cp -R .github/skills/manjoya ~/.cursor/skills/

mkdir -p ~/.copilot/skills
cp -R .github/skills/manjoya ~/.copilot/skills/
```

The matching destinations above include the personal paths for Claude Code, Codex/Cursor, and VS Code's GitHub Copilot. Project installs use the paths in the table.

Official documentation describes Agent Skills support and these paths for [Claude Code](https://code.claude.com/docs/en/skills), [Codex](https://developers.openai.com/codex/skills/), [Cursor](https://cursor.com/docs/agents-window/skills), and [Visual Studio Code](https://code.visualstudio.com/docs/agent-customization/agent-skills). The VS Code Copilot harness uses `.github/skills/` for project skills and `~/.copilot/skills/` for personal skills. Cursor's documentation URL currently redirects to its Agent Skills documentation under the Grok Build documentation site, which lists `.cursor/skills` and `.agents/skills`.

These paths and file formats are documented, but actual discovery/invocation inside external agent clients is not verified by this repository. Installation is file-based and does not require a vendor-specific API. Reload or restart the agent, or reopen VS Code, if it does not discover the newly copied skill. In VS Code, use **Chat: Open Customizations** to verify that `manjoya` appears under **Skills**.

On Windows PowerShell, for example, install it for Codex with:

```powershell
New-Item -ItemType Directory -Force "$HOME\.agents\skills" | Out-Null
Copy-Item -Recurse .github\skills\manjoya "$HOME\.agents\skills\"
```

For Claude Code, Cursor, or VS Code's GitHub Copilot, substitute the desired personal destination from the table. VS Code needs no project-level install when this repository itself is open; to install personally, use:

```powershell
New-Item -ItemType Directory -Force "$HOME\.copilot\skills" | Out-Null
Copy-Item -Recurse ".github\skills\manjoya" "$HOME\.copilot\skills\"
```

Invoke it using natural language, for example:

- Claude Code: `/manjoya Review PR #42 in owner/repository.`
- Codex: `$manjoya Review PR #42 in owner/repository.`
- Cursor: In Agent chat, type `/`, select `manjoya`, then ask: `Review PR #42 in owner/repository.`
- Visual Studio Code: In Copilot Chat Agent mode, type `/`, select `manjoya`, then ask: `Review PR #42 in owner/repository.` Alternatively, ask Copilot to use `manjoya` naturally.

The user must identify the repository and PR. The agent must be able to reach the service from its execution environment. Set `MANJOYA_API_URL` to the API base URL (or use the local default `http://127.0.0.1:8000`) and set `MANJOYA_API_TOKEN` in the agent's local environment or secret manager. A remote/isolated agent needs an HTTPS URL reachable from that agent; localhost in the agent container may not refer to the backend host. Never send GitHub or OpenRouter credentials through the skill.

### Credentials and API interaction

Configure `GITHUB_TOKEN`, `OPEN_ROUTER_API_KEY`, and `MODEL` on the backend host as described above and in [.env.example](.env.example). The skill sends only `owner`, `repo`, `pr_number`, and the API bearer token to `POST /review`; it never receives GitHub or OpenRouter credentials. Keep the endpoint behind HTTPS and appropriate network controls. The skill treats API failures as errors, never retries review requests automatically, preserves the complete Markdown response, and never publishes GitHub comments or reviews.

The skill checks and reports API failures rather than inventing a result. See [the skill's backend API reference](.github/skills/manjoya/references/backend-api.md) for response and error details. It only retrieves a review report; it never posts comments or submits GitHub reviews.

### Skill and API tests

Run the offline backend and skill contract tests from the repository root (use the virtual environment interpreter on Windows):

```bash
python -m unittest discover -s tests -v
```

On Windows, run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.

These tests validate the skill metadata/instructions and exercise the FastAPI route with mocked GitHub and LLM calls. They do not contact GitHub/OpenRouter or modify a pull request. Run them before publishing or deploying an image.
