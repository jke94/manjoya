---
name: manjoya
description: Reviews a GitHub pull request with the existing manjoya AI review service. Use when asked to review a PR with manjoya, such as "Review PR #42 in owner/repository using manjoya."
argument-hint: "[PR URL or owner/repository and PR number]"
---

# Review a GitHub pull request with manjoya

Use this skill only when the user requests a manjoya review. The manjoya FastAPI backend performs the review; do not duplicate its review logic or post anything to GitHub.

## Inputs

- A GitHub PR URL, or repository owner/name and a positive PR number.
- A reachable manjoya API. Read `MANJOYA_API_URL` and `MANJOYA_API_TOKEN` from the skill's execution environment. Use `http://127.0.0.1:8000` as the base URL only when `MANJOYA_API_URL` is unset. The review endpoint is `/review`.
- If `MANJOYA_API_TOKEN` is unset or empty, stop and report that the user must configure it in the agent's local execution environment. Never ask them to paste it into chat.

If the repository or PR number is ambiguous, ask the user to clarify it. For a PR URL, derive the owner, repository, and number from the URL and verify they are consistent.

## Procedure

1. Confirm that the owner, repository, and PR number are present and the number is a positive integer. Do not guess a repository from the current workspace.
2. Remove any trailing slash from the base URL, then send exactly one JSON `POST` request to `<base-url>/review` with `{"owner":"...","repo":"...","pr_number":42}` and the header `Authorization: Bearer <value of MANJOYA_API_TOKEN>`. Use an available HTTP tool or a command-line HTTP client without printing or logging the token. Never send GitHub or OpenRouter credentials.
3. Require a successful HTTP response with `status: "ok"` and a non-empty `review` string. The backend fetches the PR, obtains its changes from GitHub, and runs its existing OpenRouter-backed review workflow.
4. Present the complete returned Markdown report, preserving it verbatim, including all findings, severity labels, counts, risk score, recommendation, formatting, and any other report content.

For endpoint details, authentication ownership, and known error behavior, read [backend-api.md](references/backend-api.md).

## Errors and safety

- If the service cannot be reached, check `GET <base-url>/health` at most once and report the service/network failure.
- Report HTTP errors as failures, not as an empty or successful review: 401 means the API token is missing or invalid; 404 means the repository or PR was not found; 422 means request data is invalid; 502 means GitHub or OpenRouter failed; 503 means backend configuration is missing; 500 means an unexpected backend failure. Provide only the sanitized API detail and suggest checking local backend configuration/logs as appropriate.
- Never automatically retry a review POST, including after a timeout or 5xx response: the request may already have completed and incurred LLM cost. Retry only if the user explicitly asks.
- Never ask the user to paste tokens into chat, expose secrets, or include credentials in commands, output, or logs.
- The backend uses its own GitHub and OpenRouter credentials. The skill sends only the API bearer token and request data; it never sends GitHub or OpenRouter credentials.
- The review request is read-only. Never publish GitHub comments or reviews, create commits, or make other changes.
