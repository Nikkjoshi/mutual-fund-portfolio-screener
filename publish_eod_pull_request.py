"""Propose validated EOD-only changes and request protected GitHub auto-merge.

Input: clean main checkout with staged generator outputs, GH_TOKEN (the scoped
EOD_AUTOMATION_TOKEN secret), and standard GitHub Actions environment variables.
Output: an EOD-only PR with squash auto-merge requested, or an unchanged no-op.
Run: python publish_eod_pull_request.py check|publish [--root PATH]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import build_daily_eod_market_data as market


OUTPUTS = {"stocks-to-read-ui/daily_eod_market_data.js", "market-data/manifest.json"}
MARKER = "<!-- managed-eod-publication:v1 -->"
PR_FIELDS = (
    "number,url,author,body,baseRefName,baseRefOid,headRefName,headRefOid,"
    "isCrossRepository,isDraft,changedFiles,files"
)


class PublicationError(RuntimeError):
    """Stop unattended publication without bypassing the protected PR path."""


class Publisher:
    def __init__(self, root: Path):
        self.root = root
        self.repo = os.environ.get("GITHUB_REPOSITORY", "")

    def command(self, *args: str) -> str:
        try:
            result = subprocess.run(
                args, cwd=self.root, text=True, capture_output=True,
                check=True, timeout=120,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            # Credentials are environment/checkout configuration, never arguments
            # or logs. Do not dump command output that may include auth details.
            raise PublicationError(
                f"{args[0]} {args[1]} failed; check the run, credential expiry, "
                "repository permissions and pending EOD PRs before retrying"
            ) from exc
        return result.stdout.strip()

    def api(self, endpoint: str):
        return json.loads(self.command("gh", "api", endpoint))

    def pr(self, action: str, *args: str) -> str:
        return self.command("gh", "pr", action, "--repo", self.repo, *args)

    def preflight(self) -> str:
        if os.environ.get("GITHUB_REF") != "refs/heads/main":
            raise PublicationError("EOD publication is restricted to refs/heads/main")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", self.repo):
            raise PublicationError("GITHUB_REPOSITORY must identify the target repository")
        if not os.environ.get("GH_TOKEN"):
            raise PublicationError(
                "Missing EOD_AUTOMATION_TOKEN repository secret; no GITHUB_TOKEN fallback"
            )
        settings = self.api(f"repos/{self.repo}")
        if settings.get("default_branch") != "main":
            raise PublicationError("Expected main as the default production branch")
        if not settings.get("allow_auto_merge") or not settings.get("allow_squash_merge"):
            raise PublicationError("Enable repository auto-merge and squash merging before activation")
        branch = self.api(f"repos/{self.repo}/branches/main")
        checks = branch.get("protection", {}).get("required_status_checks", {})
        if not branch.get("protected") or "test" not in checks.get("contexts", []):
            raise PublicationError("Protected main must retain the required test check")
        actor = self.api("user").get("login")
        if not actor:
            raise PublicationError("Could not identify the scoped automation credential owner")
        return actor

    def assert_main_unchanged(self, base: str) -> None:
        current = self.api(f"repos/{self.repo}/git/ref/heads/main")["object"]["sha"]
        if current != base:
            raise PublicationError("main advanced during refresh; rerun to rebuild from its current inputs")

    def validate_snapshot(self) -> dict:
        text = (self.root / "stocks-to-read-ui/daily_eod_market_data.js").read_text()
        prefix = "window.MARKET_DATA = "
        if not text.startswith(prefix) or not text.rstrip().endswith(";"):
            raise PublicationError("Market snapshot must contain only the expected JSON assignment")
        payload = json.loads(text[len(prefix):].rstrip()[:-1])
        manifest = json.loads((self.root / "market-data/manifest.json").read_text())
        previous = json.loads(self.command("git", "show", "HEAD:market-data/manifest.json"))
        for field in ("asOf", "generatedAt", "coverage"):
            if manifest.get(field) != payload.get(field):
                raise PublicationError(f"Market snapshot and manifest disagree on {field}")
        if dt.date.fromisoformat(payload["asOf"]) > dt.datetime.now(market.INDIA_TZ).date():
            raise PublicationError("Refusing a future-dated market snapshot")
        universe = market.load_screener_universe(self.root / "stocks-to-read-ui/portfolio_movement_data.js")
        holdings = market.load_holdings_symbol_universe(self.root / "stocks-to-read-ui/scheme_holdings_data.json")
        coverage = payload["coverage"]
        if (coverage.get("universeSha256") != market.universe_sha256(universe)
                or coverage.get("symbolUniverseSha256") != market.universe_sha256({**universe, **holdings})):
            raise PublicationError("Snapshot identities do not match the current movement/holdings inputs")
        securities = payload["securities"]
        if set(securities) != set(universe):
            raise PublicationError("Snapshot securities do not match the current movement universe")
        if any(row.get("asOf") != payload["asOf"] for row in securities.values()):
            raise PublicationError("Snapshot contains a security from a different trading date")
        if (sum(row.get("ltp") is not None for row in securities.values()) != coverage["priced"]
                or sum(row.get("marketCapCr") is not None for row in securities.values()) != coverage["marketCap"]):
            raise PublicationError("Snapshot quote counts disagree with coverage")
        if market.validate_publication(payload, previous) != "publish":
            raise PublicationError("Changed bytes are not a new validated snapshot; manual review required")
        return manifest

    @staticmethod
    def assert_managed_pr(pr: dict, actor: str) -> None:
        files = {item["path"] for item in pr.get("files", [])}
        if (pr.get("author", {}).get("login") != actor
                or MARKER not in (pr.get("body") or "")
                or pr.get("baseRefName") != "main"
                or not re.fullmatch(r"automation/eod-\d{4}-\d{2}-\d{2}-\d+-\d+", pr.get("headRefName", ""))
                or pr.get("isCrossRepository") or pr.get("isDraft")
                or pr.get("changedFiles") != 2 or files != OUTPUTS):
            raise PublicationError(
                f"PR #{pr.get('number')} is not a trusted EOD-only proposal; inspect it manually"
            )

    def publish(self) -> str:
        actor = self.preflight()
        changed = set(self.command("git", "diff", "--name-only", "HEAD").splitlines())
        if not changed:
            return "NO_CHANGES: no newer snapshot; no PR or merge requested"
        if changed != OUTPUTS or self.command("git", "ls-files", "--others", "--exclude-standard"):
            raise PublicationError("Only the two tracked EOD outputs may change")
        manifest = self.validate_snapshot()
        base = self.command("git", "rev-parse", "HEAD")
        self.assert_main_unchanged(base)
        existing = json.loads(self.pr("list", "--base", "main", "--state", "open",
                                      "--limit", "1000", "--json", "number,headRefName"))
        if len(existing) >= 1000:
            raise PublicationError("Open PR listing reached its limit; inspect the EOD queue manually")
        managed = []
        for item in existing:
            if not item["headRefName"].startswith("automation/eod-"):
                continue
            proposal = json.loads(self.pr("view", str(item["number"]), "--json", PR_FIELDS))
            self.assert_managed_pr(proposal, actor)
            managed.append(proposal)
        run_id = os.environ.get("GITHUB_RUN_ID", "")
        attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
        if not re.fullmatch(r"\d+", run_id) or not re.fullmatch(r"\d+", attempt):
            raise PublicationError("A GitHub run ID and attempt are required for an immutable proposal branch")
        branch = f"automation/eod-{manifest['asOf']}-{run_id}-{attempt}"
        self.command("git", "switch", "-c", branch)
        self.command("git", "add", "--", *sorted(OUTPUTS))
        self.command("git", "-c", "user.name=github-actions[bot]", "-c",
                     "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                     "commit", "-m", f"Refresh EOD market data for {manifest['asOf']}")
        head = self.command("git", "rev-parse", "HEAD")
        if set(self.command("git", "diff", "--name-only", f"{base}...{head}").splitlines()) != OUTPUTS:
            raise PublicationError("Proposal commit includes unexpected changes")
        self.command("git", "push", "origin", f"HEAD:refs/heads/{branch}")
        self.assert_main_unchanged(base)
        # Replace only our previously validated proposals. Keep branches and
        # audits; no force pushes, branch deletions, or writes directly to main.
        for proposal in managed:
            self.pr("close", str(proposal["number"]))
        self.assert_main_unchanged(base)
        coverage = manifest["coverage"]
        body = (
            f"{MARKER}\n\n"
            f"Refresh official NSE/BSE EOD data to {manifest['asOf']}: "
            f"{coverage['priced']}/{coverage['requested']} priced, "
            f"{coverage['marketCap']} market caps. Holdings and code are unchanged.\n\n"
            "Date, identity, coverage and regression gates passed. Squash auto-merge "
            "must satisfy protected main's required checks. Cloudflare deploys after merge.\n\n"
            f"Source hashes, raw files and run evidence: https://github.com/{self.repo}/actions/runs/{run_id}\n"
        )
        with tempfile.TemporaryDirectory(prefix="eod-pr-") as directory:
            body_path = Path(directory) / "body.md"
            body_path.write_text(body)
            self.pr("create", "--base", "main", "--head", branch, "--title",
                    f"Refresh EOD market data for {manifest['asOf']}", "--body-file", str(body_path))
        proposal = json.loads(self.pr("view", branch, "--json", PR_FIELDS))
        self.assert_managed_pr(proposal, actor)
        if proposal["headRefOid"] != head or proposal["baseRefOid"] != base:
            raise PublicationError("PR head or main changed; leave the proposal for inspection/rebuild")
        self.assert_main_unchanged(base)
        self.pr("merge", str(proposal["number"]), "--auto", "--squash", "--match-head-commit", head)
        return f"Auto-merge requested after required checks: {proposal['url']} (EOD {manifest['asOf']})"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "publish"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    try:
        publisher = Publisher(args.root.resolve())
        if args.action == "check":
            publisher.preflight()
            message = "EOD automation credential and repository merge prerequisites passed"
        else:
            message = publisher.publish()
        print(message)
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
                summary.write(message + "\n")
        return 0
    except (PublicationError, market.SourceError, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
