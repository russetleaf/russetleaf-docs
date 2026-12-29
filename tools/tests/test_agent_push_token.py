#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for agent_push_token.py: throwaway RSA keys generated here, GitHub's API stubbed, no network."""
import base64
import contextlib
import io
import json
import logging
import pickle
import secrets
import ssl
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent_push_token as apt

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PEM = KEY.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                        serialization.NoEncryption())
NOW = 1_800_000_000
INSTALLATION = "12345678"
APP = "987654"
REPO = "russetleaf-docs"


def search_output(*items):
    """What `secret-tool search --all` prints for the given (app-id, installation-id) pairs."""
    blocks = []
    for number, (app, installation) in enumerate(items):
        blocks.append(f"[/org/freedesktop/secrets/collection/login/{number + 1}]\n"
                      "label = GitHub russetleaf-agent-push - app private key\n"
                      f"secret = {PEM.decode()}"
                      "created = 2026-12-29 06:00:00\nmodified = 2026-12-29 06:00:00\n"
                      "schema = org.freedesktop.Secret.Generic\n"
                      "attribute.service = russetleaf-agent-push\nattribute.kind = private-key\n"
                      f"attribute.app-id = {app}\nattribute.installation-id = {installation}\n")
    return "".join(blocks).encode()


def fake_token():
    """A random value in a token's shape, made fresh for each test."""
    return "ghs_" + secrets.token_urlsafe(27)


def decode(part):
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


class FakeGitHub:
    """Stands in for apt.http(): records each call and answers from a script."""

    def __init__(self, token, grant=None, repos=None, mint_status=201, revoke_status=204):
        self.token, self.calls = token, []
        self.grant = {"contents": "write", "metadata": "read"} if grant is None else grant
        self.repos = [REPO] if repos is None else repos
        self.mint_status, self.revoke_status = mint_status, revoke_status

    def __call__(self, method, url, bearer, body=None):
        self.calls.append((method, url, bearer, body))
        if method == "POST":
            if self.mint_status != 201:
                return self.mint_status, {"message": "Bad credentials"}
            return 201, {"token": self.token, "expires_at": "2027-01-15T09:00:00Z",
                         "permissions": self.grant,
                         "repositories": [{"name": name} for name in self.repos]}
        return self.revoke_status, None


def secret_tool(lookup_out=PEM, search_out=None, returncode=0):
    """A stub for subprocess.run that answers like `secret-tool lookup` and `search --all`."""
    search_out = search_output((APP, INSTALLATION)) if search_out is None else search_out

    def run(command, **kwargs):
        if command[1] == "lookup":
            return subprocess.CompletedProcess(command, returncode, lookup_out, b"")
        # As the real secret-tool does: the attribute lines go to standard error.
        lines = search_out.splitlines(keepends=True)
        err = b"".join(line for line in lines if line.startswith(b"attribute."))
        out = b"".join(line for line in lines if not line.startswith(b"attribute."))
        return subprocess.CompletedProcess(command, returncode, out, err)
    return mock.Mock(side_effect=run)


class ReadPrivateKey(unittest.TestCase):
    def test_runs_secret_tool_lookup_with_the_fixed_attributes(self):
        run = secret_tool()
        key = apt.read_private_key(run=run)
        self.assertEqual(key.private_numbers(), KEY.private_numbers())
        args, kwargs = run.call_args
        self.assertEqual(args[0], ["/usr/bin/secret-tool", "lookup", "service", "russetleaf-agent-push",
                                   "kind", "private-key"])
        self.assertIs(kwargs["stdin"], subprocess.DEVNULL)
        self.assertTrue(kwargs["capture_output"])

    def test_a_missing_item_a_missing_tool_or_a_locked_keyring_is_refused(self):
        with self.assertRaisesRegex(apt.TokenError, "no keyring item"):
            apt.read_private_key(run=secret_tool(b"", returncode=1))
        with self.assertRaisesRegex(apt.TokenError, "libsecret-tools"):
            apt.read_private_key(run=mock.Mock(side_effect=FileNotFoundError))
        with self.assertRaisesRegex(apt.TokenError, "locked"):
            apt.read_private_key(run=mock.Mock(side_effect=subprocess.TimeoutExpired("x", 1)))

    def test_not_a_key_or_not_rsa_is_refused_without_echoing_the_item(self):
        junk = b"not-a-key-" + secrets.token_hex(8).encode()
        with self.assertRaises(apt.TokenError) as caught:
            apt.read_private_key(run=secret_tool(junk))
        self.assertNotIn(junk.decode(), str(caught.exception))
        self.assertIsNone(caught.exception.__cause__)
        ec_pem = ec.generate_private_key(ec.SECP256R1()).private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
        with self.assertRaisesRegex(apt.TokenError, "not an RSA"):
            apt.read_private_key(run=secret_tool(ec_pem))


class ReadAppIds(unittest.TestCase):
    def test_reads_the_two_id_attributes_of_the_one_item(self):
        run = secret_tool()
        self.assertEqual(apt.read_app_ids(run=run), (APP, INSTALLATION))
        self.assertEqual(run.call_args.args[0], ["/usr/bin/secret-tool", "search", "--all", "service",
                                                 "russetleaf-agent-push", "kind", "private-key"])

    def test_secret_tool_runs_by_absolute_path_with_an_allowlisted_environment(self):
        environ = {"PATH": "/tmp/evil-bin:/usr/bin", "LD_PRELOAD": "/tmp/evil.so",
                   "LD_LIBRARY_PATH": "/tmp/evil", "PYTHONPATH": "/tmp/evil", "HOME": "/home/operator",
                   "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1000/bus",
                   "XDG_RUNTIME_DIR": "/run/user/1000", "GIT_DIR": "/elsewhere"}
        run = secret_tool()
        apt.run_secret_tool(["lookup"], run=run, environ=environ)
        command, env = run.call_args.args[0], run.call_args.kwargs["env"]
        self.assertEqual(command[0], "/usr/bin/secret-tool")
        self.assertEqual(env, {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
                               "HOME": "/home/operator",
                               "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1000/bus",
                               "XDG_RUNTIME_DIR": "/run/user/1000"})

    def test_a_fake_secret_tool_earlier_on_path_is_never_run(self):
        with tempfile.TemporaryDirectory() as folder:
            marker = Path(folder, "ran")
            fake = Path(folder, "secret-tool")
            fake.write_text(f"#!/bin/sh\ntouch '{marker}'\nprintf fake\n")
            fake.chmod(0o755)
            calls = []

            def run(command, **kwargs):
                calls.append((command, kwargs["env"]))
                return subprocess.CompletedProcess(command, 1, b"", b"")
            with mock.patch.dict("os.environ", {"PATH": f"{folder}:/usr/bin:/bin", "LD_PRELOAD": "/tmp/evil.so"}):
                with self.assertRaises(apt.TokenError):
                    apt.read_private_key(run=run)
            self.assertFalse(marker.exists())
            self.assertEqual(calls[0][0][0], "/usr/bin/secret-tool")
            self.assertNotIn("LD_PRELOAD", calls[0][1])
            self.assertEqual(calls[0][1]["PATH"], "/usr/bin:/bin")

    def test_no_item_two_items_or_a_missing_or_bad_id_is_refused_without_echoing_the_output(self):
        for out, reason in ((b"label = something else\n", "0 keyring items"),
                            (search_output((APP, INSTALLATION), ("1", "2")), "2 keyring items"),
                            (search_output((APP, INSTALLATION)).replace(b"attribute.app-id", b"attribute.x"),
                             "app-id"),
                            (search_output(("12a", INSTALLATION)), "app-id"),
                            (search_output((APP, "")), "installation-id")):
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(apt.TokenError, reason) as caught:
                    apt.read_app_ids(run=secret_tool(search_out=out))
                self.assertNotIn("BEGIN", str(caught.exception))


class BuildJwt(unittest.TestCase):
    def test_rs256_iat_60_seconds_back_exp_under_10_minutes_iss_the_app_id(self):
        header, payload, signature = apt.build_jwt(KEY, APP, now=NOW).split(".")
        self.assertEqual(decode(header), {"alg": "RS256", "typ": "JWT"})
        claims = decode(payload)
        self.assertEqual(claims["iat"], NOW - 60)
        self.assertLessEqual(claims["exp"] - NOW, 600)
        self.assertGreater(claims["exp"], NOW)
        self.assertEqual(claims["iss"], APP)
        KEY.public_key().verify(base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4)),
                                f"{header}.{payload}".encode(), padding.PKCS1v15(), hashes.SHA256())

    def test_an_empty_app_id_is_refused(self):
        with self.assertRaises(apt.TokenError):
            apt.build_jwt(KEY, " ", now=NOW)


class Mint(unittest.TestCase):
    def test_asks_for_one_repository_and_contents_write_with_the_jwt(self):
        github = FakeGitHub(fake_token())
        token = apt.mint(APP, INSTALLATION, REPO, private_key=KEY, request=github, now=NOW)
        self.assertEqual(token.value, github.token)
        method, url, bearer, body = github.calls[0]
        self.assertEqual((method, url), ("POST",
                         f"https://api.github.com/app/installations/{INSTALLATION}/access_tokens"))
        self.assertEqual(body, {"repositories": [REPO], "permissions": {"contents": "write"}})
        self.assertEqual(decode(bearer.split(".")[1])["iss"], APP)
        self.assertEqual(len(github.calls), 1)

    def test_a_repository_outside_the_five_or_a_bad_installation_id_sends_nothing(self):
        github = FakeGitHub(fake_token())
        with self.assertRaises(apt.TokenError):
            apt.mint(APP, INSTALLATION, "russetleaf-onprem-jobs", private_key=KEY, request=github)
        with self.assertRaises(apt.TokenError):
            apt.mint(APP, "12/../../user", REPO, private_key=KEY, request=github)
        self.assertEqual(github.calls, [])

    def test_a_refusal_names_the_status_and_message_only(self):
        github = FakeGitHub(fake_token(), mint_status=401)
        with self.assertRaisesRegex(apt.TokenError, "HTTP 401: Bad credentials") as caught:
            apt.mint(APP, INSTALLATION, REPO, private_key=KEY, request=github, now=NOW)
        self.assertNotIn(github.calls[0][2], str(caught.exception))

    def test_a_wider_grant_or_another_repository_is_revoked(self):
        for github in (FakeGitHub(fake_token(), grant={"contents": "write", "workflows": "write"}),
                       FakeGitHub(fake_token(), grant={"contents": "read"}),
                       FakeGitHub(fake_token(), repos=[REPO, "russetleaf-infra"]),
                       FakeGitHub(fake_token(), repos=[])):
            with self.subTest(grant=github.grant, repos=github.repos):
                with self.assertRaisesRegex(apt.TokenError, "it was revoked") as caught:
                    apt.mint(APP, INSTALLATION, REPO, private_key=KEY, request=github, now=NOW)
                self.assertNotIsInstance(caught.exception, apt.NotRevoked)
                self.assertEqual(github.calls[-1][:3],
                                 ("DELETE", "https://api.github.com/installation/token", github.token))
                self.assertNotIn(github.token, str(caught.exception))

    def test_a_wider_grant_whose_revocation_fails_says_so_and_is_not_revoked(self):
        github = FakeGitHub(fake_token(), grant={"contents": "write", "workflows": "write"},
                            revoke_status=500)
        with self.assertRaises(apt.NotRevoked) as caught:
            apt.mint(APP, INSTALLATION, REPO, private_key=KEY, request=github, now=NOW)
        self.assertIn("revoking it failed", str(caught.exception))
        self.assertIn("stays valid until 2027-01-15T09:00:00Z", str(caught.exception))
        self.assertNotIn("it was revoked", str(caught.exception))
        self.assertNotIn(github.token, str(caught.exception))

    def test_read_permissions_are_asked_for_and_checked_for_the_daily_audit(self):
        read = {"contents": "read", "metadata": "read"}
        github = FakeGitHub(fake_token(), grant=dict(read))
        token = apt.mint(APP, INSTALLATION, REPO, private_key=KEY, request=github, now=NOW,
                         permissions=read)
        self.assertEqual(token.value, github.token)
        self.assertEqual(github.calls[0][3], {"repositories": [REPO], "permissions": read})
        self.assertEqual(len(github.calls), 1)

    def test_a_read_token_granted_write_or_missing_a_permission_is_revoked(self):
        read = {"contents": "read", "metadata": "read"}
        for grant in ({"contents": "write", "metadata": "read"}, {"metadata": "read"},
                      {"contents": "read", "metadata": "read", "workflows": "write"}):
            github = FakeGitHub(fake_token(), grant=grant)
            with self.subTest(grant=grant):
                with self.assertRaisesRegex(apt.TokenError, "it was revoked"):
                    apt.mint(APP, INSTALLATION, REPO, private_key=KEY, request=github, now=NOW,
                             permissions=read)
                self.assertEqual(github.calls[-1][0], "DELETE")

    def test_only_the_push_and_the_audit_permissions_may_be_asked_for(self):
        github = FakeGitHub(fake_token())
        for permissions in ({"contents": "write", "workflows": "write"}, {"administration": "write"},
                            {}):
            with self.subTest(permissions=permissions):
                with self.assertRaises(apt.TokenError):
                    apt.mint(APP, INSTALLATION, REPO, private_key=KEY, request=github, now=NOW,
                             permissions=permissions)
        self.assertEqual(github.calls, [])

    def test_reads_the_key_from_the_keyring_when_none_is_given(self):
        github = FakeGitHub(fake_token())
        with mock.patch.object(apt.subprocess, "run", secret_tool()) as run:
            apt.mint(APP, INSTALLATION, REPO, request=github, now=NOW)
        run.assert_called_once()


class Revoke(unittest.TestCase):
    def test_deletes_the_installation_token_with_the_token_itself(self):
        github = FakeGitHub(fake_token())
        apt.revoke(apt.InstallationToken(github.token, REPO, None), request=github)
        self.assertEqual(github.calls, [("DELETE", "https://api.github.com/installation/token",
                                         github.token, None)])

    def test_a_network_error_is_not_revoked_and_the_check_exits_3(self):
        token = apt.InstallationToken(fake_token(), REPO, None)

        def unreachable(method, url, bearer, body=None):
            raise apt.TokenError(f"{method} /installation/token failed: URLError")
        with self.assertRaisesRegex(apt.NotRevoked, "URLError"):
            apt.revoke(token, request=unreachable)

        github = FakeGitHub(fake_token(), grant=dict(apt.READ_PERMISSIONS))

        def mint_then_unreachable(method, url, bearer, body=None):
            if method == "DELETE":
                return unreachable(method, url, bearer, body)
            return github(method, url, bearer, body)
        with mock.patch.object(apt.subprocess, "run", secret_tool()), \
                contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(apt.main(["check", "--repository", REPO], request=mint_then_unreachable), 3)

    def test_any_answer_but_204_is_not_revoked(self):
        github = FakeGitHub(fake_token(), revoke_status=401)
        with self.assertRaisesRegex(apt.NotRevoked, "HTTP 401"):
            apt.revoke(apt.InstallationToken(github.token, REPO, None), request=github)


class Check(unittest.TestCase):
    """`check` asks for a read-only token, so the runbook's "read-only check token" is true."""

    def test_the_check_asks_for_contents_and_metadata_read_only(self):
        github = FakeGitHub(fake_token(), grant=dict(apt.READ_PERMISSIONS))
        with mock.patch.object(apt.subprocess, "run", secret_tool()), \
                contextlib.redirect_stdout(io.StringIO()):
            status = apt.main(["check", "--repository", REPO], request=github)
        self.assertEqual(status, 0)
        self.assertEqual(github.calls[0][3], {"repositories": [REPO],
                                              "permissions": {"contents": "read",
                                                              "metadata": "read"}})
        self.assertEqual([call[0] for call in github.calls], ["POST", "DELETE"])

    def test_a_check_granted_write_is_revoked_and_fails(self):
        github = FakeGitHub(fake_token())  # grants Contents write
        err = io.StringIO()
        with mock.patch.object(apt.subprocess, "run", secret_tool()), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            status = apt.main(["check", "--repository", REPO], request=github)
        self.assertEqual(status, 1)
        self.assertIn("it was revoked", err.getvalue())
        self.assertEqual(github.calls[-1][0], "DELETE")


class TokenNeverShown(unittest.TestCase):
    """The token is never printed, logged, written to a file or put on a command line."""

    def test_repr_and_str_hide_the_value_and_pickling_is_refused(self):
        value = fake_token()
        token = apt.InstallationToken(value, REPO, "2027-01-15T09:00:00Z")
        for shown in (repr(token), str(token), f"{token}", repr([token])):
            self.assertNotIn(value, shown)
        with self.assertRaises(TypeError):
            pickle.dumps(token)

    def test_the_check_prints_logs_runs_and_writes_nothing_with_the_token(self):
        github = FakeGitHub(fake_token(), grant=dict(apt.READ_PERMISSIONS))
        out, err = io.StringIO(), io.StringIO()
        popen = mock.Mock(side_effect=AssertionError("no process may start once a token exists"))
        opened = mock.Mock(side_effect=AssertionError("no file may be opened"))
        with mock.patch.object(apt.subprocess, "run", secret_tool()) as run, \
                mock.patch.object(apt.subprocess, "Popen", popen), \
                mock.patch("builtins.open", opened), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                self.assertNoLogs(level=logging.DEBUG):
            status = apt.main(["check", "--repository", REPO], request=github)
        self.assertEqual(status, 0)
        self.assertEqual([call[0] for call in github.calls], ["POST", "DELETE"])
        self.assertEqual(decode(github.calls[0][2].split(".")[1])["iss"], APP)
        for text in (out.getvalue(), err.getvalue()):
            self.assertNotIn(github.token, text)
            self.assertNotIn(github.calls[0][2], text)  # nor the JWT
        self.assertIn("Minted a token for russetleaf-docs", out.getvalue())
        for call in run.call_args_list:
            self.assertNotIn(github.token, " ".join(map(str, call.args[0])))
        popen.assert_not_called()
        opened.assert_not_called()

    def test_a_check_whose_revocation_fails_exits_3_and_prints_no_token(self):
        github = FakeGitHub(fake_token(), grant=dict(apt.READ_PERMISSIONS), revoke_status=500)
        err = io.StringIO()
        with mock.patch.object(apt.subprocess, "run", secret_tool()), contextlib.redirect_stderr(err), \
                contextlib.redirect_stdout(io.StringIO()):
            status = apt.main(["check", "--repository", REPO], request=github)
        self.assertEqual(status, 3)
        self.assertIn("HTTP 500", err.getvalue())
        self.assertNotIn(github.token, err.getvalue())


class Http(unittest.TestCase):
    def test_only_githubs_api_is_called(self):
        with self.assertRaises(apt.TokenError):
            apt.http("POST", "https://example.com/app/installations/1/access_tokens", "x")

    def test_sends_the_headers_and_returns_the_status_and_json(self):
        response = mock.MagicMock(status=201)
        response.read.return_value = b'{"token": "t"}'
        response.__enter__.return_value = response
        with mock.patch.object(apt.OPENER, "open", return_value=response) as opened:
            status, parsed = apt.http("POST", "https://api.github.com/x", "bearer-value", {"a": 1})
        request = opened.call_args.args[0]
        self.assertEqual((status, parsed), (201, {"token": "t"}))
        self.assertEqual(request.get_header("Authorization"), "Bearer bearer-value")
        self.assertEqual(request.get_header("Accept"), "application/vnd.github+json")
        self.assertEqual(request.get_header("X-github-api-version"), "2026-03-10")
        self.assertEqual(request.data, b'{"a": 1}')

    def test_an_http_error_returns_its_status_and_a_network_error_names_no_secret(self):
        error = urllib.error.HTTPError("https://api.github.com/x", 404, "Not Found", {},
                                       io.BytesIO(b'{"message": "Not Found"}'))
        with mock.patch.object(apt.OPENER, "open", side_effect=error):
            self.assertEqual(apt.http("DELETE", "https://api.github.com/x", "b"),
                             (404, {"message": "Not Found"}))
        with mock.patch.object(apt.OPENER, "open", side_effect=urllib.error.URLError("down")):
            with self.assertRaises(apt.TokenError) as caught:
                apt.http("DELETE", "https://api.github.com/x", "secret-bearer")
        self.assertNotIn("secret-bearer", str(caught.exception))

    def test_redirects_are_refused(self):
        self.assertIsNone(apt.NoRedirect().redirect_request(None, None, 302, "Found", {},
                                                            "https://example.com/"))

    def test_no_proxy_from_the_environment_is_used(self):
        # An opener built the default way under proxy variables routes through the proxy; the
        # module's opener has no proxy handler at all, so those variables are never read.
        proxy = {"HTTPS_PROXY": "http://proxy.example:3128", "https_proxy": "http://proxy.example:3128",
                 "ALL_PROXY": "http://proxy.example:3128"}
        with mock.patch.dict("os.environ", proxy):
            default = urllib.request.build_opener()
        self.assertTrue(any(isinstance(h, urllib.request.ProxyHandler) for h in default.handlers))
        self.assertFalse(any(isinstance(h, urllib.request.ProxyHandler) for h in apt.OPENER.handlers))

    def test_certificates_named_in_the_environment_are_not_loaded(self):
        loaded = []
        with mock.patch.dict("os.environ", {"SSL_CERT_FILE": "/tmp/evil.pem", "SSL_CERT_DIR": "/tmp/evil"}), \
                mock.patch.object(ssl.SSLContext, "load_verify_locations",
                                  lambda self, cafile=None, capath=None, cadata=None: loaded.append((cafile, capath))):
            context = apt.tls_context()
        paths = ssl.get_default_verify_paths()
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)
        for cafile, capath in loaded:
            self.assertNotIn("/tmp/evil", str(cafile) + str(capath))
            self.assertIn(cafile, (paths.openssl_cafile, None))
            self.assertIn(capath, (paths.openssl_capath, None))


if __name__ == "__main__":
    unittest.main()
