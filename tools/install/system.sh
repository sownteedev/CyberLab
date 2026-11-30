#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export LC_ALL=C
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONPATH PYTHONHOME LD_PRELOAD LD_LIBRARY_PATH
source "$ROOT/tools/install/packages.sh"
source "$ROOT/tools/install/docker.sh"
source "$ROOT/tools/install/transactions.sh"
source "$ROOT/tools/install/repositories.sh"
source "$ROOT/tools/install/xpra.sh"

usage() {
    cat <<'EOF'
Usage: bash install.sh [OPTIONS]

No options: review dependencies, confirm any upgrades, then install CyberLab.
  --plan           Resolve and show the package plan; no package/service changes
  --check          Check versions, native QML and Docker readiness; never start services
  --no-deps        Use existing packages; do not call a package manager
  --install-deps   Same as the default (kept for existing instructions)
  --deps-only      Install prerequisites, but not CyberLab or its service
  --update         Guarded app-only update; never changes Qt or host packages
  --prepare-ubuntu Prepare/enable the reviewed Ubuntu Lab image on an existing install
  --offline        Only with --update: administrator already stopped the legacy daemon
  --allow-dependency-upgrades  Preapprove reviewed upgrades (otherwise asked interactively)
  --enable-quickshell-repo     Opt in to the reviewed native PPA/COPR/OBS source for this distro
  --enable-xpra-repo           Allow the pinned official Xpra source when Ubuntu lacks a client
  --allow-terminal-only       Explicitly allow installation without a verified Xpra fallback
  --yes            Accept the displayed package plan (upgrades still need the flag above)
  --user NAME      Desktop account (defaults to the sudo caller)
  --help           Show this help

Prefers enabled distro repositories: pacman, apt, dnf or zypper.
Dependency upgrades require consent; removals and downgrades are always rejected.
An optional third-party Quickshell source requires --enable-quickshell-repo.
Missing Quickshell: offer a matching source with explicit consent on interactive installs.
--yes approves package transactions, never an external repository.
Full installation requires a working Xpra client; desktop connectivity is checked separately.
Missing Xpra: offer its official source on Ubuntu 24.04/26.04, with separate consent.
No AppImage, silent repository additions or whole-OS upgrades.
Ubuntu 24.04 x86_64 without Quickshell: build a pinned private GUI runtime.
It needs 5 GiB temporary space and never replaces system Qt.
Python packages are installed in a private venv, not the system Python.
EOF
}

fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
mode=install
dependencies=yes
allow_dependency_upgrades=no
assume_yes=no
enable_quickshell_repo=no
enable_xpra_repo=no
allow_terminal_only=no
desktop_user="${SUDO_USER:-$(id -un)}"
original_arguments=("$@")
mode_selected=no
deps_selected=no
offline=no
while (($#)); do
    case "$1" in
        --help|-h) usage; exit 0 ;;
        --plan|--check|--deps-only|--update|--prepare-ubuntu)
            [[ $mode_selected == no ]] || fail 'Choose only one operation.'
            mode="${1#--}"; mode_selected=yes ;;
        --no-deps|--install-deps)
            [[ $deps_selected == no ]] || fail 'Choose only one dependency option.'
            deps_selected=yes
            if [[ $1 == --no-deps ]]; then dependencies=no; else dependencies=yes; fi ;;
        --user)
            (($# >= 2)) && [[ -n $2 && $2 != -* ]] || fail '--user needs an account name.'
            desktop_user=$2; shift ;;
        --allow-dependency-upgrades) allow_dependency_upgrades=yes ;;
        --yes) assume_yes=yes ;;
        --enable-quickshell-repo) enable_quickshell_repo=yes ;;
        --enable-xpra-repo) enable_xpra_repo=yes ;;
        --allow-terminal-only) allow_terminal_only=yes ;;
        --offline) offline=yes ;;
        *) fail "Unknown option: $1 (see --help)" ;;
    esac
    shift
done
[[ $offline == no || $mode == update ]] || fail '--offline requires --update and an already stopped daemon.'
if [[ $mode == update || $mode == check || $mode == plan || $mode == prepare-ubuntu ]]; then
    [[ $deps_selected == no ]] || fail "--$mode cannot be combined with dependency options."
    dependencies=no
fi
[[ $mode != deps-only || $dependencies == yes ]] || fail '--deps-only cannot use --no-deps.'
[[ $enable_xpra_repo != yes || $allow_terminal_only != yes ]] || fail 'Choose --enable-xpra-repo or --allow-terminal-only, not both.'
if [[ $mode == update || $mode == prepare-ubuntu ]]; then
    [[ $allow_terminal_only == no ]] || fail '--allow-terminal-only applies to installation/dependency checks, not app updates.'
fi
if [[ $mode == update || $mode == check || $dependencies == no && $mode != plan ]]; then
    [[ $allow_dependency_upgrades == no && $assume_yes == no && $enable_quickshell_repo == no && $enable_xpra_repo == no ]] || fail 'Dependency approval flags require a dependency installation operation or --plan.'
fi

detect_distribution
select_gui_runtime
configure_packages
if [[ $mode == plan ]]; then
    print_package_plan
    if [[ $enable_quickshell_repo == yes || $enable_xpra_repo == yes ]]; then
        if [[ $enable_quickshell_repo == yes ]]; then enable_quickshell_repository; fi
        if [[ $enable_xpra_repo == yes ]]; then enable_xpra_repository; fi
        exit 0
    fi
    ensure_xpra_source
    collect_native_packages
    if ((${#missing_packages[@]})); then guarded_package_install; fi
    exit 0
fi
[[ $(uname -s) == Linux ]] || fail 'CyberLab requires Linux.'
[[ -d /run/systemd/system && -S /run/dbus/system_bus_socket ]] || fail 'A running systemd host and System D-Bus are required (not a chroot/container).'
[[ ! -e /run/ostree-booted && ! -d /sysroot/ostree ]] || fail 'Immutable/OSTree hosts need native packaging; this installer does not modify their base system.'
desktop_uid="$(id -u -- "$desktop_user")" || fail 'Unknown desktop account.'
[[ $desktop_uid != 0 ]] || fail 'Select the non-root desktop account using --user NAME.'
if getent group docker >/dev/null && [[ " $(id -Gn -- "$desktop_user") " == *' docker '* ]]; then
    fail 'The desktop account belongs to docker. Review that access first; CyberLab must use its daemon.'
fi

preflight_native_install

if [[ $mode != check && $EUID != 0 ]]; then
    command -v sudo >/dev/null || fail 'Run as administrator with --user YOUR_DESKTOP_USER.'
    exec sudo -- /bin/bash "$ROOT/tools/install/system.sh" "${original_arguments[@]}" --user "$desktop_user"
fi
if [[ $mode != check ]]; then
    [[ ! -L /run/cyberlab-installer.lock ]] || fail 'Unsafe installer lock path.'
    exec 9>/run/cyberlab-installer.lock
    flock -n 9 || fail 'Another CyberLab installation/update is active; wait for its result instead of running twice.'
fi
if command -v python3 >/dev/null && python3 -I -c 'import sys; sys.exit(sys.version_info < (3, 9))'; then
    python3 -B -I "$ROOT/tools/install/runtime_admin.py" --user "$desktop_user" account
fi

if [[ $mode == install ]]; then
    for target in /usr/lib/cyberlab /etc/cyberlab /var/lib/cyberlab \
        /etc/systemd/system/cyberlabd.service /etc/systemd/system/cyberlabd.service.d \
        /etc/dbus-1/system.d/org.ptit.CyberLab1.conf /usr/local/bin/cyberlab \
        /usr/local/bin/cyberlab-studio /usr/share/applications/cyberlab-studio.desktop; do
        if [[ $target == /usr/lib/cyberlab && -d $target && ! -L $target ]]; then
            if [[ $(find "$target" -mindepth 1 -maxdepth 1 -printf '%f\n') == gui-runtime ]]; then
                python3 -B -I "$ROOT/tools/install/runtime_admin.py" --user "$desktop_user" native-version
                continue
            fi
        fi
        [[ ! -e $target && ! -L $target ]] || fail "Existing installation: $target. Use --update for a healthy installation; do not overwrite a partial install."
    done
    [[ $(systemctl show cyberlabd.service --property=LoadState --value) == not-found ]] || fail 'A CyberLab service already exists.'
fi

if [[ $dependencies == yes ]]; then
    install_native_packages
fi
python="$(select_python)" || fail 'Python 3.12+ with venv/ensurepip is required; use a supported release. The installer will not replace system Python.'
printf 'Desktop account: %s (UID %s); Python: %s\n' "$desktop_user" "$desktop_uid" "$python"
admin=("$python" -I "$ROOT/tools/install/runtime_admin.py" --user "$desktop_user")
gui_checks=()
[[ $allow_terminal_only == yes ]] || gui_checks+=(--require-gui)
if [[ $mode == update || $mode == prepare-ubuntu ]]; then
    "${admin[@]}" check --backend-only
elif [[ $mode == install || $mode == deps-only ]]; then
    "${admin[@]}" check --allow-stopped-docker "${gui_checks[@]}"
else
    "${admin[@]}" check "${gui_checks[@]}"
fi
if [[ $mode == check || $mode == deps-only ]]; then
    printf '%s\n' 'DONE: prerequisites checked. No CyberLab runtime or catalog was installed/updated.'
    exit 0
fi

umask 022
stage="$(mktemp -d /var/tmp/cyberlab-app-install-XXXXXXXX)"
service_started=no
on_exit() {
    local status=$?
    rm -rf -- "$stage/wheels" "$stage/upgrade-wheelhouse"
    local artifact
    for artifact in "$stage"/*.whl; do
        [[ ! -e "$artifact" ]] || rm -f -- "$artifact"
    done
    if ((status)); then
        if [[ $service_started == yes ]]; then
            systemctl disable --now cyberlabd.service || true
        fi
        printf 'Installation incomplete. Preserve %s and installed files for review; do not blindly rerun.\n' "$stage" >&2
    fi
}
trap on_exit EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
printf 'Build artifacts and verification: %s\n' "$stage"
exec > >(tee -a "$stage/install.log") 2>&1
if [[ $mode == prepare-ubuntu ]]; then
    "${admin[@]}" prepare-ubuntu --stage "$stage" --lock-fd 9
    printf '%s\n' 'DONE: Ubuntu Lab environment verified; app, host packages and Lab data were not replaced.'
    exit 0
fi
[[ $mode != update ]] || printf '%s\n' 'CYBERLAB_UPDATE_PHASE:build'
"${admin[@]}" stage --stage "$stage"
shopt -s nullglob
wheels=("$stage"/cyberlab_engine-*-py3-none-any.whl)
((${#wheels[@]} == 1)) || fail 'Expected exactly one validated app wheel.'
wheel=${wheels[0]}

if [[ $mode == update ]]; then
    printf '%s\n' 'CYBERLAB_UPDATE_PHASE:install'
    update_options=()
    [[ $offline == no ]] || update_options+=(--offline)
    "${admin[@]}" update --stage "$stage" --wheel "$wheel" --lock-fd 9 "${update_options[@]}"
    printf '%s\n' 'DONE: guarded app update completed; host packages, Qt, catalog and config preserved.'
else
    systemctl start docker.service
    "${admin[@]}" prepare --stage "$stage"
    mkdir -p -m 755 /usr/lib/cyberlab
    "$python" -I -m venv /usr/lib/cyberlab/venv
    runtime_python=/usr/lib/cyberlab/venv/bin/python
    "$runtime_python" -I -m pip --isolated install --no-index --no-cache-dir \
        --only-binary=:all: --find-links "$stage/wheels" "$wheel"
    "$runtime_python" -I -m pip --isolated check
    install -d -m 700 /var/lib/cyberlab /var/lib/cyberlab/authoring
    install -d -m 755 /etc/cyberlab /etc/systemd/system/cyberlabd.service.d
    for directory in /etc/dbus-1/system.d /usr/local/bin /usr/share/applications; do
        [[ -d $directory ]] || install -d -m 755 "$directory"
    done
    install -m 600 "$stage/config/daemon.toml" /etc/cyberlab/daemon.toml
    install -m 644 "$stage/config/authoring.conf" /etc/systemd/system/cyberlabd.service.d/authoring.conf
    install -m 644 "$stage/config/cyberlabd.service" /etc/systemd/system/cyberlabd.service
    install -m 644 "$stage/config/org.ptit.CyberLab1.conf" /etc/dbus-1/system.d/org.ptit.CyberLab1.conf
    install -m 755 "$stage/config/cyberlab" /usr/local/bin/cyberlab
    install -m 755 "$stage/config/cyberlab-studio" /usr/local/bin/cyberlab-studio
    install -m 644 "$stage/config/cyberlab-studio.desktop" /usr/share/applications/cyberlab-studio.desktop
    "$runtime_python" -I -c 'from pathlib import Path; from cyberlabd.config import load_config; load_config(Path("/etc/cyberlab/daemon.toml"))'
    systemd-analyze verify /etc/systemd/system/cyberlabd.service
    dbus-send --system --type=method_call --print-reply --dest=org.freedesktop.DBus \
        /org/freedesktop/DBus org.freedesktop.DBus.ReloadConfig
    systemctl daemon-reload
    service_started=yes
    systemctl enable --now cyberlabd.service
    "${admin[@]}" verify --stage "$stage" --wheel "$wheel"
    service_started=no
    printf '%s\n' 'Chuẩn bị danh sách phần mềm cho lần mở Studio đầu tiên (chỉ tải metadata, không cài các gói phần mềm)...'
    if ! "${admin[@]}" package-cache --stage "$stage"; then
        printf '%s\n' 'WARNING: chưa chuẩn bị được danh sách phần mềm. Bản cài được giữ nguyên; Studio sẽ thử tải lại khi mở phần Phần mềm.'
    fi
    printf '%s\n' 'DONE: CyberLab installed with a verified Studio runtime and Ubuntu/BusyBox Lab environments. No sample Labs were added.'
    printf '%s\n' 'CHƯA XÁC MINH: cửa sổ GUI trong node. Xem kết quả kiểm tra Xpra phía trên và chạy cyberlab gui-status trong phiên desktop; Studio mở được chưa đảm bảo GUI của node hoạt động.'
fi
printf '%s\n' 'As the desktop user: cyberlab info; cyberlab-studio' \
    'Save editor work and reopen Studio yourself; no existing windows were closed.'
