---
name: manjoya
description: Reviews a GitHub pull request with the existing manjoya AI review service. Use when asked to review a PR with manjoya, such as "Review PR #42 in owner/repository using manjoya."
---

# Review a GitHub pull request with manjoya

Use this skill only when the user requests a manjoya review. The manjoya FastAPI backend performs the review; do not duplicate its review logic or post anything to GitHub.

## Inputs

- A GitHub PR URL, or repository owner/name and a positive PR number.
- A reachable manjoya API. Use `MANJOYA_API_URL` as its base URL when set; otherwise use `http://127.0.0.1:8000`. The review endpoint is `/review`.

If the repository or PR number is ambiguous, ask the user to clarify it. For a PR URL, derive the owner, repository, and number from the URL and verify they are consistent.

## Procedure

1. Confirm that the owner, repository, and PR number are present and the number is a positive integer. Do not guess a repository from the current workspace.
2. Remove any trailing slash from the base URL, then send a JSON `POST` request to `<base-url>/review` with `{"owner":"...","repo":"...","pr_number":42}`. Use an available HTTP tool or a command-line HTTP client. Do not send GitHub or OpenRouter credentials in this request.
3. Require a successful HTTP response with `status: "ok"` and a non-empty `review` string. The backend fetches the PR, obtains its changes from GitHub, and runs its existing OpenRouter-backed review workflow.
4. Present the returned Markdown report, retaining all findings, severity labels, counts, risk score, and recommendation. You may introduce it with the repository and PR number, but do not silently rewrite or omit findings.

For endpoint details, authentication ownership, and known error behavior, read [backend-api.md](references/backend-api.md).

## Errors and safety

- If the service cannot be reached, check `GET <MANJOYA_API_URL>/health` once and report the service/network failure. Do not repeatedly retry a review POST; a timed-out request may already have incurred LLM cost.
- Report HTTP errors as failures, not as an empty or successful review. A 422 usually indicates an invalid request; this backend currently reports GitHub lookup, configuration, and LLM failures as HTTP 500. Relay a short, sanitized error and suggest checking the backend configuration/logs without revealing credentials.
- Never ask the user to paste tokens into chat, expose secrets, or include credentials in commands, output, or logs.
- The review request is read-only. Do not create GitHub comments, reviews, commits, or other changes.
