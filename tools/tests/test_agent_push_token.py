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
import subprocess
import sys
import unittest
import urllib.error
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
CLIENT = "Iv23liTESTCLIENT"
REPO = "russetleaf-docs"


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


def lookup(stdout=PEM, returncode=0):
    """A stub for subprocess.run that answers like `secret-tool lookup`."""
    return mock.Mock(return_value=subprocess.CompletedProcess([], returncode, stdout, b""))


class ReadPrivateKey(unittest.TestCase):
    def test_runs_secret_tool_lookup_with_the_fixed_attributes(self):
        run = lookup()
        key = apt.read_private_key(run=run)
        self.assertEqual(key.private_numbers(), KEY.private_numbers())
        args, kwargs = run.call_args
        self.assertEqual(args[0], ["secret-tool", "lookup", "service", "russetleaf-agent-push",
                                   "kind", "private-key"])
        self.assertIs(kwargs["stdin"], subprocess.DEVNULL)
        self.assertTrue(kwargs["capture_output"])

    def test_a_missing_item_a_missing_tool_or_a_locked_keyring_is_refused(self):
        with self.assertRaisesRegex(apt.TokenError, "no keyring item"):
            apt.read_private_key(run=lookup(b"", 1))
        with self.assertRaisesRegex(apt.TokenError, "libsecret-tools"):
            apt.read_private_key(run=mock.Mock(side_effect=FileNotFoundError))
        with self.assertRaisesRegex(apt.TokenError, "locked"):
            apt.read_private_key(run=mock.Mock(side_effect=subprocess.TimeoutExpired("x", 1)))

    def test_not_a_key_or_not_rsa_is_refused_without_echoing_the_item(self):
        junk = b"not-a-key-" + secrets.token_hex(8).encode()
        with self.assertRaises(apt.TokenError) as caught:
            apt.read_private_key(run=lookup(junk))
        self.assertNotIn(junk.decode(), str(caught.exception))
        self.assertIsNone(caught.exception.__cause__)
        ec_pem = ec.generate_private_key(ec.SECP256R1()).private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
        with self.assertRaisesRegex(apt.TokenError, "not an RSA"):
            apt.read_private_key(run=lookup(ec_pem))


class BuildJwt(unittest.TestCase):
    def test_rs256_iat_60_seconds_back_exp_under_10_minutes_iss_the_client_id(self):
        header, payload, signature = apt.build_jwt(KEY, CLIENT, now=NOW).split(".")
        self.assertEqual(decode(header), {"alg": "RS256", "typ": "JWT"})
        claims = decode(payload)
        self.assertEqual(claims["iat"], NOW - 60)
        self.assertLessEqual(claims["exp"] - NOW, 600)
        self.assertGreater(claims["exp"], NOW)
        self.assertEqual(claims["iss"], CLIENT)
        KEY.public_key().verify(base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4)),
                                f"{header}.{payload}".encode(), padding.PKCS1v15(), hashes.SHA256())

    def test_an_empty_client_id_is_refused(self):
        with self.assertRaises(apt.TokenError):
            apt.build_jwt(KEY, " ", now=NOW)


class Mint(unittest.TestCase):
    def test_asks_for_one_repository_and_contents_write_with_the_jwt(self):
        github = FakeGitHub(fake_token())
        token = apt.mint(CLIENT, INSTALLATION, REPO, private_key=KEY, request=github, now=NOW)
        self.assertEqual(token.value, github.token)
        method, url, bearer, body = github.calls[0]
        self.assertEqual((method, url), ("POST",
                         f"https://api.github.com/app/installations/{INSTALLATION}/access_tokens"))
        self.assertEqual(body, {"repositories": [REPO], "permissions": {"contents": "write"}})
        self.assertEqual(decode(bearer.split(".")[1])["iss"], CLIENT)
        self.assertEqual(len(github.calls), 1)

    def test_a_repository_outside_the_five_or_a_bad_installation_id_sends_nothing(self):
        github = FakeGitHub(fake_token())
        with self.assertRaises(apt.TokenError):
            apt.mint(CLIENT, INSTALLATION, "russetleaf-onprem-jobs", private_key=KEY, request=github)
        with self.assertRaises(apt.TokenError):
            apt.mint(CLIENT, "12/../../user", REPO, private_key=KEY, request=github)
        self.assertEqual(github.calls, [])

    def test_a_refusal_names_the_status_and_message_only(self):
        github = FakeGitHub(fake_token(), mint_status=401)
        with self.assertRaisesRegex(apt.TokenError, "HTTP 401: Bad credentials") as caught:
            apt.mint(CLIENT, INSTALLATION, REPO, private_key=KEY, request=github, now=NOW)
        self.assertNotIn(github.calls[0][2], str(caught.exception))

    def test_a_wider_grant_or_another_repository_is_revoked_at_once(self):
        for github in (FakeGitHub(fake_token(), grant={"contents": "write", "workflows": "write"}),
                       FakeGitHub(fake_token(), grant={"contents": "read"}),
                       FakeGitHub(fake_token(), repos=[REPO, "russetleaf-infra"]),
                       FakeGitHub(fake_token(), repos=[])):
            with self.subTest(grant=github.grant, repos=github.repos):
                with self.assertRaisesRegex(apt.TokenError, "revoked") as caught:
                    apt.mint(CLIENT, INSTALLATION, REPO, private_key=KEY, request=github, now=NOW)
                self.assertEqual(github.calls[-1][:3],
                                 ("DELETE", "https://api.github.com/installation/token", github.token))
                self.assertNotIn(github.token, str(caught.exception))

    def test_reads_the_key_from_the_keyring_when_none_is_given(self):
        github = FakeGitHub(fake_token())
        with mock.patch.object(apt.subprocess, "run", lookup()) as run:
            apt.mint(CLIENT, INSTALLATION, REPO, request=github, now=NOW)
        run.assert_called_once()


class Revoke(unittest.TestCase):
    def test_deletes_the_installation_token_with_the_token_itself(self):
        github = FakeGitHub(fake_token())
        apt.revoke(apt.InstallationToken(github.token, REPO, None), request=github)
        self.assertEqual(github.calls, [("DELETE", "https://api.github.com/installation/token",
                                         github.token, None)])

    def test_any_answer_but_204_is_an_error(self):
        github = FakeGitHub(fake_token(), revoke_status=401)
        with self.assertRaisesRegex(apt.TokenError, "HTTP 401"):
            apt.revoke(apt.InstallationToken(github.token, REPO, None), request=github)

    def test_the_context_manager_revokes_even_when_the_work_fails(self):
        github = FakeGitHub(fake_token())
        with self.assertRaises(RuntimeError):
            with apt.installation_token(CLIENT, INSTALLATION, REPO, private_key=KEY, request=github):
                raise RuntimeError("push failed")
        self.assertEqual([call[0] for call in github.calls], ["POST", "DELETE"])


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
        github = FakeGitHub(fake_token())
        out, err = io.StringIO(), io.StringIO()
        popen = mock.Mock(side_effect=AssertionError("no process may start once a token exists"))
        opened = mock.Mock(side_effect=AssertionError("no file may be opened"))
        with mock.patch.object(apt.subprocess, "run", lookup()) as run, \
                mock.patch.object(apt.subprocess, "Popen", popen), \
                mock.patch("builtins.open", opened), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                self.assertNoLogs(level=logging.DEBUG):
            status = apt.main(["check", "--client-id", CLIENT, "--installation-id", INSTALLATION,
                               "--repository", REPO], request=github)
        self.assertEqual(status, 0)
        self.assertEqual([call[0] for call in github.calls], ["POST", "DELETE"])
        for text in (out.getvalue(), err.getvalue()):
            self.assertNotIn(github.token, text)
            self.assertNotIn(github.calls[0][2], text)  # nor the JWT
        self.assertIn("Minted a token for russetleaf-docs", out.getvalue())
        for call in run.call_args_list:
            self.assertNotIn(github.token, " ".join(map(str, call.args[0])))
        popen.assert_not_called()
        opened.assert_not_called()

    def test_a_failed_check_prints_no_token(self):
        github = FakeGitHub(fake_token(), revoke_status=500)
        err = io.StringIO()
        with mock.patch.object(apt.subprocess, "run", lookup()), contextlib.redirect_stderr(err), \
                contextlib.redirect_stdout(io.StringIO()):
            status = apt.main(["check", "--client-id", CLIENT, "--installation-id", INSTALLATION,
                               "--repository", REPO], request=github)
        self.assertEqual(status, 1)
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


if __name__ == "__main__":
    unittest.main()
