#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Add or remove the WireGuard preshared key of rl-onprem-vpn in its netplan file.

On Ubuntu 24.04, NetworkManager keeps its profiles as netplan YAML in /etc/netplan
(`90-NM-<uuid>.yaml`), and netplan generates the profile NetworkManager reads, in
/run, from it at every boot; NetworkManager 1.46's nmcli cannot edit a WireGuard peer.
So the key goes into the netplan file, as `shared` beside the peer's `public` key
(server network setup guide, Part 4, step 8). Run as root with `python3 -I`:

  add     reads the key from /dev/shm/rl-onprem-vpn.psk (from `wg genpsk`) and adds
          `shared: "<key>"` to the connection's one peer
  remove  removes the key again (the guide's fallback): the `shared` line, and the
          passthrough lines `wireguard-peer.<public key>.preshared-key` and
          `...preshared-key-flags`, where NetworkManager moves the key if it ever rewrites
          the file (netplan 1.1.2's keyfile parser keeps unknown peer settings there)

The file is the one netplan file whose NetworkManager name is rl-onprem-vpn. Each
command refuses, changing nothing, when the file is not as expected. The file is
written through a hidden temporary file in the same folder (netplan reads only names
ending in .yaml), owned by root with mode 600, as netplan recommends (it warns otherwise). Nothing but counts
and the file's name is printed: never the key.

Usage: sudo python3 -I tools/wireguard_psk.py add|remove
"""
import glob
import os
import re
import sys

NETPLAN_DIR = "/etc/netplan"
NAME = "rl-onprem-vpn"
PSK_FILE = "/dev/shm/rl-onprem-vpn.psk"
PUBLIC = re.compile(r"^(?P<indent>[ ]+)public: .*\n", re.M)
SHARED = re.compile(r"^[ ]+shared: .*\n", re.M)
PASSTHROUGH = re.compile(r"^[ ]+\"?wireguard-peer\.[^:\n]*\.preshared-key(-flags)?\"?: .*\n", re.M)


class Refused(Exception):
    """The file is not as expected: nothing was changed."""


def find_file(netplan_dir=NETPLAN_DIR):
    """Return the one netplan file whose NetworkManager name is rl-onprem-vpn."""
    found = []
    for path in sorted(glob.glob(os.path.join(netplan_dir, "*.yaml"))):
        with open(path) as handle:
            if re.search(rf'^[ ]+name: "?{NAME}"?$', handle.read(), re.M):
                found.append(path)
    if len(found) != 1:
        raise Refused(f"{len(found)} netplan files named {NAME}, expected 1")
    return found[0]


def add_key(text, psk):
    """Return the netplan text with `shared` added beside the one peer's public key."""
    if not re.fullmatch(r"[A-Za-z0-9+/]{43}=", psk):
        raise Refused("the key is not a 44-character base64 key")
    if not re.search(r'^[ ]+mode: "?wireguard"?$', text, re.M):
        raise Refused("the file has no WireGuard tunnel")
    publics = list(PUBLIC.finditer(text))
    if len(publics) != 1:
        raise Refused(f"{len(publics)} peer public keys, expected 1")
    if SHARED.search(text) or PASSTHROUGH.search(text):
        raise Refused("the peer already has a preshared key")
    match = publics[0]
    line = f'{match.group("indent")}shared: "{psk}"\n'
    return text[:match.end()] + line + text[match.end():]


def remove_key(text):
    """Return the netplan text without the peer's preshared key, in either place."""
    new, shared = SHARED.subn("", text)
    new, passthrough = PASSTHROUGH.subn("", new)
    if (shared, passthrough) not in ((1, 0), (0, 2), (1, 2)):
        raise Refused(f"{shared} shared and {passthrough} passthrough preshared-key line(s), expected 1 or 2")
    return new


def write_file(path, text):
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


def main(argv, netplan_dir=NETPLAN_DIR, psk_file=PSK_FILE):
    if len(argv) != 1 or argv[0] not in ("add", "remove"):
        print("usage: wireguard_psk.py add|remove", file=sys.stderr)
        return 2
    try:
        path = find_file(netplan_dir)
        with open(path) as f:
            text = f.read()
        if argv[0] == "add":
            with open(psk_file) as f:
                new = add_key(text, f.read().strip())
            message = f"{path} updated: the peer's shared key added"
        else:
            new = remove_key(text)
            message = f"{path} updated: the peer's preshared key removed"
    except Refused as error:
        print(f"{error}: stopped, nothing changed", file=sys.stderr)
        return 1
    write_file(path, new)
    print(message)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
