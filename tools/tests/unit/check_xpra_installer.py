"""Xpra installation fixtures; no host repositories, packages or services changed."""

from contextlib import redirect_stdout
import gzip
from hashlib import sha256
import io
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.install import runtime_admin, xpra_source


class XpraSourceChecks(unittest.TestCase):
    def test_standalone_helper_loads_in_isolated_python(self):
        result = subprocess.run([sys.executable, '-B', '-I', str(ROOT / 'tools/install/xpra_source.py'), '--help'],
                                cwd='/tmp', capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)

    def fixture(self, version=None, architecture='amd64'):
        version = version or xpra_source.VERSION
        text = '\n\n'.join(
            f'Package: {name}\nVersion: {version}\nArchitecture: {architecture}\n'
            for name in xpra_source.PACKAGES)
        data = gzip.compress(text.encode())
        release = (f'Suite: resolute\nCodename: resolute\nArchitectures: amd64 arm64\n'
                   f'SHA256:\n {sha256(data).hexdigest()} {len(data)} main/binary-amd64/Packages.gz\n')
        return release, data

    def test_exact_reviewed_client_set_is_required(self):
        release, data = self.fixture()
        self.assertEqual(xpra_source.verify_index(release, data, 'resolute', 'amd64'), xpra_source.PACKAGES)
        for version, architecture in (('7.0-r0-1', 'amd64'), (xpra_source.VERSION, 'arm64')):
            with self.subTest(version=version, architecture=architecture):
                release, data = self.fixture(version, architecture)
                with self.assertRaises(ValueError):
                    xpra_source.verify_index(release, data, 'resolute', 'amd64')

    def test_tampered_index_or_wrong_suite_is_rejected(self):
        release, data = self.fixture()
        for candidate_release, candidate_data in (
            (release, data + b'junk'),
            (release.replace('Suite: resolute', 'Suite: noble'), data),
            (release.replace('Codename: resolute', 'Codename: noble'), data),
            (release.replace(sha256(data).hexdigest(), '0' * 64), data),
        ):
            with self.subTest(release=candidate_release):
                with self.assertRaises(ValueError):
                    xpra_source.verify_index(candidate_release, candidate_data, 'resolute', 'amd64')

    def test_unreviewed_platform_is_rejected_before_network(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(xpra_source, 'fetch') as fetch:
            for suite, architecture in (('jammy', 'amd64'), ('resolute', 'i386'), ('../noble', 'arm64')):
                with self.assertRaises(ValueError):
                    xpra_source.prepare(suite, architecture, Path(directory))
            fetch.assert_not_called()

    def test_bad_key_or_signature_never_produces_source_files(self):
        for fingerprint, verify_status in (('0' * 40, 0), (xpra_source.FINGERPRINT, 1)):
            with self.subTest(fingerprint=fingerprint), tempfile.TemporaryDirectory() as directory:
                def command(arguments, **kwargs):
                    if '--show-keys' in arguments:
                        return SimpleNamespace(stdout=f'pub:::::::::\nfpr:::::::::{fingerprint}:\n', returncode=0)
                    if '--verify' in arguments and verify_status:
                        raise subprocess.CalledProcessError(1, arguments)
                    return SimpleNamespace(stdout='', returncode=0)
                with patch.object(xpra_source, 'fetch', return_value=b'fixture'), \
                     patch.object(xpra_source.subprocess, 'run', side_effect=command):
                    with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                        xpra_source.prepare('resolute', 'amd64', Path(directory))
                self.assertFalse((Path(directory) / 'xpra.sources').exists())

    def test_verified_source_pins_only_reviewed_xpra_packages(self):
        release, data = self.fixture()
        def fetch(url, limit):
            if url.endswith('Packages.gz'):
                return data
            return release.encode() if url.endswith('/Release') else b'fixture'
        def command(arguments, **kwargs):
            output = f'pub:::::::::\nfpr:::::::::{xpra_source.FINGERPRINT}:\n' if '--show-keys' in arguments else ''
            return SimpleNamespace(stdout=output, returncode=0)
        with tempfile.TemporaryDirectory() as directory, patch.object(xpra_source, 'fetch', side_effect=fetch), \
             patch.object(xpra_source.subprocess, 'run', side_effect=command) as run:
            xpra_source.prepare('resolute', 'amd64', Path(directory))
            source = (Path(directory) / 'xpra.sources').read_text()
            preferences = (Path(directory) / 'xpra.pref').read_text()
            self.assertIn('Suites: resolute', source)
            self.assertIn('Signed-By: /etc/apt/keyrings/cyberlab-xpra.asc', source)
            self.assertIn('Architectures: amd64', source)
            self.assertIn('Pin: origin xpra.org', preferences)
            self.assertIn('Pin-Priority: -1', preferences)
            self.assertIn('Pin: version ' + xpra_source.VERSION, preferences)
            self.assertTrue(any('--verify' in call.args[0] for call in run.call_args_list))


class XpraInstallerChecks(unittest.TestCase):
    def shell(self, script):
        prefix = f'''
set -euo pipefail
ROOT={shlex.quote(str(ROOT))}
source "$ROOT/tools/install/packages.sh"
source "$ROOT/tools/install/xpra.sh"
source "$ROOT/tools/install/transactions.sh"
fail() {{ printf '%s\\n' "$*" >&2; exit 1; }}
family=debian; ID=ubuntu; VERSION_CODENAME=resolute
mode=install; allow_terminal_only=no; enable_xpra_repo=no
host_packages=(); missing_packages=(); forced_packages=()
'''
        return subprocess.run(['bash', '-c', prefix + script], capture_output=True, text=True, timeout=10)

    def test_unreviewed_major_rejected_before_package_transaction(self):
        for version, expected in (('6.5.6-r0-1', 0), ('7.0-r0-1', 1)):
            with tempfile.TemporaryDirectory() as directory:
                records = Path(directory) / 'records.tsv'
                records.write_text(f'install\txpra-client\t{version}\n')
                result = self.shell(f'''
allow_dependency_upgrades=no
package_installed() {{ return 1; }}
review_package_transaction {shlex.quote(str(records))}
''')
                self.assertEqual(result.returncode, expected, result.stderr)

    def test_split_client_includes_gtk_and_codecs_without_recommends(self):
        result = self.shell('''
package_installed() { return 1; }
package_available() { [[ $1 == xpra-client ]]; }
collect_gui_package
printf '%s\\n' "${host_packages[@]}"
''')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('xpra-client-gtk3', result.stdout.splitlines())
        self.assertIn('xpra-codecs', result.stdout.splitlines())

    def test_repository_failure_removes_only_new_files(self):
        for preexisting, refresh_ok in ((False, False), (True, False), (False, True)):
            with self.subTest(preexisting=preexisting, refresh_ok=refresh_ok), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                config = root / 'apt'
                source_file = root / 'xpra-fixture.sh'
                source_file.write_text((ROOT / 'tools/install/xpra.sh').read_text().replace('/etc/apt/', str(config) + '/'))
                key = config / 'keyrings/cyberlab-xpra.asc'
                if preexisting:
                    key.parent.mkdir(parents=True)
                    key.write_text('key\n')
                result = self.shell(f'''
source "$ROOT/tools/install/repositories.sh"
source {shlex.quote(str(source_file))}
FIXTURE={shlex.quote(str(root))}
dpkg() {{ printf 'amd64'; }}
package_installed() {{ return 0; }}
guarded_package_install() {{ exit 90; }}
mktemp() {{ command mktemp -d "$FIXTURE/stage.XXXXXX"; }}
python3() {{
    local stage="${{@: -1}}"
    printf 'key\\n' > "$stage/key.asc"
    printf 'pin\\n' > "$stage/xpra.pref"
    printf 'source\\n' > "$stage/xpra.sources"
}}
refresh_native_metadata() {{ return {0 if refresh_ok else 1}; }}
apt-cache() {{ printf '  Candidate: 6.5.6-r0-1\\n'; }}
enable_xpra_repository
''')
                self.assertEqual(result.returncode == 0, refresh_ok, result.stderr)
                self.assertEqual(key.exists(), preexisting or refresh_ok)
                self.assertEqual((config / 'sources.list.d/cyberlab-xpra.sources').exists(), refresh_ok)
                self.assertEqual((config / 'preferences.d/cyberlab-xpra').exists(), refresh_ok)

    def test_existing_repository_configuration_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / 'apt'
            source_file = root / 'xpra-fixture.sh'
            source_file.write_text((ROOT / 'tools/install/xpra.sh').read_text().replace('/etc/apt/', str(config) + '/'))
            existing = config / 'sources.list.d/cyberlab-xpra.sources'
            existing.parent.mkdir(parents=True)
            existing.write_text('administrator configuration')
            result = self.shell(f'''
source "$ROOT/tools/install/repositories.sh"
source {shlex.quote(str(source_file))}
FIXTURE={shlex.quote(str(root))}
dpkg() {{ printf 'amd64'; }}
package_installed() {{ return 0; }}
mktemp() {{ command mktemp -d "$FIXTURE/stage.XXXXXX"; }}
python3() {{
    local stage="${{@: -1}}"
    for name in key.asc xpra.pref xpra.sources; do printf 'new' > "$stage/$name"; done
}}
refresh_native_metadata() {{ exit 90; }}
enable_xpra_repository
''')
            self.assertNotEqual(result.returncode, 0)
            self.assertNotEqual(result.returncode, 90)
            self.assertEqual(existing.read_text(), 'administrator configuration')
            self.assertFalse((config / 'keyrings/cyberlab-xpra.asc').exists())

    def test_native_package_needs_no_extra_repository(self):
        result = self.shell('''
package_installed() { return 1; }
package_available() { [[ $1 == xpra ]]; }
enable_xpra_repository() { exit 91; }
ensure_xpra_source
collect_gui_package
printf '%s\\n' "${host_packages[@]}"
''')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('xpra', result.stdout.splitlines())

    def test_missing_client_requires_explicit_repository_consent(self):
        result = self.shell('''
package_installed() { return 1; }; package_available() { return 1; }
assume_yes=yes
enable_xpra_repository() { exit 91; }
ensure_xpra_source
''')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotEqual(result.returncode, 91)
        self.assertIn('--enable-xpra-repo', result.stderr)

    def test_explicit_terminal_only_and_update_do_not_add_source(self):
        for setting in ('allow_terminal_only=yes', 'mode=update', 'mode=check'):
            with self.subTest(setting=setting):
                result = self.shell(setting + '''
package_installed() { return 1; }; package_available() { return 1; }
enable_xpra_repository() { exit 91; }
ensure_xpra_source
''')
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_explicit_source_flag_is_used_for_missing_client(self):
        result = self.shell('''
enable_xpra_repo=yes
package_installed() { return 1; }; package_available() { return 1; }
enable_xpra_repository() { printf 'APPROVED'; }
ensure_xpra_source
''')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('APPROVED', result.stdout)

    def test_plan_does_not_write_source_or_install_packages(self):
        result = self.shell('''
mode=plan
package_installed() { return 1; }; package_available() { return 1; }
enable_xpra_repository() { exit 91; }
ensure_xpra_source
''')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--enable-xpra-repo', result.stdout)

    def test_existing_incompatible_client_is_not_downgraded(self):
        result = self.shell('''
package_installed() { [[ $1 == xpra ]]; }; package_available() { return 1; }
package_version() { printf '7.0-r0-1'; }
enable_xpra_repo=yes
enable_xpra_repository() { exit 91; }
ensure_xpra_source
''')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotEqual(result.returncode, 91)
        self.assertIn('7.0', result.stderr)

    def test_missing_optional_client_only_allowed_by_explicit_flag(self):
        for allowed in ('yes', 'no'):
            result = self.shell(f'allow_terminal_only={allowed}\n' + '''
package_installed() { return 1; }; package_available() { return 1; }
collect_gui_package
''')
            self.assertEqual(result.returncode == 0, allowed == 'yes', result.stderr)

    def test_failed_probe_blocks_full_install_but_not_explicit_terminal_mode(self):
        for required in (True, False):
            with self.subTest(required=required), patch.object(runtime_admin, 'probe_gui_client', return_value=False), \
                 redirect_stdout(io.StringIO()):
                if required:
                    with self.assertRaisesRegex(ValueError, 'Xpra'):
                        runtime_admin.check_gui_prerequisite(SimpleNamespace(), required=True)
                else:
                    runtime_admin.check_gui_prerequisite(SimpleNamespace(), required=False)

    def test_new_install_options_do_not_leak_into_app_update(self):
        for flag in ('--enable-xpra-repo', '--allow-terminal-only'):
            result = subprocess.run(['bash', str(ROOT / 'install.sh'), '--update', flag], capture_output=True, text=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn('Unknown option', result.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
