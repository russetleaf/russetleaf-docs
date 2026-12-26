#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for wireguard_psk.py, on sample keyfiles in a temporary folder."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wireguard_psk as wp

PSK = "A" * 42 + "Q="
KEYFILE = (
    "[connection]\nid=rl-onprem-vpn\n\n[wireguard]\nprivate-key=PRIVATE\n\n"
    "[wireguard-peer.ROUTERPUBLICKEYROUTERPUBLICKEYROUTERPUBLI=]\n"
    "endpoint=192.0.2.1:51820\nallowed-ips=10.10.0.0/24;\n\n[ipv4]\nmethod=manual\n"
)


class Functions(unittest.TestCase):
    def test_add_puts_both_lines_under_the_peer(self):
        new = wp.add_key(KEYFILE, PSK)
        self.assertIn(f"PUBLI=]\npreshared-key={PSK}\npreshared-key-flags=0\nendpoint=", new)

    def test_add_refuses_a_bad_key_two_peers_or_an_existing_key(self):
        with self.assertRaises(wp.Refused):
            wp.add_key(KEYFILE, "short")
        with self.assertRaises(wp.Refused):
            wp.add_key(KEYFILE + "[wireguard-peer.OTHER=]\n", PSK)
        with self.assertRaises(wp.Refused):
            wp.add_key(wp.add_key(KEYFILE, PSK), PSK)

    def test_remove_restores_the_file_and_refuses_without_both_lines(self):
        self.assertEqual(wp.remove_key(wp.add_key(KEYFILE, PSK)), KEYFILE)
        with self.assertRaises(wp.Refused):
            wp.remove_key(KEYFILE)


class Main(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.keyfile = os.path.join(self.dir.name, "rl-onprem-vpn.nmconnection")
        self.psk = os.path.join(self.dir.name, "psk")
        Path(self.keyfile).write_text(KEYFILE)
        Path(self.psk).write_text(PSK + "\n")

    def tearDown(self):
        self.dir.cleanup()

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = wp.main(list(argv), keyfile=self.keyfile, psk_file=self.psk)
        return code, out.getvalue() + err.getvalue()

    def test_add_then_remove(self):
        code, output = self.run_main("add")
        self.assertEqual(code, 0)
        self.assertNotIn(PSK, output)
        self.assertEqual(os.stat(self.keyfile).st_mode & 0o777, 0o600)
        self.assertEqual(self.run_main("remove")[0], 0)
        self.assertEqual(Path(self.keyfile).read_text(), KEYFILE)
        self.assertEqual(sorted(os.listdir(self.dir.name)), ["psk", "rl-onprem-vpn.nmconnection"])

    def test_a_failed_write_leaves_the_keyfile_and_no_temporary_file(self):
        with mock.patch.object(wp.os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.run_main("add")
        self.assertEqual(Path(self.keyfile).read_text(), KEYFILE)
        self.assertEqual(sorted(os.listdir(self.dir.name)), ["psk", "rl-onprem-vpn.nmconnection"])

    def test_an_existing_temporary_file_is_left_alone(self):
        other = os.path.join(self.dir.name, ".rl-onprem-vpn.nmconnection.tmp")
        Path(other).write_text("another run")
        with self.assertRaises(FileExistsError):
            self.run_main("add")
        self.assertEqual(Path(other).read_text(), "another run")

    def test_refusals_change_nothing(self):
        code, output = self.run_main("remove")
        self.assertEqual(code, 1)
        self.assertIn("nothing changed", output)
        self.assertEqual(Path(self.keyfile).read_text(), KEYFILE)
        self.assertEqual(self.run_main("other")[0], 2)


if __name__ == "__main__":
    unittest.main()
