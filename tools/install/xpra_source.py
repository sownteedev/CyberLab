"""Verify a pinned Xpra repository before preparing scoped APT configuration."""

import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import subprocess
import urllib.request
import zlib

if __package__:
    from .quickshell_source import HttpsRedirect, decode_index, MAX_COMPRESSED
else:
    spec = spec_from_file_location('quickshell_source', Path(__file__).with_name('quickshell_source.py'))
    source = module_from_spec(spec)
    spec.loader.exec_module(source)
    HttpsRedirect, decode_index, MAX_COMPRESSED = source.HttpsRedirect, source.decode_index, source.MAX_COMPRESSED

BASE = 'https://xpra.org'
FINGERPRINT = 'B4993B57323148E37977E5D873254CAD17978FAF'
VERSION = '6.5.6-r0-1'
PACKAGES = ('xpra-common', 'xpra-client', 'xpra-client-gtk3', 'xpra-codecs')


def fetch(url, limit):
    opener = urllib.request.build_opener(HttpsRedirect())
    with opener.open(url, timeout=30) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Xpra repository download exceeds its limit')
    return data


def fields(paragraph):
    result = {}
    previous = None
    for line in paragraph.splitlines():
        if line.startswith((' ', '\t')) and previous:
            result[previous] += '\n' + line.strip()
        else:
            name, separator, value = line.partition(':')
            if not separator or name in result:
                raise ValueError('Malformed or duplicate repository field')
            result[name] = value.strip()
            previous = name
    return result


def verify_index(release, data, suite, architecture):
    metadata = fields(release)
    if metadata.get('Suite') != suite or metadata.get('Codename') != suite:
        raise ValueError('Xpra repository suite does not match this Ubuntu base')
    if architecture not in metadata.get('Architectures', '').split():
        raise ValueError('Xpra repository does not support this architecture')
    index_path = f'main/binary-{architecture}/Packages.gz'
    records = [line.split() for line in metadata.get('SHA256', '').splitlines() if line.strip()]
    matches = [record for record in records if len(record) == 3 and record[2] == index_path]
    if len(matches) != 1:
        raise ValueError('Missing or duplicate signed package index checksum')
    digest, size, _ = matches[0]
    if not re.fullmatch(r'[0-9a-f]{64}', digest) or size != str(len(data)) or sha256(data).hexdigest() != digest:
        raise ValueError('Xpra package index does not match the signed Release')
    found = set()
    for paragraph in re.split(r'\n{2,}', decode_index(data).strip()):
        package = fields(paragraph)
        name = package.get('Package')
        if name not in PACKAGES or package.get('Version') != VERSION:
            continue
        if package.get('Architecture') not in (architecture, 'all') or name in found:
            raise ValueError('Wrong architecture or duplicate pinned Xpra package')
        found.add(name)
    if found != set(PACKAGES):
        raise ValueError(f'Xpra {VERSION} client/GTK/codecs set is incomplete for this platform')
    return PACKAGES


def prepare(suite, architecture, directory):
    if suite not in ('noble', 'resolute') or architecture not in ('amd64', 'arm64'):
        raise ValueError('Only Ubuntu 24.04/26.04 bases on amd64/arm64 have a reviewed Xpra source')
    home = directory / 'gpg'
    home.mkdir(mode=0o700)
    key = directory / 'key.asc'
    key.write_bytes(fetch(BASE + '/xpra.asc', 128 * 1024))
    command = ['gpg', '--batch', '--no-options', '--homedir', str(home)]
    listing = subprocess.run([*command, '--show-keys', '--with-colons', str(key)],
                             check=True, capture_output=True, text=True, timeout=15).stdout
    primary = False
    fingerprints = []
    for line in listing.splitlines():
        record = line.split(':')
        if record[0] == 'pub':
            primary = True
        elif record[0] == 'fpr' and primary:
            fingerprints.append(record[9])
            primary = False
    if fingerprints != [FINGERPRINT]:
        raise ValueError('Xpra signing key changed; explicit review is required')
    subprocess.run([*command, '--import', str(key)], check=True, capture_output=True, timeout=15)
    release = directory / 'Release'
    signature = directory / 'Release.gpg'
    release.write_bytes(fetch(f'{BASE}/dists/{suite}/Release', 128 * 1024))
    signature.write_bytes(fetch(f'{BASE}/dists/{suite}/Release.gpg', 128 * 1024))
    subprocess.run([*command, '--verify', str(signature), str(release)],
                   check=True, capture_output=True, timeout=15)
    data = fetch(f'{BASE}/dists/{suite}/main/binary-{architecture}/Packages.gz', MAX_COMPRESSED)
    verify_index(release.read_text(), data, suite, architecture)
    (directory / 'xpra.sources').write_text(
        f'Types: deb\nURIs: {BASE}\nSuites: {suite}\nComponents: main\n'
        f'Architectures: {architecture}\nSigned-By: /etc/apt/keyrings/cyberlab-xpra.asc\n')
    (directory / 'xpra.pref').write_text(
        f'Package: {" ".join(PACKAGES)}\nPin: version {VERSION}\nPin-Priority: 600\n\n'
        'Package: *\nPin: origin xpra.org\nPin-Priority: -1\n')
    print(f'PASS: signed Xpra {VERSION} client set for {suite}/{architecture}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--suite', required=True)
    parser.add_argument('--architecture', required=True)
    parser.add_argument('--stage', type=Path, required=True)
    options = parser.parse_args()
    try:
        prepare(options.suite, options.architecture, options.stage)
    except (OSError, EOFError, ValueError, zlib.error, subprocess.SubprocessError) as error:
        parser.exit(1, f'Cannot prepare Xpra repository: {error}\n')


if __name__ == '__main__':
    main()
