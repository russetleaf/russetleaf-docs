#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Add or remove the WireGuard preshared key of rl-onprem-vpn's NetworkManager keyfile.

NetworkManager 1.46's nmcli cannot edit a WireGuard peer, so the key goes into the
connection's keyfile (server network setup guide, Part 4, step 8). Run as root with
`python3 -I`:

  add     reads the key from /dev/shm/rl-onprem-vpn.psk (from `wg genpsk`) and adds
          `preshared-key` and `preshared-key-flags=0` (stored by NetworkManager) to the
          keyfile's one `[wireguard-peer.<public key>]` section
  remove  removes those two lines again (the guide's fallback)

Each refuses, changing nothing, when the file is not as expected. The file is written
through a hidden temporary file in the same folder (NetworkManager ignores names that
start with a dot), owned by root with mode 600, without which NetworkManager ignores
the keyfile. Nothing but counts is printed: never the key.

Usage: sudo python3 -I tools/wireguard_psk.py add|remove
"""
import os
import re
import sys

KEYFILE = "/etc/NetworkManager/system-connections/rl-onprem-vpn.nmconnection"
PSK_FILE = "/dev/shm/rl-onprem-vpn.psk"
PEER = re.compile(r"^\[wireguard-peer\.[^\]\n]+\]$", re.M)
PSK_LINES = re.compile(r"^preshared-key(-flags)?=.*\n", re.M)


class Refused(Exception):
    """The file is not as expected: nothing was changed."""


def add_key(text, psk):
    """Return the keyfile text with the preshared key added to its one peer section."""
    if not re.fullmatch(r"[A-Za-z0-9+/]{43}=", psk):
        raise Refused("the key is not a 44-character base64 key")
    peers = PEER.findall(text)
    if len(peers) != 1:
        raise Refused(f"{len(peers)} peer sections, expected 1")
    if re.search(r"^preshared-key", text, re.M):
        raise Refused("the keyfile already has a preshared-key line")
    end = text.index(peers[0]) + len(peers[0])
    return text[:end] + f"\npreshared-key={psk}\npreshared-key-flags=0" + text[end:]


def remove_key(text):
    """Return the keyfile text without its two preshared-key lines."""
    new, count = PSK_LINES.subn("", text)
    if count != 2:
        raise Refused(f"{count} preshared-key line(s), expected 2")
    return new


def write_keyfile(path, text):
    """Replace path with text through a hidden temporary file, mode 600, owned by root."""
    tmp = os.path.join(os.path.dirname(path), "." + os.path.basename(path) + ".tmp")
    created = False
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        created = True
        with os.fdopen(fd, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if os.geteuid() == 0:
            os.chown(tmp, 0, 0)
        os.replace(tmp, path)
    except BaseException:
        # Only a file this run created: an existing one may be another run's
        if created and os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main(argv, keyfile=KEYFILE, psk_file=PSK_FILE):
    if len(argv) != 1 or argv[0] not in ("add", "remove"):
        print("usage: wireguard_psk.py add|remove", file=sys.stderr)
        return 2
    with open(keyfile) as f:
        text = f.read()
    try:
        if argv[0] == "add":
            with open(psk_file) as f:
                new = add_key(text, f.read().strip())
            message = "keyfile updated: 1 peer, preshared-key and preshared-key-flags=0 added"
        else:
            new = remove_key(text)
            message = "keyfile updated: 2 lines removed"
    except Refused as error:
        print(f"{error}: stopped, nothing changed", file=sys.stderr)
        return 1
    write_keyfile(keyfile, new)
    print(message)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
