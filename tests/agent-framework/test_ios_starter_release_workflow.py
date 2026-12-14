"""Validate the workflow that distributes signed Vaniawl framework releases."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = "ios-starter-framework-update.yml"
TEMPLATE = ROOT / "agent-framework/templates" / WORKFLOW


class StarterFrameworkReleaseWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workflow = yaml.safe_load(TEMPLATE.read_text())
        self.prepare = self.workflow["jobs"]["prepare"]
        self.publish = self.workflow["jobs"]["publish"]

    def test_shell_blocks_parse(self):
        for job in (self.prepare, self.publish):
            for step in job["steps"]:
                if "run" in step:
                    run = re.sub(r"\$\{\{[^}]+\}\}", "EXPRESSION", step["run"])
                    result = subprocess.run(["bash", "-n"], input=run, text=True, capture_output=True)
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_prepare_and_publish_credentials_are_separate(self):
        self.assertEqual(self.prepare.get("permissions", self.workflow["permissions"]), {"contents": "read"})
        self.assertEqual(self.publish["needs"], "prepare")
        self.assertEqual(self.publish["permissions"], {"contents": "write", "pull-requests": "write"})
        read = next(step for step in self.prepare["steps"] if step.get("id") == "prepare")
        self.assertEqual(set(read["env"]), {"STARTER_DEPLOY_KEY"})
        self.assertLess(read["run"].index('rm -f -- "$work/read-key"'), read["run"].index('verify-tag'))
        self.assertLess(read["run"].index('verify-tag'), read["run"].index('update-framework.py'))
        self.assertNotIn("IOS_STARTER_DEPLOY_KEY", repr(self.publish))
        self.assertIn("--skip-workflow-scaffolds", read["run"])
        for job in (self.prepare, self.publish):
            self.assertIs(job["steps"][0]["with"]["persist-credentials"], False)

    def test_signed_legacy_recovery_has_history_and_keeps_version_immutable(self):
        self.assertEqual(self.prepare["steps"][0]["with"]["fetch-depth"], 0)
        prepare = next(step["run"] for step in self.prepare["steps"] if step.get("id") == "prepare")
        fetch = next(line for line in prepare.splitlines() if ' fetch ' in line)
        self.assertNotIn("--depth", fetch)
        guard = prepare.split("<<'PYVERSION'\n", 1)[1].split("\nPYVERSION", 1)[0]
        source_url = "https://github.com/Vaniawl/ios-starter.git"
        with tempfile.TemporaryDirectory() as work:
            version = Path(work) / "VERSION"
            version.write_text("1.1.6\n")
            version.with_name(".framework-payload.json").write_text(json.dumps({
                "source_url": source_url, "source_commit": "a" * 40,
            }))
            result = subprocess.run([sys.executable, "-", "1.1.6", str(version)],
                                    input=guard, text=True, capture_output=True, check=False,
                                    env=dict(os.environ, AF_TEMPLATE_URL=source_url, AF_SOURCE_COMMIT="b" * 40))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("different commit", result.stderr)

    def test_publish_applies_patch_and_opens_only_a_versioned_review_branch(self):
        steps = "\n".join(step.get("run", "") for step in self.publish["steps"])
        self.assertIn("git apply --index", steps)
        self.assertIn("git diff --cached --quiet -- .github/workflows", steps)
        self.assertIn('"$actual" == "$GITHUB_SHA"', steps)
        self.assertIn('prefix="ios-starter/', steps)
        self.assertIn("gh pr create", steps)
        self.assertIn("isCrossRepository", steps)
        self.assertNotIn("--force", steps)
        self.assertNotIn("gh pr merge", steps)
        self.assertNotIn("update-framework.py", steps)

    def test_source_workflow_matches_template(self):
        copy = ROOT / ".github/workflows" / WORKFLOW
        if (ROOT / "foundation/release.json").is_file() and not (ROOT / ".project-initialized").exists():
            self.assertEqual(copy.read_bytes(), TEMPLATE.read_bytes())
