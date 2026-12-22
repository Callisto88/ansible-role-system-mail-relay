# Ansible role: system mail relay

Configures a Debian or Ubuntu host as a loopback-only Postfix SMTP client. It
is intended for system notifications such as mdadm, SMART, cron and unattended
upgrades, not for receiving mail from the network.

The role retrieves SMTP credentials at runtime from Proton Pass. Inventory
contains only `pass://vault/item/field` references; secrets are never stored in
Git or duplicated in Ansible Vault.

## Requirements

On the Ansible controller:

- Ansible Core 2.16 or newer;
- Proton Pass CLI available as `pass-cli`;
- an authenticated CLI session with access to the referenced vault.

The managed host must use Debian or Ubuntu. The role installs Postfix,
`libsasl2-modules`, CA certificates and `bsd-mailx`.

## Installation

Pin this role to a published commit in the consuming project. Copy the
`postfix_upstream` entry from [requirements.yml](requirements.yml) alongside
it. The upstream Geerlingguy role installs Postfix and manages its listeners
and service. The relay role handles credentials, TLS, address maps and aliases.

Then install it:

```sh
ansible-galaxy role install -r requirements.yml
```

## Proton Pass item

Create a login item in the desired Proton Pass vault. For example, an item
named `Example SMTP relay` in the `Example Vault` vault produces these references:

```yaml
system_mail_relay_user_ref: "pass://Example Vault/Example SMTP relay/username"
system_mail_relay_password_ref: "pass://Example Vault/Example SMTP relay/password"
```

The password field should contain the dedicated Proton SMTP token. Do not put
the username or token directly in inventory, extra variables, Git, logs or
chat.

### Restricting access to one vault

Each lookup is functionally scoped by its complete secret reference and does
not list or search other vaults. For authorization-level isolation, authenticate
`pass-cli` with a Proton Pass Personal Access Token that has `viewer` access
only to the required vault.

Grant the PAT access only to the required vault,
then establish the controller session before running Ansible:

```sh
PROTON_PASS_PERSONAL_ACCESS_TOKEN='...' pass-cli login
pass-cli info
```

Never store the PAT in this repository or pass it as a command-line argument.
PAT sessions are managed by Proton Pass CLI and are intentionally outside the
role's responsibility.

## Usage

```yaml
- name: Configure system mail delivery
  hosts: mail_relay_clients
  become: true
  roles:
    - role: system_mail_relay
      vars:
        system_mail_relay_sender_address: infra@example.com
        system_mail_relay_recipient: operations@example.com
        system_mail_relay_user_ref: >-
          pass://Example Vault/Example SMTP relay/username
        system_mail_relay_password_ref: >-
          pass://Example Vault/Example SMTP relay/password
```

Proton SMTP submission is the default:

```yaml
system_mail_relay_host: smtp.protonmail.ch
system_mail_relay_port: 587
```

The SMTP host and port can be overridden for another authenticated relay.

## Security properties

- credentials are fetched before the role changes the managed host;
- the lookup invokes `pass-cli` without a shell and enforces a timeout;
- CLI diagnostics are suppressed because they may contain sensitive data;
- empty, multiline and non-UTF-8 field values are rejected;
- credential tasks use `no_log` and disable diffs;
- facts containing credentials are not cacheable;
- `/etc/postfix/sasl_passwd` and its compiled map are restricted to root;
- Postfix listens only on loopback by default;
- SMTP transport requires TLS and disallows anonymous SASL.

Postfix necessarily keeps a root-only local credential map so it can send mail
when the Ansible controller is absent.

## Virtual aliases

Set `system_mail_relay_virtual_aliases` to a dictionary of Postfix address
or domain rewrites. For example, to route system mail through a single map:

```yaml
system_mail_relay_aliases: {}
system_mail_relay_virtual_aliases:
  root: "{{ system_mail_relay_recipient }}"
  "@example.invalid": "{{ system_mail_relay_recipient }}"
```

The role compiles `/etc/postfix/virtual_forward` before validating and
restarting Postfix. An empty dictionary leaves existing virtual maps alone.
Local aliases in `/etc/aliases` remain independent.

## Testing delivery

After deployment, send an explicit test from the managed host:

```sh
printf 'System mail relay test\n' | mail -s 'SMTP relay test' root
postqueue -p
```

Confirm receipt and inspect the Postfix journal. Application-specific tests,
such as `mdadm --monitor --scan --test --oneshot`, belong to the consuming
project and are intentionally outside this generic role.

## Role variables

See [`defaults/main.yml`](defaults/main.yml) and
[`meta/argument_specs.yml`](meta/argument_specs.yml). The four required values
are the sender address, recipient address, username reference and password
reference.
