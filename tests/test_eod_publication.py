"""Exercise unattended EOD publishing against temporary real Git repositories.

Input: synthetic official-source snapshots and simulated GitHub API/PR responses.
Output: assertions on pushed branches, retained main data and merge requests.
Run: python3 -m unittest tests.test_eod_publication -v
"""

import copy
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

import build_daily_eod_market_data as market
import publish_eod_pull_request as publication
from tests.test_daily_eod_market_data import downloads, quote


class EodPublicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="test-eod-publication-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "checkout"
        self.remote = Path(self.temp.name) / "origin.git"
        self.root.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.test")
        subprocess.run(["git", "init", "--bare", str(self.remote)], check=True, capture_output=True)
        self.git("remote", "add", "origin", str(self.remote))
        site = self.root / "stocks-to-read-ui"
        site.mkdir()
        (site / "portfolio_movement_data.js").write_text(
            'window.SCREENER_DATA = {"data":{"2026-11":[{"isin":"INE1","name":"One"}]}};\n'
        )
        (site / "scheme_holdings_data.json").write_text(
            '{"schemes":{"one":{"holdings":[{"isin":"INE1","name":"One"}]}}}'
        )
        (self.root / "README.md").write_text("Fixture code stays unchanged.\n")
        self.write_snapshot("2026-12-07")
        self.git("add", ".")
        self.git("commit", "-m", "Baseline")
        self.base = self.git("rev-parse", "HEAD")
        self.git("push", "origin", "main")
        self.env = mock.patch.dict(os.environ, {
            "GITHUB_REF": "refs/heads/main", "GITHUB_REPOSITORY": "owner/screener",
            "GH_TOKEN": "synthetic-test-only", "GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "1",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.publisher = publication.Publisher(self.root)
        self.real_command = self.publisher.command
        self.calls = []
        self.open_prs = []
        self.settings = {"default_branch": "main", "allow_auto_merge": True, "allow_squash_merge": True}
        self.protection = {"protected": True, "protection": {"required_status_checks": {"contexts": ["test"]}}}
        self.remote_head = self.base
        self.new_pr_changes = {}
        self.fail_action = None
        self.main_queries = 0
        self.drift_at = None
        self.mock_command = mock.patch.object(self.publisher, "command", side_effect=self.command)
        self.mock_command.start()
        self.addCleanup(self.mock_command.stop)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, text=True, capture_output=True, check=True).stdout.strip()

    def write_snapshot(self, date):
        row = quote("INE1", "NSE", "ONE", 100, 101)
        row.update(TradDt=date, BizDt=date)
        payload = market.build_payload(
            {"INE1": "One"}, dt.date.fromisoformat(date),
            downloads([row], [], [{"ISIN": "INE1", "IssdCptl": "1000000"}]),
            symbol_universe={"INE1": "One"},
        )
        market.write_outputs(payload, self.root / "stocks-to-read-ui/daily_eod_market_data.js",
                             self.root / "market-data/manifest.json", [], [])

    def change_snapshot(self, change):
        path = self.root / "stocks-to-read-ui/daily_eod_market_data.js"
        payload = json.loads(path.read_text().split(" = ", 1)[1].strip()[:-1])
        change(payload)
        manifest = json.loads((self.root / "market-data/manifest.json").read_text())
        for field in ("asOf", "generatedAt", "coverage"):
            manifest[field] = copy.deepcopy(payload[field])
        path.write_text("window.MARKET_DATA = " + json.dumps(payload) + ";\n")
        (self.root / "market-data/manifest.json").write_text(json.dumps(manifest))

    def proposal(self, number=11, **changes):
        result = {
            "number": number, "url": f"https://github.com/owner/screener/pull/{number}",
            "author": {"login": "owner"}, "body": publication.MARKER,
            "baseRefName": "main", "baseRefOid": self.base,
            "headRefName": "automation/eod-2026-12-08-41-1", "headRefOid": "a" * 40,
            "isCrossRepository": False, "isDraft": False, "changedFiles": 2,
            "files": [{"path": path} for path in sorted(publication.OUTPUTS)],
        }
        result.update(changes)
        return result

    def command(self, *args):
        self.calls.append(args)
        if args[0] != "gh":
            return self.real_command(*args)
        if args[1] == "api":
            endpoint = args[2]
            if endpoint == "repos/owner/screener":
                return json.dumps(self.settings)
            if endpoint.endswith("/branches/main"):
                return json.dumps(self.protection)
            if endpoint == "user":
                return '{"login":"owner"}'
            if endpoint.endswith("/git/ref/heads/main"):
                self.main_queries += 1
                head = "b" * 40 if self.drift_at and self.main_queries >= self.drift_at else self.remote_head
                return json.dumps({"object": {"sha": head}})
            self.fail(f"Unexpected API request: {endpoint}")
        self.assertEqual(args[1], "pr")
        action = args[2]
        tail = list(args[3:])
        index = tail.index("--repo")
        del tail[index:index + 2]
        if action == self.fail_action:
            raise publication.PublicationError("Simulated GitHub permission/auth failure")
        if action == "list":
            return json.dumps([{key: pr[key] for key in ("number", "headRefName")} for pr in self.open_prs])
        if action == "view":
            if tail[0].isdigit():
                return json.dumps(next(pr for pr in self.open_prs if str(pr["number"]) == tail[0]))
            changes = {"headRefName": tail[0], "headRefOid": self.git("rev-parse", "HEAD")}
            changes.update(self.new_pr_changes)
            return json.dumps(self.proposal(12, **changes))
        if action == "create":
            body = Path(tail[tail.index("--body-file") + 1]).read_text()
            self.assertIn(publication.MARKER, body)
            self.assertIn("/actions/runs/42", body)
            return "https://github.com/owner/screener/pull/12"
        if action in ("close", "merge"):
            return ""
        self.fail(f"Unexpected PR operation: {action}")

    def mutations(self):
        return [call for call in self.calls if call[:2] == ("gh", "pr") and call[2] in ("create", "close", "merge")]

    def assert_no_publish(self):
        self.assertFalse(self.mutations())
        self.assertFalse(any(call[:2] == ("git", "push") for call in self.calls))
        self.assertEqual(self.git("rev-parse", "main"), self.base)

    def test_real_git_push_contains_only_eod_outputs_and_auto_merge_pins_head(self):
        self.write_snapshot("2026-12-08")
        result = self.publisher.publish()
        self.assertIn("Auto-merge requested", result)
        branch = "automation/eod-2026-12-08-42-1"
        head = self.git("rev-parse", "HEAD")
        diff = self.git("diff", "--name-only", f"{self.base}...{head}")
        self.assertEqual(set(diff.splitlines()), publication.OUTPUTS)
        self.assertEqual(self.git("rev-parse", f"refs/remotes/origin/{branch}"), head)
        self.assertEqual(self.git("rev-parse", "main"), self.base)
        self.assertEqual(self.git("rev-parse", "origin/main"), self.base)
        merge = self.mutations()[-1]
        self.assertEqual(merge[-4:], ("--auto", "--squash", "--match-head-commit", head))
        self.assertNotIn("--admin", merge)

    def test_duplicate_or_holiday_is_a_true_noop(self):
        self.assertIn("NO_CHANGES", self.publisher.publish())
        self.assert_no_publish()

    def test_extra_tracked_code_change_is_rejected_before_push(self):
        self.write_snapshot("2026-12-08")
        (self.root / "README.md").write_text("Unrelated edit")
        with self.assertRaisesRegex(publication.PublicationError, "two tracked"):
            self.publisher.publish()
        self.assert_no_publish()

    def test_untracked_executable_is_rejected(self):
        self.write_snapshot("2026-12-08")
        (self.root / "unexpected.py").write_text("print('unexpected')")
        with self.assertRaises(publication.PublicationError):
            self.publisher.publish()
        self.assert_no_publish()

    def test_insufficient_coverage_preserves_main_and_creates_no_pr(self):
        self.write_snapshot("2026-12-08")
        def remove_quotes(payload):
            payload["coverage"].update(priced=0, marketCap=0)
            payload["securities"]["INE1"].update(ltp=None, marketCapCr=None)
        self.change_snapshot(remove_quotes)
        with self.assertRaisesRegex(market.SourceError, "below"):
            self.publisher.publish()
        self.assert_no_publish()

    def test_stale_universe_is_rejected(self):
        self.write_snapshot("2026-12-08")
        self.change_snapshot(lambda payload: payload["coverage"].update(universeSha256="stale"))
        with self.assertRaisesRegex(publication.PublicationError, "identities"):
            self.publisher.publish()
        self.assert_no_publish()

    def test_holdings_ticker_universe_is_rechecked(self):
        self.write_snapshot("2026-12-08")
        self.change_snapshot(lambda payload: payload["coverage"].update(symbolUniverseSha256="stale"))
        with self.assertRaisesRegex(publication.PublicationError, "identities"):
            self.publisher.publish()
        self.assert_no_publish()

    def test_manifest_must_match_snapshot(self):
        self.write_snapshot("2026-12-08")
        path = self.root / "market-data/manifest.json"
        manifest = json.loads(path.read_text())
        manifest["asOf"] = "2026-12-09"
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(publication.PublicationError, "disagree"):
            self.publisher.publish()
        self.assert_no_publish()

    def test_mixed_quote_dates_are_rejected(self):
        self.write_snapshot("2026-12-08")
        self.change_snapshot(lambda payload: payload["securities"]["INE1"].update(asOf="2026-12-07"))
        with self.assertRaisesRegex(publication.PublicationError, "different trading date"):
            self.publisher.publish()
        self.assert_no_publish()

    def test_future_snapshot_is_rejected(self):
        self.write_snapshot("2099-12-08")
        with self.assertRaisesRegex(publication.PublicationError, "future"):
            self.publisher.publish()
        self.assert_no_publish()

    def test_same_day_byte_changes_require_manual_review(self):
        self.change_snapshot(lambda payload: payload.update(generatedAt="2026-12-07T23:59:59+05:30"))
        with self.assertRaisesRegex(publication.PublicationError, "manual review"):
            self.publisher.publish()
        self.assert_no_publish()

    def test_old_managed_failed_proposal_is_closed_before_new_one_without_deletion(self):
        self.write_snapshot("2026-12-08")
        self.open_prs = [self.proposal()]
        old_branch = self.open_prs[0]["headRefName"]
        self.git("branch", old_branch, self.base)
        self.git("push", "origin", old_branch)
        self.publisher.publish()
        self.assertEqual([call[2] for call in self.mutations()], ["close", "create", "merge"])
        self.assertEqual(self.git("rev-parse", f"origin/{old_branch}"), self.base)
        self.assertFalse(any("--force" in call or "--delete" in call for call in self.calls))

    def test_unknown_or_modified_eod_proposals_fail_loudly_without_closing(self):
        self.write_snapshot("2026-12-08")
        for changes in (
            {"author": {"login": "stranger"}}, {"body": "manual proposal"},
            {"changedFiles": 3}, {"isCrossRepository": True},
            {"files": [{"path": "README.md"}]},
        ):
            with self.subTest(changes=changes):
                self.open_prs = [self.proposal(**changes)]
                with self.assertRaisesRegex(publication.PublicationError, "inspect it manually"):
                    self.publisher.publish()
                self.assert_no_publish()

    def test_unrelated_monthly_pr_is_untouched(self):
        self.write_snapshot("2026-12-08")
        self.open_prs = [self.proposal(headRefName="automation/monthly-2026-11", body="Monthly")]
        self.publisher.publish()
        self.assertNotIn("close", [call[2] for call in self.mutations()])

    def test_main_advance_before_push_requires_rebuild(self):
        self.write_snapshot("2026-12-08")
        self.remote_head = "b" * 40
        with self.assertRaisesRegex(publication.PublicationError, "main advanced"):
            self.publisher.publish()
        self.assert_no_publish()

    def test_main_advance_after_push_never_requests_merge(self):
        self.write_snapshot("2026-12-08")
        self.drift_at = 2
        with self.assertRaisesRegex(publication.PublicationError, "main advanced"):
            self.publisher.publish()
        self.assertFalse(self.mutations())
        self.assertEqual(self.git("rev-parse", "origin/main"), self.base)

    def test_changed_pr_head_cannot_receive_auto_merge(self):
        self.write_snapshot("2026-12-08")
        self.new_pr_changes = {"headRefOid": "b" * 40}
        with self.assertRaisesRegex(publication.PublicationError, "PR head"):
            self.publisher.publish()
        self.assertNotIn("merge", [call[2] for call in self.mutations()])

    def test_extra_file_on_created_pr_cannot_receive_auto_merge(self):
        self.write_snapshot("2026-12-08")
        self.new_pr_changes = {"changedFiles": 3}
        with self.assertRaisesRegex(publication.PublicationError, "trusted EOD-only"):
            self.publisher.publish()
        self.assertNotIn("merge", [call[2] for call in self.mutations()])

    def test_auto_merge_disabled_has_no_fallback(self):
        self.settings["allow_auto_merge"] = False
        with self.assertRaisesRegex(publication.PublicationError, "Enable repository auto-merge"):
            self.publisher.publish()
        self.assert_no_publish()

    def test_required_test_cannot_be_removed(self):
        self.protection["protection"]["required_status_checks"]["contexts"] = []
        with self.assertRaisesRegex(publication.PublicationError, "required test"):
            self.publisher.publish()
        self.assert_no_publish()

    def test_missing_secret_fails_before_any_api_request(self):
        os.environ["GH_TOKEN"] = ""
        with self.assertRaisesRegex(publication.PublicationError, "Missing EOD_AUTOMATION_TOKEN"):
            self.publisher.publish()
        self.assertFalse(self.calls)

    def test_nonproduction_dispatch_is_rejected(self):
        os.environ["GITHUB_REF"] = "refs/heads/codex/feature"
        with self.assertRaisesRegex(publication.PublicationError, "restricted"):
            self.publisher.publish()
        self.assertFalse(self.calls)

    def test_missing_run_identity_cannot_create_branch(self):
        self.write_snapshot("2026-12-08")
        os.environ["GITHUB_RUN_ATTEMPT"] = ""
        with self.assertRaisesRegex(publication.PublicationError, "run ID"):
            self.publisher.publish()
        self.assert_no_publish()

    def test_merge_api_failure_never_bypasses_checks_or_pushes_main(self):
        self.write_snapshot("2026-12-08")
        self.fail_action = "merge"
        with self.assertRaises(publication.PublicationError):
            self.publisher.publish()
        self.assertEqual(self.git("rev-parse", "origin/main"), self.base)
        pushes = [call[-1] for call in self.calls if call[:2] == ("git", "push")]
        self.assertEqual(pushes, ["HEAD:refs/heads/automation/eod-2026-12-08-42-1"])


if __name__ == "__main__":
    unittest.main()
