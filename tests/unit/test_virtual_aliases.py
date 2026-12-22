"""Exercise Postfix map rendering without SMTP or Proton Pass access."""

import unittest
from pathlib import Path

import jinja2
import yaml


ROOT = Path(__file__).resolve().parents[2]


class VirtualAliasTests(unittest.TestCase):
    def test_default_preserves_local_aliases(self):
        defaults = yaml.safe_load((ROOT / "defaults/main.yml").read_text())
        self.assertEqual(defaults["system_mail_relay_virtual_aliases"], {})
        self.assertIn("root", defaults["system_mail_relay_aliases"])

    def test_virtual_map_with_and_without_service_account(self):
        template = jinja2.Environment(
            loader=jinja2.FileSystemLoader(ROOT / "templates"),
            undefined=jinja2.StrictUndefined,
            trim_blocks=True,
        ).get_template("virtual_forward.j2")
        aliases = {"root": "ops@example.invalid", "@pi.lan": "ops@example.invalid"}
        for service in (False, True):
            with self.subTest(service=service):
                if service:
                    aliases["arpwatch"] = "root"
                output = template.render(
                    ansible_managed="managed", system_mail_relay_virtual_aliases=aliases
                )
                rows = [line.split() for line in output.splitlines() if not line.startswith("#")]
                self.assertEqual(dict(rows), aliases)
                self.assertEqual(len(rows), len(aliases))
