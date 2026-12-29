#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Mint and revoke installation tokens of the GitHub App russetleaf-agent-push.

The token-minting core of the agent push credential (docs/specs/phase-1/agent-push-credential.md,
option C; the operator's answers of 2026-12-29: decision 1 A, a GitHub App; decision 2 A, Contents
write and Metadata on five repositories; decision 4 A, the App's private key in the GNOME keyring
through libsecret, a token minted per push). How the token reaches Git (decision 5) is pending, so
this module only mints and revokes; the push route builds on it.

The private key is read from the GNOME keyring with `secret-tool lookup` and the fixed attributes
in KEYRING_ATTRIBUTES. The item is stored (by the setup guide, not by this module) as:

    label       GitHub russetleaf-agent-push - app private key
    service     russetleaf-agent-push      (the App or tool the item belongs to)
    kind        private-key                (what the item holds)

The label is the name the Bitwarden item would have under the naming standard
(`<provider> <account> - <purpose>`); the two attributes are the keyring naming rule the spec
proposes for the naming standard. The App's client ID and installation ID are not secret and are
passed in by the caller.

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
  - `secret-tool lookup {attribute} {value} ...` (secret-tool(1), Ubuntu 24.04).

The token is never printed, logged, written to a file or put on a command line: it is held in an
InstallationToken, whose repr and str show only the repository and the expiry, and the only
subprocess this module runs is `secret-tool lookup`, before any token exists. Error messages name
the HTTP status and GitHub's `message` field only. Redirects are refused, so a credential is never
sent to another host. Signing uses the `cryptography` package (Ubuntu's python3-cryptography);
nothing else outside the standard library.

Usage, as a check that mints a token and revokes it at once (prints no secret):

  python3 -I tools/agent_push_token.py check --client-id <client ID> \
      --installation-id <installation ID> --repository russetleaf-docs
"""
import argparse
import base64
import contextlib
import json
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
# The five repositories of decision 2 A; a token is minted for one of them at a time.
REPOSITORIES = frozenset({
    "russetleaf-agent-state", "russetleaf-docs", "russetleaf-gitops", "russetleaf-infra",
    "russetleaf-wordpress"})
PERMISSIONS = {"contents": "write"}
# What a granted token may hold: the permissions asked for, and Metadata read, which every App
# with repository permissions holds (decision 2 A).
ALLOWED_GRANT = {"contents": "write", "metadata": "read"}
JWT_BACKDATE = 60      # seconds: GitHub's recommended iat, 60 seconds in the past
JWT_LIFETIME = 540     # seconds after now: under GitHub's 10-minute limit, with a margin
HTTP_TIMEOUT = 30      # seconds
LOOKUP_TIMEOUT = 30    # seconds: an unlock prompt from the keyring may wait this long


class TokenError(Exception):
    """A token could not be minted or revoked. The message never holds a secret."""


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


def read_private_key(run=None):
    """Return the App's private key, read from the GNOME keyring with `secret-tool lookup`."""
    run = subprocess.run if run is None else run
    command = ["secret-tool", "lookup"]
    for attribute, value in KEYRING_ATTRIBUTES:
        command += [attribute, value]
    try:
        result = run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=LOOKUP_TIMEOUT,
                     check=False)
    except FileNotFoundError as error:
        raise TokenError("secret-tool is not installed (package libsecret-tools)") from error
    except subprocess.TimeoutExpired as error:
        raise TokenError("secret-tool did not answer: is the login keyring locked?") from error
    if result.returncode != 0 or not result.stdout.strip():
        raise TokenError(f"no keyring item with the attributes {format_attributes()} "
                         f"(secret-tool exit {result.returncode})")
    try:
        key = serialization.load_pem_private_key(result.stdout.strip() + b"\n", password=None)
    except (ValueError, TypeError, UnsupportedAlgorithm):
        raise TokenError("the keyring item is not an unencrypted PEM private key") from None
    if not isinstance(key, rsa.RSAPrivateKey):
        raise TokenError("the keyring item is not an RSA private key")
    return key


def format_attributes():
    """Return the keyring attributes as `name=value` words, for messages."""
    return " ".join(f"{name}={value}" for name, value in KEYRING_ATTRIBUTES)


def b64url(data):
    """Return data in unpadded base64url, as JSON Web Tokens use."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def build_jwt(private_key, client_id, now=None):
    """Return the App's JWT: RS256, iat 60 seconds back, exp 9 minutes ahead, iss the client ID."""
    if not str(client_id).strip():
        raise TokenError("no client ID")
    now = int(time.time() if now is None else now)
    header = {"alg": "RS256", "typ": "JWT"}
    payload = {"iat": now - JWT_BACKDATE, "exp": now + JWT_LIFETIME, "iss": str(client_id)}
    signing_input = ".".join(b64url(json.dumps(part, separators=(",", ":")).encode())
                             for part in (header, payload))
    signature = private_key.sign(signing_input.encode("ascii"), padding.PKCS1v15(), hashes.SHA256())
    return signing_input + "." + b64url(signature)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects, so an Authorization header never goes to another address."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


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


def mint(client_id, installation_id, repository, private_key=None, request=http, now=None):
    """Return an InstallationToken for one repository with Contents write only."""
    if repository not in REPOSITORIES:
        raise TokenError(f"{repository!r} is not one of the App's repositories")
    if not str(installation_id).isdigit():
        raise TokenError("the installation ID is not a number")
    key = private_key if private_key is not None else read_private_key()
    app_jwt = build_jwt(key, client_id, now=now)
    status, parsed = request("POST", f"{API}/app/installations/{installation_id}/access_tokens",
                             app_jwt, {"repositories": [repository], "permissions": PERMISSIONS})
    if status != 201 or not isinstance(parsed, dict) or not isinstance(parsed.get("token"), str):
        raise TokenError(f"GitHub refused the token: HTTP {status}{github_message(parsed)}")
    granted = parsed.get("permissions")
    names = [item.get("name") for item in parsed.get("repositories") or [] if isinstance(item, dict)]
    wider = (not isinstance(granted, dict) or granted.get("contents") != "write"
             or any(ALLOWED_GRANT.get(name) != level for name, level in granted.items()))
    if wider or names != [repository]:
        token = InstallationToken(parsed["token"], repository, parsed.get("expires_at"))
        with contextlib.suppress(TokenError):
            revoke(token, request=request)
        raise TokenError("GitHub granted a token wider than asked, or not for that repository: revoked at once")
    return InstallationToken(parsed["token"], repository, parsed.get("expires_at"))


def revoke(token, request=http):
    """Revoke the token with DELETE /installation/token; GitHub answers 204."""
    status, parsed = request("DELETE", f"{API}/installation/token", token.value)
    if status != 204:
        raise TokenError(f"GitHub did not revoke the token: HTTP {status}{github_message(parsed)}")


@contextlib.contextmanager
def installation_token(client_id, installation_id, repository, private_key=None, request=http):
    """Yield a token for one repository and revoke it on leaving, whatever happened inside."""
    token = mint(client_id, installation_id, repository, private_key=private_key, request=request)
    try:
        yield token
    finally:
        revoke(token, request=request)


def main(argv=None, request=http):
    """`check`: mint a token and revoke it at once; print only the repository and the expiry."""
    parser = argparse.ArgumentParser(description="Mint and revoke a russetleaf-agent-push token.")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="mint a token for one repository and revoke it at once")
    check.add_argument("--client-id", required=True)
    check.add_argument("--installation-id", required=True)
    check.add_argument("--repository", required=True, choices=sorted(REPOSITORIES))
    args = parser.parse_args(argv)
    try:
        with installation_token(args.client_id, args.installation_id, args.repository,
                                request=request) as token:
            print(f"Minted a token for {token.repository}, expiring {token.expires_at}")
        print("Revoked it")
    except TokenError as error:
        print(f"agent_push_token: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
