#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Mint and revoke installation tokens of the GitHub App russetleaf-agent-push.

The token-minting core of the agent push credential (docs/specs/phase-1/agent-push-credential.md,
option C; the operator's answers of 2026-12-29: decision 1 A, a GitHub App; decision 2 A, Contents
write and Metadata on five repositories, made six by the agent merge gate spec's decision 9 A of
2026-12-30, which adds russetleaf-llm-summarizer; decision 4 A, the App's private key in the GNOME keyring
through libsecret, a token minted per push; decision 5 A, one installed command, rl-agent-push,
which is tools/agent_push.py and imports this module from beside it). rl-agent-gh
(tools/agent_gh.py, decision brief 259 option D) loads it the same way and asks mint() for the
permission set of each `gh` command it runs, from the same App and keyring item (agent-merge-gate
spec, decision 3 A, 2026-12-30); the sets beyond Contents write follow that spec's decisions 4 B
and 10 A: Pull requests read or write, and Checks, Commit statuses, Actions and Issues read,
never Checks or Commit statuses write.

The keyring item is stored (by the setup guide, not by this module) as the spec's item 3 says:

    label            GitHub russetleaf-agent-push - app private key
    service          russetleaf-agent-push      (the App or tool the item belongs to)
    kind             private-key                (what the item holds)
    app-id           <the App's ID>             (not secret)
    installation-id  <the installation's ID>    (not secret)

The label is the name the Bitwarden item would have under the naming standard
(`<provider> <account> - <purpose>`); `service` and `kind` are the keyring naming rule the spec
proposes for the naming standard. The key is read with `secret-tool lookup service
russetleaf-agent-push kind private-key`; the two IDs with `secret-tool search --all` on the same
two attributes, whose output is read in this process and never printed: only its
`attribute.app-id` and `attribute.installation-id` lines are used, and exactly one item must
match (the output's format is not documented on secret-tool's page; the setup guide's check of
the item confirms it).

GitHub's documentation, read 2026-12-29:
  - The JWT, "Generating a JSON Web Token (JWT) for a GitHub App"
    (https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app):
    iat "To protect against clock drift, we recommend that you set this 60 seconds in the past";
    exp "The time must be no more than 10 minutes into the future."; iss "The client ID or
    application ID of your GitHub App."; alg "This should be `RS256` since your JWT must be signed
    using the `RS256` algorithm."; and "you must use `Authorization: Bearer`".
  - The token, "Create an installation access token for an app",
    POST /app/installations/{installation_id}/access_tokens
    (https://docs.github.com/en/rest/apps/apps#create-an-installation-access-token-for-an-app):
    "Installation tokens expire one hour from the time you create them."; "By default the
    installation token has access to all repositories that the installation can access.";
    `repositories`, "List of repository names that the token should have access to";
    `permissions`, "The permissions granted to the fine-grained access token."; status 201.
  - The revocation, "Revoke an installation access token", DELETE /installation/token
    (https://docs.github.com/en/rest/apps/installations#revoke-an-installation-access-token):
    "Revokes the installation token you're using to authenticate as an installation and access
    this endpoint."; status 204.
  - Headers: Accept "Setting to `application/vnd.github+json` is recommended."; the API version
    in the examples, `X-GitHub-Api-Version: 2026-03-10`.
  - secret-tool(1), Ubuntu 24.04: `secret-tool lookup {attribute} {value} ...` and
    `secret-tool search [--all] {attribute} {value} ...`.

The token is never printed, logged, written to a file or put on a command line: it is held in an
InstallationToken, whose repr and str show only the repository and the expiry, and the only
subprocesses this module runs are the two secret-tool calls, before any token exists. secret-tool
is /usr/bin/secret-tool, never found through PATH, and runs in an environment built from an
allowlist (PATH=/usr/bin:/bin, LANG and LC_ALL=C.UTF-8, HOME, and DBUS_SESSION_BUS_ADDRESS and
XDG_RUNTIME_DIR to reach the keyring), so LD_PRELOAD, LD_LIBRARY_PATH and the rest never pass. Error
messages name the HTTP status and GitHub's `message` field only. Requests go to GitHub's API only,
redirects are refused, no proxy from the environment is used (HTTPS_PROXY and the like), and the
TLS certificates are the system's own, never a file named by SSL_CERT_FILE, SSL_CERT_DIR or the
like, so the environment cannot send a credential elsewhere or trust another certificate.
Signing uses the `cryptography` package (Ubuntu's python3-cryptography); nothing else outside the
standard library.

Usage, as the check of the keyring item that mints a token and revokes it at once (prints no
secret):

  python3 -I ~/.local/bin/agent_push_token.py check --repository russetleaf-docs
"""
import argparse
import base64
import json
import os
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request

from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

API = "https://api.github.com"
API_VERSION = "2026-03-10"
APP_NAME = "russetleaf-agent-push"
KEYRING_ATTRIBUTES = (("service", APP_NAME), ("kind", "private-key"))
# secret-tool by its absolute path (package libsecret-tools), never found through PATH.
SECRET_TOOL = "/usr/bin/secret-tool"
SAFE_PATH = "/usr/bin:/bin"
# The only variables passed on to secret-tool besides PATH, the locale and HOME: what libsecret
# needs to reach the session bus, where the GNOME keyring's secret service runs.
SECRET_TOOL_PASS = ("DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR")
ID_ATTRIBUTES = ("app-id", "installation-id")
# The five repositories of decision 2 A, and russetleaf-llm-summarizer, which the agent merge gate
# spec's decision 9 A (2026-12-30) adds; a token is minted for one of them at a time.
REPOSITORIES = frozenset({
    "russetleaf-agent-state", "russetleaf-docs", "russetleaf-gitops", "russetleaf-infra",
    "russetleaf-llm-summarizer", "russetleaf-wordpress"})
PERMISSIONS = {"contents": "write"}
# A granted token may hold only the permissions asked for, and Metadata read, which every App
# with repository permissions holds (decision 2 A); mint() revokes any other grant.
# The permission sets a caller may ask mint() for: rl-agent-push's Contents write (decision 2 A),
# and the sets rl-agent-gh (tools/agent_gh.py) asks for per command (agent-merge-gate spec,
# decisions 4 B and 10 A, 2026-12-30: Pull requests read or write; Checks, Commit statuses,
# Actions and Issues read; never Checks or Commit statuses write). Until the operator adds those
# permissions to the App and accepts them for the installation, GitHub refuses a token that asks
# for them, so those sets are inert.
ALLOWED_PERMISSIONS = {"contents": ("read", "write"), "pull_requests": ("read", "write"),
                       "checks": ("read",), "statuses": ("read",), "actions": ("read",),
                       "issues": ("read",)}
JWT_BACKDATE = 60      # seconds: GitHub's recommended iat, 60 seconds in the past
JWT_LIFETIME = 540     # seconds after now: under GitHub's 10-minute limit, with a margin
HTTP_TIMEOUT = 30      # seconds
LOOKUP_TIMEOUT = 30    # seconds: an unlock prompt from the keyring may wait this long


class TokenError(Exception):
    """A token could not be minted or revoked. The message never holds a secret."""


class NotRevoked(TokenError):
    """A token was minted but could not be revoked: it stays valid until it expires."""


class InstallationToken:
    """An installation token for one repository. repr and str never show the value."""

    __slots__ = ("_value", "repository", "expires_at")

    def __init__(self, value, repository, expires_at):
        self._value = value
        self.repository = repository
        self.expires_at = expires_at

    @property
    def value(self):
        """The token itself, for the one request or push that uses it."""
        return self._value

    def __repr__(self):
        return f"<InstallationToken for {self.repository}, expires {self.expires_at}>"

    __str__ = __repr__

    def __reduce__(self):
        raise TypeError("an InstallationToken is not serialized")


def keyring_command(action):
    """Return the secret-tool command for an action on the App's item, by its absolute path."""
    command = [SECRET_TOOL, *action]
    for attribute, value in KEYRING_ATTRIBUTES:
        command += [attribute, value]
    return command


def secret_tool_env(environ=None):
    """Return secret-tool's environment, built from an allowlist: a fixed PATH and locale, the
    home folder, and only what it needs to reach the session's secret service over D-Bus. No
    LD_PRELOAD, LD_LIBRARY_PATH or any other variable passes."""
    environ = os.environ if environ is None else environ
    env = {"PATH": SAFE_PATH, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
           "HOME": environ.get("HOME") or os.path.expanduser("~")}
    env.update({name: environ[name] for name in SECRET_TOOL_PASS if environ.get(name)})
    return env


def run_secret_tool(action, run=None, environ=None, with_stderr=False):
    """Run secret-tool on the App's item; return its standard output (bytes), followed by its
    standard error when with_stderr is set: `secret-tool search` writes each item's
    `attribute.<name> = <value>` lines to standard error and the rest to standard output
    (checked with secret-tool on Ubuntu 24.04)."""
    run = subprocess.run if run is None else run
    try:
        result = run(keyring_command(action), env=secret_tool_env(environ), stdin=subprocess.DEVNULL,
                     capture_output=True, timeout=LOOKUP_TIMEOUT, check=False)
    except FileNotFoundError as error:
        raise TokenError("secret-tool is not installed (package libsecret-tools)") from error
    except subprocess.TimeoutExpired as error:
        raise TokenError("secret-tool did not answer: is the login keyring locked?") from error
    if result.returncode != 0 or not result.stdout.strip():
        raise TokenError(f"no keyring item with the attributes {format_attributes()} "
                         f"(secret-tool {action[0]} exit {result.returncode})")
    if with_stderr:
        return result.stdout + b"\n" + (result.stderr or b"")
    return result.stdout


def read_private_key(run=None):
    """Return the App's private key, read from the GNOME keyring with `secret-tool lookup`."""
    pem = run_secret_tool(["lookup"], run)
    try:
        key = serialization.load_pem_private_key(pem.strip() + b"\n", password=None)
    except (ValueError, TypeError, UnsupportedAlgorithm):
        raise TokenError("the keyring item is not an unencrypted PEM private key") from None
    if not isinstance(key, rsa.RSAPrivateKey):
        raise TokenError("the keyring item is not an RSA private key")
    return key


def read_app_ids(run=None):
    """Return (App ID, installation ID), the item's two attributes that are not secret."""
    text = run_secret_tool(["search", "--all"], run, with_stderr=True).decode("utf-8", "replace")
    items = len(re.findall(r"^\[/", text, re.M))
    if items != 1:
        raise TokenError(f"{items} keyring items with the attributes {format_attributes()}, expected 1")
    ids = []
    for name in ID_ATTRIBUTES:
        found = re.findall(rf"^attribute\.{re.escape(name)} = (\d+)$", text, re.M)
        if len(found) != 1:
            raise TokenError(f"the keyring item has no numeric attribute {name}")
        ids.append(found[0])
    return ids[0], ids[1]


def format_attributes():
    """Return the keyring attributes as `name=value` words, for messages."""
    return " ".join(f"{name}={value}" for name, value in KEYRING_ATTRIBUTES)


def b64url(data):
    """Return data in unpadded base64url, as JSON Web Tokens use."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def build_jwt(private_key, app_id, now=None):
    """Return the App's JWT: RS256, iat 60 seconds back, exp 9 minutes ahead, iss the App ID."""
    if not str(app_id).strip():
        raise TokenError("no App ID")
    now = int(time.time() if now is None else now)
    header = {"alg": "RS256", "typ": "JWT"}
    payload = {"iat": now - JWT_BACKDATE, "exp": now + JWT_LIFETIME, "iss": str(app_id)}
    signing_input = ".".join(b64url(json.dumps(part, separators=(",", ":")).encode())
                             for part in (header, payload))
    signature = private_key.sign(signing_input.encode("ascii"), padding.PKCS1v15(), hashes.SHA256())
    return signing_input + "." + b64url(signature)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects, so an Authorization header never goes to another address."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def tls_context():
    """Return a TLS context that verifies certificates and host names against the system's own
    certificates (OpenSSL's built-in paths), whatever SSL_CERT_FILE or SSL_CERT_DIR say."""
    paths = ssl.get_default_verify_paths()
    cafile = paths.openssl_cafile if os.path.isfile(paths.openssl_cafile or "") else None
    capath = paths.openssl_capath if os.path.isdir(paths.openssl_capath or "") else None
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    if cafile or capath:
        context.load_verify_locations(cafile=cafile, capath=capath)
    return context


# No proxy from the environment (an empty ProxyHandler), no redirect, and the system's certificates.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect,
                                     urllib.request.HTTPSHandler(context=tls_context()))


def http(method, url, bearer, body=None):
    """Send one request to GitHub's API; return (status, parsed JSON or None)."""
    if not url.startswith(API + "/"):
        raise TokenError("requests go to GitHub's API only")
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {bearer}",
        "X-GitHub-Api-Version": API_VERSION,
        "User-Agent": APP_NAME,
        **({"Content-Type": "application/json"} if data is not None else {}),
    })
    try:
        with OPENER.open(request, timeout=HTTP_TIMEOUT) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise TokenError(f"{method} {url[len(API):]} failed: {type(error).__name__}") from None
    try:
        return status, json.loads(raw) if raw else None
    except ValueError:
        return status, None


def github_message(parsed):
    """Return GitHub's `message` field of an error response, shortened, or an empty string."""
    if isinstance(parsed, dict) and isinstance(parsed.get("message"), str):
        return ": " + parsed["message"][:200]
    return ""


def check_permissions(permissions):
    """Refuse a permission set that is empty or holds anything outside ALLOWED_PERMISSIONS."""
    if not isinstance(permissions, dict) or not permissions or any(
            level not in ALLOWED_PERMISSIONS.get(name, ()) for name, level in permissions.items()):
        raise TokenError(f"the permissions {permissions!r} are not ones this App's tools ask for")


def mint(app_id, installation_id, repository, private_key=None, request=http, now=None,
         permissions=None):
    """Return an InstallationToken for one repository with only the given permissions
    (Contents write, rl-agent-push's set, by default). A grant that is not exactly those, with
    Metadata read beside them, is revoked and refused."""
    permissions = dict(PERMISSIONS if permissions is None else permissions)
    check_permissions(permissions)
    if repository not in REPOSITORIES:
        raise TokenError(f"{repository!r} is not one of the App's repositories")
    if not str(installation_id).isdigit():
        raise TokenError("the installation ID is not a number")
    key = private_key if private_key is not None else read_private_key()
    app_jwt = build_jwt(key, app_id, now=now)
    status, parsed = request("POST", f"{API}/app/installations/{installation_id}/access_tokens",
                             app_jwt, {"repositories": [repository], "permissions": permissions})
    if status != 201 or not isinstance(parsed, dict) or not isinstance(parsed.get("token"), str):
        raise TokenError(f"GitHub refused the token: HTTP {status}{github_message(parsed)}")
    token = InstallationToken(parsed["token"], repository, parsed.get("expires_at"))
    granted = parsed.get("permissions")
    names = [item.get("name") for item in parsed.get("repositories") or [] if isinstance(item, dict)]
    allowed = {**permissions, "metadata": "read"}
    wider = (not isinstance(granted, dict)
             or any(granted.get(name) != level for name, level in permissions.items())
             or any(allowed.get(name) != level for name, level in granted.items()))
    if wider or names != [repository]:
        problem = "GitHub granted a token wider than asked, or not for that repository"
        try:
            revoke(token, request=request)
        except TokenError as error:
            raise NotRevoked(f"{problem}, and revoking it failed ({error}): it stays valid until "
                             f"{token.expires_at}") from None
        raise TokenError(f"{problem}: it was revoked")
    return token


def revoke(token, request=http):
    """Revoke the token with DELETE /installation/token; GitHub answers 204. Any failure,
    a network error included, raises NotRevoked: the token may still be valid."""
    try:
        status, parsed = request("DELETE", f"{API}/installation/token", token.value)
    except NotRevoked:
        raise
    except TokenError as error:
        raise NotRevoked(f"GitHub did not revoke the token: {error}") from None
    if status != 204:
        raise NotRevoked(f"GitHub did not revoke the token: HTTP {status}{github_message(parsed)}")


def main(argv=None, request=http, read_ids=read_app_ids):
    """`check`: mint a token and revoke it at once; print only the repository and the expiry."""
    parser = argparse.ArgumentParser(description="Mint and revoke a russetleaf-agent-push token.")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="mint a token for one repository and revoke it at once")
    check.add_argument("--repository", required=True, choices=sorted(REPOSITORIES))
    args = parser.parse_args(argv)
    try:
        app_id, installation_id = read_ids()
        token = mint(app_id, installation_id, args.repository, request=request)
        print(f"Minted a token for {token.repository}, expiring {token.expires_at}")
        revoke(token, request=request)
        print("Revoked it")
    except TokenError as error:
        print(f"agent_push_token: {error}", file=sys.stderr)
        return 3 if isinstance(error, NotRevoked) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
