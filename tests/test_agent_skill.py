import re
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.agent_reviewer_server import app


ROOT = Path(__file__).resolve().parents[1]
SKILL_PATH = ROOT / "skills" / "manjoya" / "SKILL.md"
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
        self.assertIn("POST", content)
        self.assertIn("/review", content)
        self.assertIn("positive integer", content)
        self.assertIn("non-empty", content)
        self.assertIn("GitHub", content)
        self.assertIn("OpenRouter", content)
        self.assertIn("Review PR #42", content)
        self.assertIn("using manjoya", content)

    def test_review_request_returns_backend_report(self) -> None:
        report = (
            "# Code review report\n\n"
            "### Executive Summary\n"
            "- Critical: 0, high: 0, medium: 1, low: 0\n"
            "- Integration risk score: 10\n"
            "- APPROVE WITH COMMENTS"
        )
        with (
            patch("src.agent_reviewer_server.GITHUB_TOKEN", "test-token"),
            patch("src.agent_reviewer_server.OPENROUTER_API_KEY", "test-key"),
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
                json={"owner": "octo", "repo": "project", "pr_number": 42},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "ok", "pr": 42, "review": report},
        )
        github_get.assert_called_once()
        review_branch.assert_called_once()

    def test_non_positive_pull_request_number_is_rejected(self) -> None:
        response = client.post(
            "/review",
            json={"owner": "octo", "repo": "project", "pr_number": 0},
        )

        self.assertEqual(response.status_code, 422)

    def test_missing_backend_credentials_are_reported(self) -> None:
        missing_settings = (
            ("GITHUB_TOKEN", None, "Missing GITHUB_TOKEN"),
            ("OPENROUTER_API_KEY", None, "Missing OPEN_ROUTER_API_KEY"),
            ("MODEL", None, "Missing MODEL"),
        )
        for setting, value, detail in missing_settings:
            with (
                self.subTest(setting=setting),
                patch("src.agent_reviewer_server.GITHUB_TOKEN", "test-token"),
                patch("src.agent_reviewer_server.OPENROUTER_API_KEY", "test-key"),
                patch("src.agent_reviewer_server.MODEL", "test-model"),
                patch(f"src.agent_reviewer_server.{setting}", value),
            ):
                response = client.post(
                    "/review",
                    json={"owner": "octo", "repo": "project", "pr_number": 42},
                )

            self.assertEqual(response.status_code, 500)
            self.assertEqual(response.json()["detail"], detail)

    def test_invalid_repository_lookup_is_reported_as_backend_failure(self) -> None:
        with (
            patch("src.agent_reviewer_server.GITHUB_TOKEN", "test-token"),
            patch("src.agent_reviewer_server.OPENROUTER_API_KEY", "test-key"),
            patch("src.agent_reviewer_server.MODEL", "test-model"),
            patch(
                "src.agent_reviewer_server.github_get",
                side_effect=ValueError("GitHub resource not found"),
            ),
        ):
            response = client.post(
                "/review",
                json={"owner": "missing", "repo": "project", "pr_number": 42},
            )

        self.assertEqual(response.status_code, 500)
        self.assertIn("GitHub resource not found", response.json()["detail"])

    def test_llm_failure_is_reported_not_returned_as_review(self) -> None:
        with (
            patch("src.agent_reviewer_server.GITHUB_TOKEN", "test-token"),
            patch("src.agent_reviewer_server.OPENROUTER_API_KEY", "test-key"),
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
                side_effect=RuntimeError("OpenRouter API unavailable"),
            ),
        ):
            response = client.post(
                "/review",
                json={"owner": "octo", "repo": "project", "pr_number": 42},
            )

        self.assertEqual(response.status_code, 500)
        self.assertIn("OpenRouter API unavailable", response.json()["detail"])
        self.assertNotIn("review", response.json())


if __name__ == "__main__":
    unittest.main()
