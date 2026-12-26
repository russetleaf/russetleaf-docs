#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for wireguard_psk.py, on sample netplan files in a temporary folder."""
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
NETPLAN = '''network:
  version: 2
  tunnels:
    rl-mgmt:
      renderer: NetworkManager
      addresses:
      - "10.10.99.2/24"
      mode: "wireguard"
      keys:
        private: "PRIVATEKEYPRIVATEKEYPRIVATEKEYPRIVATEKEYPRI="
      peers:
      - endpoint: "192.0.2.1:51820"
        keys:
          public: "ROUTERPUBLICKEYROUTERPUBLICKEYROUTERPUBLI="
        allowed-ips:
        - "10.10.0.0/24"
      networkmanager:
        uuid: "6abe9fc6-59df-4fe2-9af4-4d6587b34587"
        name: "rl-onprem-vpn"
'''
OTHER = 'network:\n  version: 2\n  ethernets:\n    eth0:\n      networkmanager:\n        name: "Wired"\n'


class Functions(unittest.TestCase):
    def test_add_puts_shared_beside_public(self):
        new = wp.add_key(NETPLAN, PSK)
        self.assertIn(f'          public: "ROUTERPUBLICKEYROUTERPUBLICKEYROUTERPUBLI="\n          shared: "{PSK}"\n', new)

    def test_add_refuses_a_bad_key_no_tunnel_two_peers_or_an_existing_key(self):
        with self.assertRaises(wp.Refused):
            wp.add_key(NETPLAN, "short")
        with self.assertRaises(wp.Refused):
            wp.add_key(OTHER, PSK)
        with self.assertRaises(wp.Refused):
            wp.add_key(NETPLAN + '          public: "SECOND"\n', PSK)
        with self.assertRaises(wp.Refused):
            wp.add_key(wp.add_key(NETPLAN, PSK), PSK)

    def test_a_key_moved_into_passthrough_is_refused_by_add_and_removed_by_remove(self):
        moved = NETPLAN + (
            '        passthrough:\n'
            f'          wireguard-peer.ROUTERPUBLICKEYROUTERPUBLICKEYROUTERPUBLI=.preshared-key: "{PSK}"\n'
            '          wireguard-peer.ROUTERPUBLICKEYROUTERPUBLICKEYROUTERPUBLI=.preshared-key-flags: "0"\n')
        with self.assertRaises(wp.Refused):
            wp.add_key(moved, PSK)
        self.assertEqual(wp.remove_key(moved), NETPLAN + '        passthrough:\n')

    def test_remove_keeps_other_passthrough_settings_and_refuses_odd_counts(self):
        keepalive = '          wireguard-peer.ROUTERPUBLICKEYROUTERPUBLICKEYROUTERPUBLI=.persistent-keepalive: "25"\n'
        flags = '          wireguard-peer.ROUTERPUBLICKEYROUTERPUBLICKEYROUTERPUBLI=.preshared-key-flags: "0"\n'
        base = NETPLAN + '        passthrough:\n' + keepalive
        self.assertIn(keepalive, wp.remove_key(wp.add_key(base, PSK)))
        with self.assertRaises(wp.Refused):
            wp.remove_key(base + flags)
        with self.assertRaises(wp.Refused):
            wp.remove_key(wp.add_key(NETPLAN, PSK) + f'          shared: "{PSK}"\n')

    def test_remove_restores_the_file_and_refuses_without_one_line(self):
        self.assertEqual(wp.remove_key(wp.add_key(NETPLAN, PSK)), NETPLAN)
        with self.assertRaises(wp.Refused):
            wp.remove_key(NETPLAN)


class Main(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.file = os.path.join(self.dir.name, "90-NM-6abe9fc6.yaml")
        self.other = os.path.join(self.dir.name, "90-NM-other.yaml")
        self.psk = os.path.join(self.dir.name, "psk")
        Path(self.file).write_text(NETPLAN)
        Path(self.other).write_text(OTHER)
        Path(self.psk).write_text(PSK + "\n")

    def tearDown(self):
        self.dir.cleanup()

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = wp.main(list(argv), netplan_dir=self.dir.name, psk_file=self.psk)
        return code, out.getvalue() + err.getvalue()

    def files(self):
        return sorted(os.listdir(self.dir.name))

    def test_add_then_remove(self):
        code, output = self.run_main("add")
        self.assertEqual(code, 0)
        self.assertNotIn(PSK, output)
        self.assertEqual(os.stat(self.file).st_mode & 0o777, 0o600)
        self.assertEqual(Path(self.other).read_text(), OTHER)
        self.assertEqual(self.run_main("remove")[0], 0)
        self.assertEqual(Path(self.file).read_text(), NETPLAN)
        self.assertEqual(self.files(), ["90-NM-6abe9fc6.yaml", "90-NM-other.yaml", "psk"])

    def test_two_files_with_the_name_are_refused(self):
        Path(self.other).write_text(NETPLAN)
        code, output = self.run_main("add")
        self.assertEqual(code, 1)
        self.assertIn("2 netplan files", output)

    def test_a_failed_write_leaves_the_file_and_no_temporary_file(self):
        with mock.patch.object(wp.os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.run_main("add")
        self.assertEqual(Path(self.file).read_text(), NETPLAN)
        self.assertEqual(self.files(), ["90-NM-6abe9fc6.yaml", "90-NM-other.yaml", "psk"])

    def test_an_existing_temporary_file_is_left_alone(self):
        other = os.path.join(self.dir.name, ".90-NM-6abe9fc6.yaml.tmp")
        Path(other).write_text("another run")
        with self.assertRaises(FileExistsError):
            self.run_main("add")
        self.assertEqual(Path(other).read_text(), "another run")

    def test_refusals_change_nothing(self):
        code, output = self.run_main("remove")
        self.assertEqual(code, 1)
        self.assertIn("nothing changed", output)
        self.assertEqual(Path(self.file).read_text(), NETPLAN)
        self.assertEqual(self.run_main("other")[0], 2)


if __name__ == "__main__":
    unittest.main()
