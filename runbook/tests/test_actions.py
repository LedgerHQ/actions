"""Local regression checks for composite metadata and safety-critical shell steps."""

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ACTIONS = {path.parent.name: yaml.safe_load(path.read_text()) for path in ROOT.glob("*/action.yml")}


def step(action, name):
    return next(item for item in ACTIONS[action]["runs"]["steps"] if item["name"] == name)


class ActionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.checkout = self.directory / "checkout"
        self.checkout.mkdir()
        self.output = self.directory / "output"
        self.summary = self.directory / "summary"

    def run_step(self, action, name, **environment):
        self.output.write_text("")
        return subprocess.run(
            ["bash", "--noprofile", "--norc", "-euo", "pipefail", "-c", step(action, name)["run"]],
            cwd=self.checkout,
            env={
                **os.environ,
                "GITHUB_OUTPUT": str(self.output),
                "GITHUB_STEP_SUMMARY": str(self.summary),
                **environment,
            },
            text=True,
            capture_output=True,
        )

    def git(self, *arguments, cwd=None):
        return subprocess.run(
            ["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *arguments],
            cwd=cwd or self.checkout,
            check=True,
            text=True,
            capture_output=True,
            env={
                **os.environ,
                "GIT_AUTHOR_NAME": "Runbook tests",
                "GIT_AUTHOR_EMAIL": "runbook-tests@example.invalid",
                "GIT_COMMITTER_NAME": "Runbook tests",
                "GIT_COMMITTER_EMAIL": "runbook-tests@example.invalid",
            },
        ).stdout.strip()

    def repository(self):
        upstream = self.directory / "upstream.git"
        self.git("init", "--bare", "--initial-branch=main", str(upstream))
        self.git("init", "--initial-branch=main")
        self.git("remote", "add", "origin", str(upstream))
        (self.checkout / ".runbook.yaml").write_text("configuration\n")
        (self.checkout / "runbook.yaml").write_text("canonical\n")
        self.git("add", ".")
        self.git("commit", "-m", "Initial accepted runbook")
        self.git("push", "origin", "main")
        source = self.git("rev-parse", "HEAD")
        self.writer = self.directory / "writer"
        self.git("clone", str(upstream), str(self.writer))
        return source

    def advance_main(self, path):
        (self.writer / path).write_text("new accepted content\n")
        self.git("add", path, cwd=self.writer)
        self.git("commit", "-m", "Advance accepted main", cwd=self.writer)
        self.git("push", "origin", "main", cwd=self.writer)

    def test_composite_metadata(self):
        self.assertEqual(
            set(ACTIONS), {"setup", "check", "maintain", "publish-confluence", "build-pages"}
        )
        for action in ACTIONS.values():
            self.assertEqual(action["runs"]["using"], "composite")
            self.assertNotIn("jobs", action)
            self.assertNotIn("permissions", action)
            self.assertNotIn("concurrency", action)
            serialized = json.dumps(action)
            self.assertNotIn("secrets.", serialized)
            self.assertNotIn("LedgerHQ/actions/.github/workflows/runbook-", serialized)
            referenced = set(re.findall(r"inputs\.([\w-]+)", serialized))
            self.assertLessEqual(referenced, set(action["inputs"]))
            for item in action["runs"]["steps"]:
                if "run" in item:
                    self.assertEqual(item["shell"], "bash")

    def test_only_api_write_step_receives_confluence_token(self):
        publisher = ACTIONS["publish-confluence"]
        consumers = [
            item["name"]
            for item in publisher["runs"]["steps"]
            if "inputs.confluence-api-token" in json.dumps(item)
        ]
        self.assertEqual(consumers, ["Publish and verify the Confluence page"])
        self.assertNotIn("confluence-api-token", json.dumps(ACTIONS["maintain"]))
        write = step("publish-confluence", consumers[0])
        self.assertIn('--source-commit "${SOURCE_COMMIT}"', write["run"])
        self.assertIn('--default-branch "${DEFAULT_BRANCH}"', write["run"])

    def test_check_passes_base_commit_and_bootstrap_flags(self):
        source = self.repository()
        result = self.run_step(
            "check",
            "Validate deterministic runbook artifacts",
            CONFIG_PATH=".runbook.yaml",
            RUNBOOK_COMMAND="/bin/echo",
            RUNBOOK_ID="service",
            ALLOW_MISSING="true",
            HISTORY_BASE_REF=source,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.strip().split(),
            [
                "check",
                "--config",
                ".runbook.yaml",
                "--runbook-id",
                "service",
                "--allow-missing",
                "--history-base-ref",
                source,
            ],
        )

    def test_check_rejects_bad_base_or_bootstrap_option(self):
        for base, allow_missing in [("main", "false"), ("0" * 40, "false"), ("", "yes")]:
            with self.subTest(base=base, allow_missing=allow_missing):
                result = self.run_step(
                    "check",
                    "Validate deterministic runbook artifacts",
                    CONFIG_PATH=".runbook.yaml",
                    RUNBOOK_COMMAND="/bin/echo",
                    RUNBOOK_ID="",
                    ALLOW_MISSING=allow_missing,
                    HISTORY_BASE_REF=base,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")

    def test_publication_requires_default_branch_workflow(self):
        for ref, expected in [
            ("refs/heads/main", 0),
            ("refs/heads/feature", 1),
            ("refs/tags/v1", 1),
        ]:
            result = self.run_step(
                "publish-confluence",
                "Require publication from the default branch",
                GITHUB_REF=ref,
                DEFAULT_BRANCH="main",
            )
            self.assertEqual(result.returncode, expected, result.stderr)

    def test_publication_resolves_accepted_source(self):
        source = self.repository()
        result = self.run_step(
            "publish-confluence", "Resolve accepted source commit", DEFAULT_BRANCH="main"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.output.read_text().strip(), "commit=" + source)

    def test_publication_rejects_unaccepted_commit(self):
        self.repository()
        self.git("commit", "--allow-empty", "-m", "Not accepted on main")
        result = self.run_step(
            "publish-confluence", "Resolve accepted source commit", DEFAULT_BRANCH="main"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not accepted", result.stderr)

    def test_publication_rejects_older_canonical_or_configuration(self):
        source = self.repository()
        for path in ["runbook.yaml", ".runbook.yaml"]:
            self.advance_main(path)
            result = self.run_step(
                "publish-confluence",
                "Require latest accepted runbook",
                DEFAULT_BRANCH="main",
                SOURCE_COMMIT=source,
                CONFIG_PATH=".runbook.yaml",
                CANONICAL_PATH="runbook.yaml",
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("refusing obsolete publication", result.stderr)

    def test_publication_allows_older_commit_with_identical_runbook(self):
        source = self.repository()
        self.advance_main("README.md")
        result = self.run_step(
            "publish-confluence",
            "Require latest accepted runbook",
            DEFAULT_BRANCH="main",
            SOURCE_COMMIT=source,
            CONFIG_PATH=".runbook.yaml",
            CANONICAL_PATH="runbook.yaml",
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_pages_rejects_obsolete_checkout(self):
        self.repository()
        name = "Require latest accepted source for publication"
        result = self.run_step("build-pages", name, DEFAULT_BRANCH="main")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.advance_main("README.md")
        result = self.run_step("build-pages", name, DEFAULT_BRANCH="main")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("only the current main commit", result.stderr)

    def test_new_draft_pr_detection(self):
        fake_gh = self.directory / "gh"
        fake_gh.write_text('#!/usr/bin/env bash\nprintf "%s\\n" "${FAKE_OPEN_PRS}"\n')
        fake_gh.chmod(0o755)
        draft = {
            "number": 42,
            "url": "https://github.com/example/service/pull/42",
            "isDraft": True,
            "title": "docs: maintain service runbook for v1",
            "headRefName": "koda/runbook-v1",
        }
        cases = [
            ([], [], 0, False),
            ([draft], [42], 0, False),
            ([{**draft, "title": "Other PR"}], [], 0, False),
            ([draft], [], 0, True),
            ([{**draft, "isDraft": False}], [], 1, None),
            ([draft, {**draft, "number": 43}], [], 1, None),
        ]
        for prs, existing, code, created in cases:
            with self.subTest(prs=prs, existing=existing):
                result = self.run_step(
                    "maintain",
                    "Find a newly created runbook pull request",
                    PATH=str(self.directory) + os.pathsep + os.environ["PATH"],
                    FAKE_OPEN_PRS=json.dumps(prs),
                    EXISTING_PR_NUMBERS=json.dumps(existing),
                    GH_TOKEN="unused",
                    TARGET_REF="v1",
                )
                self.assertEqual(result.returncode, code, result.stderr)
                if created is not None:
                    self.assertIn("created=" + str(created).lower(), self.output.read_text())
                if created:
                    self.assertIn("url=" + draft["url"], self.output.read_text())

    def test_label_and_slack_only_follow_new_pr(self):
        names = [
            "Label the new runbook pull request",
            "Validate Slack notification destination",
            "Ask Cairn to notify the owning team in Slack",
        ]
        for name in names:
            self.assertIn(
                "steps.created-pr.outputs.created == 'true'", step("maintain", name)["if"]
            )
        notifier = step("maintain", names[-1])
        self.assertEqual(notifier["uses"], "LedgerHQ/cairn@main")
        self.assertIn("steps.slack-destination.outcome == 'success'", notifier["if"])
        self.assertNotIn("slack-api", json.dumps(ACTIONS["maintain"]))


if __name__ == "__main__":
    unittest.main()
