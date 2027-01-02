# This program is licensed under the terms of the GNU General Public License v3.0.
"""The filtered session bus passed into the confinement around `codex exec`.

The spec's decision 19, answered A on 2027-01-01: the session bus the `codex` adapter passes
into the bubblewrap confinement for the keyring sign-in is filtered with xdg-dbus-proxy, so a
process inside reaches the Secret Service (`org.freedesktop.secrets`) and the bus itself, and
no other service on the operator's session bus (the user's systemd manager, GNOME Shell, the
desktop portal). From the manual page of Ubuntu 24.04's package (0.1.5-1ubuntu0.3):

  - "xdg-dbus-proxy is a filtering proxy for D-Bus connections.";
  - "The default initial policy is that the the user is only allowed to TALK to the bus itself
    (org.freedesktop.DBus, or no destination specified), and TALK to its own unique ID. All
    other clients are invisible.";
  - `--talk=NAME`: "Set the TALK policy for the given name.";
  - `--fd=FD`: "Write to FD when the proxies are ready, and stop when it is closed."

filtered_bus() starts the proxy for one run with the write end of a pipe as its `--fd`, waits
for its byte (a proxy that exits or stays silent refuses the run), yields the socket to mount
in place of the real one, and afterwards closes the read end, which stops the proxy, then
waits for it and kills it if it has not stopped: no proxy outlives the run, even when the run
fails or raises.
"""
import contextlib
import os
import select
import subprocess
from pathlib import Path

SECRET_SERVICE = 'org.freedesktop.secrets'
READY_SECONDS = 10
STOP_SECONDS = 5


class ProxyError(Exception):
    """The proxy could not be started; the run is refused."""


def proxy_command(program, address, socket_path, ready_fd, talk=SECRET_SERVICE):
    """Return the xdg-dbus-proxy command line for one filtered bus."""
    return [str(program), f'--fd={ready_fd}', address, str(socket_path), '--filter',
            f'--talk={talk}']


def stop(process):
    """Wait for the proxy to stop after its pipe is closed, and kill it if it does not."""
    try:
        process.wait(timeout=STOP_SECONDS)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


@contextlib.contextmanager
def filtered_bus(program, address, folder, env, popen=subprocess.Popen,
                 ready_seconds=READY_SECONDS):
    """Start xdg-dbus-proxy filtering `address` to the Secret Service, listening in `folder`;
    yield its socket path; stop it afterwards, whatever happens."""
    socket_path = Path(folder) / 'bus'
    read_end, write_end = os.pipe()
    process = None
    try:
        try:
            process = popen(proxy_command(program, address, socket_path, write_end),
                            pass_fds=(write_end,), env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        except OSError as error:
            raise ProxyError(f'xdg-dbus-proxy could not start ({error.strerror or error})')
        os.close(write_end)
        write_end = None
        ready, _, _ = select.select([read_end], [], [], ready_seconds)
        if not ready or not os.read(read_end, 1):
            detail = ''
            if process.poll() is not None and process.stderr is not None:
                detail = process.stderr.read().decode(errors='replace').strip()[-300:]
            raise ProxyError('xdg-dbus-proxy did not become ready'
                             + (f': {detail}' if detail else f' in {ready_seconds} seconds'))
        yield socket_path
    finally:
        if write_end is not None:
            os.close(write_end)
        os.close(read_end)
        if process is not None:
            stop(process)
            if process.stderr is not None:
                process.stderr.close()
