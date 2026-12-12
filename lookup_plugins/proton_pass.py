"""Read a single-line Proton Pass field on the Ansible controller."""

import shutil
import subprocess

from ansible.errors import AnsibleError
from ansible.plugins.lookup import LookupBase


class LookupModule(LookupBase):
    """Resolve pass:// references without exposing field values."""

    def run(self, terms, variables=None, **kwargs):
        cli = shutil.which("pass-cli")
        if cli is None:
            raise AnsibleError("Proton Pass CLI is not installed on the controller.")

        fields = []
        for reference in terms:
            if not isinstance(reference, str) or not reference.startswith("pass://"):
                raise AnsibleError("Expected a pass://vault/item/field reference.")
            parts = reference[7:].split("/")
            if len(parts) != 3 or not all(parts):
                raise AnsibleError(
                    "Expected a complete pass://vault/item/field reference."
                )
            try:
                result = subprocess.run(
                    [cli, "item", "view", reference, "--output", "human"],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=45,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                raise AnsibleError("Proton Pass lookup failed or timed out.") from None
            if result.returncode:
                # CLI diagnostics may contain sensitive data; never forward them.
                raise AnsibleError(
                    "Proton Pass lookup failed; check CLI login and the field reference."
                )
            value = result.stdout.rstrip(b"\r\n")
            if not value.strip() or any(char in value for char in (b"\n", b"\r", b"\0")):
                raise AnsibleError(
                    "Proton Pass field must be nonempty and single-line."
                )
            try:
                fields.append(value.decode("utf-8"))
            except UnicodeDecodeError:
                raise AnsibleError(
                    "Proton Pass field must be UTF-8 text."
                ) from None
        return fields
