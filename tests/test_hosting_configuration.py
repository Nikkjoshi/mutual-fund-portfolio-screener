"""Guard the static site's production/preview configuration.

Input: wrangler.jsonc. Output: unittest results; no deployment or network calls.
Run: python3 -m unittest tests.test_hosting_configuration -v
"""

import json
from pathlib import Path
import unittest


class HostingConfigurationTests(unittest.TestCase):
    def test_static_previews_are_enabled_without_production_bindings(self):
        root = Path(__file__).resolve().parents[1]
        config = json.loads((root / "wrangler.jsonc").read_text())
        self.assertEqual(config["name"], "mutual-fund-portfolio-screener")
        self.assertEqual(config["assets"]["directory"], "./stocks-to-read-ui")
        self.assertTrue((root / config["assets"]["directory"] / "index.html").is_file())
        self.assertEqual(config["previews"], {})
        self.assertNotIn("routes", config)
        self.assertNotIn("triggers", config)
