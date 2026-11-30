"""Verify Xorg identity, including root-owned display-manager servers."""

from pathlib import Path
import stat

from .x11 import display_number
from . import xwayland

XORG_PATHS = frozenset({
    '/usr/bin/Xorg', '/usr/lib/Xorg', '/usr/lib/xorg/Xorg',
    '/usr/lib/xorg/Xorg.bin', '/usr/libexec/Xorg', '/usr/libexec/Xorg.bin',
})


def verified_server(process, peer_uid, socket_uid, display, properties, uid):
    if peer_uid not in (0, uid):
        raise ValueError('Display is not a verified local Xorg server')
    advertised = properties.get('Display')
    if advertised:
        if display_number(advertised) != display_number(display):
            raise ValueError('Display does not match the login session')
    elif not properties.get('Scope') or properties['Scope'] not in Path(f'/proc/{process}/cgroup').read_text().split('/')[-1].strip():
        raise ValueError('Xorg does not belong to this login session')
    state = xwayland.process_state(process, peer_uid)
    try:
        executable = Path(f'/proc/{process}/exe').resolve(strict=True)
    except PermissionError:
        if peer_uid != 0 or socket_uid != 0 or not advertised:
            raise ValueError('Cannot verify Xorg executable for this desktop') from None
        command = Path(f'/proc/{process}/cmdline').read_bytes().split(b'\0', 1)[0]
        executable = Path(command.decode('utf-8'))
    if str(executable) not in XORG_PATHS:
        raise ValueError('Display is not a verified local Xorg server')
    binary = executable.stat()
    if not stat.S_ISREG(binary.st_mode) or binary.st_uid != 0 or binary.st_mode & 0o022:
        raise ValueError('Untrusted Xorg executable')
    if xwayland.process_state(process, peer_uid) != state:
        raise ValueError('Xorg process changed')
    return {'process': process, 'start_time': state['start_time'], 'server': 'Xorg'}
