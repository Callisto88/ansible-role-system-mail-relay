"""Synthetic tests: never contact Proton Pass or use real credentials."""

import importlib.util
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from ansible.errors import AnsibleError


path = Path(__file__).resolve().parents[2] / "lookup_plugins/proton_pass.py"
spec = importlib.util.spec_from_file_location("proton_pass_lookup", path)
plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin)


class ProtonPassLookupTests(unittest.TestCase):
    def setUp(self):
        self.lookup = plugin.LookupModule()
        self.which = patch.object(
            plugin.shutil, "which", return_value="/fake/pass-cli"
        )
        self.which.start()
        self.addCleanup(self.which.stop)

    def test_fields_are_read_as_arguments_without_a_shell(self):
        references = [
            "pass://Example Vault/SMTP relay/username",
            "pass://Example Vault/SMTP relay/password",
        ]
        with patch.object(plugin.subprocess, "run") as run:
            run.side_effect = [
                subprocess.CompletedProcess([], 0, b"synthetic-user\n", b""),
                subprocess.CompletedProcess([], 0, b" synthetic-password \n", b""),
            ]
            self.assertEqual(
                self.lookup.run(references),
                ["synthetic-user", " synthetic-password "],
            )
            for call, reference in zip(run.call_args_list, references):
                self.assertEqual(
                    call.args[0],
                    [
                        "/fake/pass-cli",
                        "item",
                        "view",
                        reference,
                        "--output",
                        "human",
                    ],
                )
                self.assertNotIn("shell", call.kwargs)
                self.assertEqual(call.kwargs["timeout"], 45)

    def test_bad_references_do_not_invoke_cli(self):
        with patch.object(plugin.subprocess, "run") as run:
            bad_references = (
                None,
                "",
                "file:///tmp/key",
                "pass://Example Vault/item",
                "pass://Example Vault//password",
            )
            for value in bad_references:
                with self.subTest(value=value), self.assertRaises(AnsibleError):
                    self.lookup.run([value])
            run.assert_not_called()

    def test_errors_do_not_expose_cli_output(self):
        result = subprocess.CompletedProcess([], 1, b"SECRET", b"SECRET")
        with patch.object(plugin.subprocess, "run", return_value=result):
            with self.assertRaises(AnsibleError) as error:
                self.lookup.run(["pass://Example Vault/item/password"])
            self.assertNotIn("SECRET", str(error.exception))

    def test_invalid_fields_are_rejected_without_exposure(self):
        invalid_values = (
            b"",
            b" \n",
            b"SECRET\nsecond",
            b"SECRET\0",
            b"SECRET\xff",
        )
        for value in invalid_values:
            result = subprocess.CompletedProcess([], 0, value, b"")
            with self.subTest(value=value), patch.object(
                plugin.subprocess, "run", return_value=result
            ):
                with self.assertRaises(AnsibleError) as error:
                    self.lookup.run(["pass://Example Vault/item/password"])
                self.assertNotIn("SECRET", str(error.exception))

    def test_timeout_does_not_expose_diagnostics(self):
        timeout = subprocess.TimeoutExpired(
            "pass-cli", 45, output=b"SECRET", stderr=b"SECRET"
        )
        with patch.object(plugin.subprocess, "run", side_effect=timeout):
            with self.assertRaises(AnsibleError) as error:
                self.lookup.run(["pass://Example Vault/item/password"])
            self.assertNotIn("SECRET", str(error.exception))


if __name__ == "__main__":
    unittest.main()
