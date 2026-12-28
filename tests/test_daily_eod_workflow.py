"""Verify the manual and scheduled EOD workflow keeps its publication guardrails.

Input: .github/workflows/refresh_daily_eod_market_data.yml.
Output: unittest assertions over the workflow's durable safety contract.
Run: python -m unittest tests.test_daily_eod_workflow -v
"""

import unittest
from pathlib import Path


WORKFLOW = (
    Path(__file__).resolve().parents[1]
    / ".github"
    / "workflows"
    / "refresh_daily_eod_market_data.yml"
)


class DailyEodWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = WORKFLOW.read_text(encoding="utf-8")

    def test_is_manual_scheduled_and_serialized(self):
        self.assertIn("workflow_dispatch:", self.text)
        self.assertIn("schedule:", self.text)
        self.assertIn('cron: "15 16 * * 1-5"', self.text)
        self.assertIn("group: daily-eod-market-refresh", self.text)
        self.assertIn("cancel-in-progress: false", self.text)

    def test_scheduled_runs_fall_back_to_default_lookback(self):
        self.assertIn("LOOKBACK_DAYS: ${{ inputs.lookback_days || '10' }}", self.text)

    def test_morning_catchup_includes_saturday_and_sunday(self):
        self.assertIn('cron: "0 2 * * *"', self.text)

    def test_publisher_replaces_the_silent_open_pr_skip(self):
        self.assertIn("python publish_eod_pull_request.py publish", self.text)
        self.assertNotIn("skipping a new proposal", self.text)

    def test_scoped_secret_is_required_for_checkout_and_publication(self):
        self.assertIn("token: ${{ secrets.EOD_AUTOMATION_TOKEN }}", self.text)
        self.assertIn("GH_TOKEN: ${{ secrets.EOD_AUTOMATION_TOKEN }}", self.text)
        self.assertNotIn("GH_TOKEN: ${{ github.token }}", self.text)
        self.assertIn("contents: read", self.text)
        self.assertIn('"$GITHUB_REF" != "refs/heads/main"', self.text)
        self.assertLess(self.text.index("python publish_eod_pull_request.py check"),
                        self.text.index("Download, build, and validate candidate snapshot"))

    def test_builds_in_staging_and_runs_eod_safety_checks(self):
        self.assertIn("$RUNNER_TEMP/eod-refresh", self.text)
        self.assertIn("tests.test_daily_eod_market_data", self.text)
        self.assertIn("build_daily_eod_market_data.py", self.text)
        self.assertIn("--manifest market-data/manifest.json", self.text)
        self.assertIn('--holdings-data "$GITHUB_WORKSPACE/stocks-to-read-ui/scheme_holdings_data.json"', self.text)

    def test_retains_audit_evidence_for_thirty_days(self):
        self.assertIn("actions/upload-artifact@v4", self.text)
        self.assertIn("market-data/raw/", self.text)
        self.assertIn("refresh.log", self.text)
        self.assertIn("retention-days: 30", self.text)

    def test_only_reviewed_website_outputs_are_staged(self):
        self.assertIn("stocks-to-read-ui/daily_eod_market_data.js", self.text)
        self.assertIn("market-data/manifest.json", self.text)
        self.assertIn("Unexpected tracked output changed", self.text)
        self.assertIn("python publish_eod_pull_request.py publish", self.text)


if __name__ == "__main__":
    unittest.main()
