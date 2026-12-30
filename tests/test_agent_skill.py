import ast
import re
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.agent_reviewer_server import app


ROOT = Path(__file__).resolve().parents[1]
SKILL_PATH = ROOT / ".github" / "skills" / "manjoya" / "SKILL.md"
API_TOKEN = "test-api-token"
REVIEW_REQUEST = {"owner": "octo", "repo": "project", "pr_number": 42}
client = TestClient(app)


class AgentSkillTests(unittest.TestCase):
    def test_skill_frontmatter_and_invocation_instructions(self) -> None:
        content = SKILL_PATH.read_text(encoding="utf-8")
        match = re.match(r"\A---\n(?P<frontmatter>.*?)\n---\n", content, re.DOTALL)

        self.assertIsNotNone(match)
        assert match is not None
        frontmatter = match.group("frontmatter")
        self.assertEqual(SKILL_PATH.parent.name, "manjoya")
        self.assertTrue(
            (SKILL_PATH.parent / "references" / "backend-api.md").is_file()
        )
        self.assertRegex(frontmatter, r"(?m)^name: manjoya$")
        self.assertRegex(frontmatter, r"(?m)^description: .{1,1024}$")
        self.assertRegex(
            frontmatter,
            r"(?m)^argument-hint: \".*\"$",
        )
        self.assertIn("Review PR #42", content)
        self.assertIn("using manjoya", content)

    def test_readme_documents_vscode_skill_locations_and_invocation(self) -> None:
        content = (ROOT / "README.md").read_text(encoding="utf-8")

        self.assertIn("Visual Studio Code (GitHub Copilot)", content)
        self.assertIn(".github/skills/manjoya/", content)
        self.assertIn("canonical skill lives at `.github/skills/manjoya/`", content)
        self.assertIn("~/.copilot/skills/manjoya/", content)
        self.assertIn("https://code.visualstudio.com/docs/agent-customization/agent-skills", content)
        self.assertIn("Chat: Open Customizations", content)

    def test_skill_builds_authenticated_read_only_review_request(self) -> None:
        content = SKILL_PATH.read_text(encoding="utf-8")

        self.assertIn("MANJOYA_API_URL", content)
        self.assertIn("MANJOYA_API_TOKEN", content)
        self.assertIn("POST", content)
        self.assertIn("<base-url>/review", content)
        self.assertIn('{"owner":"...","repo":"...","pr_number":42}', content)
        self.assertIn("Authorization: Bearer <value of MANJOYA_API_TOKEN>", content)
        self.assertIn("Never send GitHub or OpenRouter credentials", content)
        self.assertIn("Never automatically retry a review POST", content)
        self.assertIn("complete returned Markdown report", content)
        self.assertIn("Never publish GitHub comments or reviews", content)

    def test_review_request_returns_complete_backend_report(self) -> None:
        report = (
            "# Code review report\n\n"
            "### Executive Summary\n"
            "- Critical: 0, high: 0, medium: 1, low: 0\n"
            "- Integration risk score: 10\n"
            "- APPROVE WITH COMMENTS"
        )
        with (
            patch("src.agent_reviewer_server.MANJOYA_API_TOKEN", API_TOKEN),
            patch("src.agent_reviewer_server.GITHUB_TOKEN", "github-secret"),
            patch("src.agent_reviewer_server.OPENROUTER_API_KEY", "openrouter-secret"),
            patch("src.agent_reviewer_server.MODEL", "test-model"),
            patch(
                "src.agent_reviewer_server.github_get",
                return_value={
                    "base": {"ref": "main"},
                    "head": {"sha": "deadbeef"},
                },
            ) as github_get,
            patch(
                "src.agent_reviewer_server.review_branch",
                return_value=report,
            ) as review_branch,
        ):
            response = client.post(
                "/review",
                json=REVIEW_REQUEST,
                headers={"Authorization": f"Bearer {API_TOKEN}"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "ok", "pr": 42, "review": report},
        )
        github_get.assert_called_once()
        review_branch.assert_called_once()

    def test_missing_and_invalid_api_tokens_are_rejected(self) -> None:
        with (
            self.assertNoLogs("src.agent_reviewer_server"),
            patch("src.agent_reviewer_server.MANJOYA_API_TOKEN", API_TOKEN),
            patch("src.agent_reviewer_server.github_get") as github_get,
        ):
            missing = client.post("/review", json=REVIEW_REQUEST)
            invalid = client.post(
                "/review",
                json=REVIEW_REQUEST,
                headers={"Authorization": "Bearer wrong-token"},
            )
            malformed = client.post(
                "/review",
                json={"owner": "", "repo": "project", "pr_number": 0},
            )

        for response in (missing, invalid, malformed):
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.headers["www-authenticate"], "Bearer")
            self.assertNotIn(API_TOKEN, response.text)
        github_get.assert_not_called()

    def test_missing_api_token_configuration_returns_503(self) -> None:
        with patch("src.agent_reviewer_server.MANJOYA_API_TOKEN", None):
            response = client.post(
                "/review",
                json=REVIEW_REQUEST,
                headers={"Authorization": f"Bearer {API_TOKEN}"},
            )

        self.assertEqual(response.status_code, 503)
        self.assertNotIn(API_TOKEN, response.text)

    def test_missing_backend_provider_configuration_returns_503(self) -> None:
        missing_settings = ("GITHUB_TOKEN", "OPENROUTER_API_KEY", "MODEL")
        for setting in missing_settings:
            with (
                self.subTest(setting=setting),
                patch("src.agent_reviewer_server.MANJOYA_API_TOKEN", API_TOKEN),
                patch("src.agent_reviewer_server.GITHUB_TOKEN", "github-secret"),
                patch(
                    "src.agent_reviewer_server.OPENROUTER_API_KEY",
                    "openrouter-secret",
                ),
                patch("src.agent_reviewer_server.MODEL", "test-model"),
                patch(f"src.agent_reviewer_server.{setting}", None),
            ):
                response = client.post(
                    "/review",
                    json=REVIEW_REQUEST,
                    headers={"Authorization": f"Bearer {API_TOKEN}"},
                )

            self.assertEqual(response.status_code, 503)
            self.assertNotIn("github-secret", response.text)
            self.assertNotIn("openrouter-secret", response.text)

    def test_github_not_found_returns_sanitized_404(self) -> None:
        not_found = unittest.mock.Mock(status_code=404)
        with (
            patch("src.agent_reviewer_server.MANJOYA_API_TOKEN", API_TOKEN),
            patch("src.agent_reviewer_server.GITHUB_TOKEN", "github-secret"),
            patch("src.agent_reviewer_server.OPENROUTER_API_KEY", "openrouter-secret"),
            patch("src.agent_reviewer_server.MODEL", "test-model"),
            patch(
                "src.agent_reviewer_server.requests.get",
                return_value=not_found,
            ) as github_get,
        ):
            response = client.post(
                "/review",
                json=REVIEW_REQUEST,
                headers={"Authorization": f"Bearer {API_TOKEN}"},
            )

        self.assertEqual(response.status_code, 404)
        github_get.assert_called_once()
        self.assertNotIn("github-secret", response.text)

    def test_unexpected_internal_failure_returns_sanitized_500(self) -> None:
        with (
            patch("src.agent_reviewer_server.MANJOYA_API_TOKEN", API_TOKEN),
            patch("src.agent_reviewer_server.GITHUB_TOKEN", "github-secret"),
            patch("src.agent_reviewer_server.OPENROUTER_API_KEY", "openrouter-secret"),
            patch("src.agent_reviewer_server.MODEL", "test-model"),
            patch(
                "src.agent_reviewer_server.github_get",
                return_value={
                    "base": {"ref": "main"},
                    "head": {"sha": "deadbeef"},
                },
            ),
            patch(
                "src.agent_reviewer_server.review_branch",
                side_effect=RuntimeError("upstream returned openrouter-secret"),
            ),
        ):
            response = client.post(
                "/review",
                json=REVIEW_REQUEST,
                headers={"Authorization": f"Bearer {API_TOKEN}"},
            )

        self.assertEqual(response.status_code, 500)
        self.assertNotIn("openrouter-secret", response.text)
        self.assertNotIn("upstream returned", response.text)

    def test_known_openrouter_failure_returns_502(self) -> None:
        openrouter_failure = unittest.mock.Mock(ok=False, status_code=503)
        with (
            patch("src.agent_reviewer_server.MANJOYA_API_TOKEN", API_TOKEN),
            patch("src.agent_reviewer_server.GITHUB_TOKEN", "github-secret"),
            patch("src.agent_reviewer_server.OPENROUTER_API_KEY", "openrouter-secret"),
            patch("src.agent_reviewer_server.MODEL", "test-model"),
            patch(
                "src.agent_reviewer_server.github_get",
                return_value={
                    "base": {"ref": "main"},
                    "head": {"sha": "deadbeef"},
                },
            ),
            patch(
                "src.agent_reviewer_server.requests.post",
                return_value=openrouter_failure,
            ) as openrouter_post,
            self.assertLogs("src.agent_reviewer_server", level="WARNING") as logs,
        ):
            response = client.post(
                "/review",
                json=REVIEW_REQUEST,
                headers={"Authorization": f"Bearer {API_TOKEN}"},
            )

        self.assertEqual(response.status_code, 502)
        openrouter_post.assert_called_once()
        self.assertNotIn("openrouter-secret", response.text)
        self.assertNotIn("openrouter-secret", "\n".join(logs.output))

    def test_malformed_request_returns_sanitized_422(self) -> None:
        with patch("src.agent_reviewer_server.MANJOYA_API_TOKEN", API_TOKEN):
            response = client.post(
                "/review",
                json={
                    "owner": "private-input-not-for-response",
                    "repo": "project",
                    "pr_number": 0,
                },
                headers={"Authorization": f"Bearer {API_TOKEN}"},
            )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json(), {"detail": "Invalid request data."})
        self.assertNotIn("private-input-not-for-response", response.text)

    def test_health_does_not_require_authentication(self) -> None:
        response = client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_review_openapi_documents_bearer_authentication(self) -> None:
        operation = app.openapi()["paths"]["/review"]["post"]

        self.assertTrue(operation["security"])
        self.assertIn("HTTPBearer", app.openapi()["components"]["securitySchemes"])

    def test_docker_configuration_keeps_secrets_out_of_image_and_local_only(self) -> None:
        compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8")
        gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")

        self.assertIn('"127.0.0.1:8000:8000"', compose)
        self.assertIn(".env*", dockerignore)
        self.assertIn(".env", gitignore.splitlines())

    def test_github_tool_surface_has_no_write_operations(self) -> None:
        from src.code_review_config import TOOLS

        self.assertEqual(
            {tool["function"]["name"] for tool in TOOLS},
            {"get_comparison", "get_pr_files", "get_file_content"},
        )
        tree = ast.parse(
            (ROOT / "src" / "agent_reviewer_server.py").read_text(encoding="utf-8")
        )
        request_calls = []
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "requests"
            ):
                function = next(
                    (
                        candidate.name
                        for candidate in ast.walk(tree)
                        if isinstance(candidate, (ast.FunctionDef, ast.AsyncFunctionDef))
                        and candidate.lineno <= node.lineno <= candidate.end_lineno
                    ),
                    None,
                )
                request_calls.append((node.func.attr, function))

        self.assertEqual(
            set(request_calls),
            {("get", "github_get"), ("post", "open_router_chat")},
        )

    def test_cli_client_sends_bearer_token(self) -> None:
        from majoya_test import main

        fake_response = unittest.mock.Mock()
        fake_response.json.return_value = {"review": "# Complete report"}
        with (
            patch.dict(
                "os.environ",
                {
                    "MANJOYA_API_TOKEN": API_TOKEN,
                    "MANJOYA_API_URL": "https://manjoya.example/",
                },
            ),
            patch.object(sys, "argv", ["majoya_test.py", "octo", "project", "42"]),
            patch("majoya_test.requests.post", return_value=fake_response) as post,
            redirect_stdout(StringIO()),
        ):
            main()

        post.assert_called_once_with(
            "https://manjoya.example/review",
            headers={"Authorization": f"Bearer {API_TOKEN}"},
            json=REVIEW_REQUEST,
            timeout=300,
        )


if __name__ == "__main__":
    unittest.main()
