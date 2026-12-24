import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from release_version import merged_title, next_tag, plan, run

REPO = "owner/bot"


def pull(sha):
    return {
        "merged_at": "2026-12-24",
        "merge_commit_sha": sha,
        "title": "feat: comando",
        "base": {"ref": "main"},
        "head": {"ref": "staging", "repo": {"full_name": REPO}},
    }


class ReleaseTests(unittest.TestCase):
    def test_titles(self):
        for title, expected in [
            ("fix: status", "v1.0.3"),
            ("feat: comando", "v1.1.0"),
            ("feat!: configuração", "v2.0.0"),
            ("fix(bot)!: API", "v2.0.0"),
            ("docs: README", None),
            ("create: deploy", None),
            ("", None),
            ("feat: ", None),
        ]:
            with self.subTest(title=title):
                self.assertEqual(next_tag(title, ["v1.0.2"]), expected)
        self.assertEqual(
            next_tag("fix: x", ["v1.9.9", "v1.10.0", "v2.0.0-rc1"]), "v1.10.1"
        )

    def test_exact_merge(self):
        pr = pull("abc")
        self.assertEqual(merged_title([pr], REPO, "abc"), pr["title"])
        self.assertFalse(merged_title([], REPO, "abc"))
        self.assertFalse(merged_title([pr], REPO, "def"))
        self.assertFalse(merged_title([pr], "fork/bot", "abc"))
        pr["merged_at"] = None
        self.assertFalse(merged_title([pr], REPO, "abc"))

    @patch("release_version.pages")
    def test_resume_and_rerun(self, pages):
        with tempfile.TemporaryDirectory() as folder:
            previous = Path.cwd()
            try:
                os.chdir(folder)
                run("git", "init", "-q", "-b", "main")
                run("git", "init", "--bare", "-q", "remote.git")
                run("git", "remote", "add", "origin", "remote.git")
                for msg in ("base", "merge"):
                    run(
                        "git",
                        "-c",
                        "user.name=test",
                        "-c",
                        "user.email=test@example.org",
                        "commit",
                        "--allow-empty",
                        "-m",
                        msg,
                    )
                run("git", "tag", "v1.0.2", "HEAD~1")
                run("git", "push", "origin", "main")
                sha = run("git", "rev-parse", "HEAD")
                digest = "sha256:" + "a" * 64
                pages.side_effect = [
                    [pull(sha)],
                    [],
                    [{"tag_name": "v1.1.0", "draft": False}],
                ]
                self.assertEqual(plan(REPO, sha, digest), ("v1.1.0", digest))
                self.assertEqual(run("git", "rev-list", "-1", "v1.1.0"), sha)
                self.assertEqual(
                    plan(REPO, sha, "sha256:" + "b" * 64), ("v1.1.0", digest)
                )
                self.assertIsNone(plan(REPO, sha, digest))
                self.assertEqual(run("git", "tag", "--points-at", sha), "v1.1.0")
            finally:
                os.chdir(previous)
