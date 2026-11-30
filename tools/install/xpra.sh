#!/usr/bin/env bash

xpra_supported_version() {
    local version=${1#*:}
    [[ $version =~ ^([0-9]+)\. ]] && ((10#${BASH_REMATCH[1]} >= 3 && 10#${BASH_REMATCH[1]} <= 6))
}

ensure_xpra_source() {
    [[ ${allow_terminal_only:-no} != yes ]] || return 0
    [[ ${mode:-install} == install || ${mode:-install} == deps-only || ${mode:-install} == plan ]] || return 0
    local package version answer
    for package in xpra xpra-client-gtk3 xpra-client; do
        if package_installed "$package"; then
            version="$(package_version "$package")" || fail "Cannot inspect $package."
            xpra_supported_version "$version" || fail "Xpra $version đã cài nhưng chưa được CyberLab hỗ trợ. Không tự hạ phiên bản; kiểm tra bản cài này hoặc chọn --allow-terminal-only."
            return
        fi
    done
    if choose_available xpra xpra-client-gtk3 xpra-client >/dev/null; then return; fi
    if [[ ${mode:-install} == plan ]]; then
        printf '%s\n' 'Thiếu Xpra: cài đầy đủ cần nguồn phù hợp. Ubuntu 24.04/26.04: xem --enable-xpra-repo; chỉ terminal: --allow-terminal-only. Chưa thay đổi nguồn.'
        return
    fi
    [[ $family == debian && ( ${ID:-} == ubuntu || -n ${UBUNTU_CODENAME:-} ) ]] || fail 'Không có Xpra trong kho đang bật. Chuẩn bị client tương thích cho distro này hoặc chọn --allow-terminal-only.'
    if [[ ${enable_xpra_repo:-no} != yes ]]; then
        [[ -t 0 ]] || fail 'Thiếu Xpra. Cần chấp thuận riêng bằng --enable-xpra-repo; --yes không cấp quyền thêm nguồn. Hoặc chọn --allow-terminal-only.'
        printf '%s\n' 'Thiếu Xpra: đề nghị nguồn chính thức https://xpra.org, client 6.5.6 được ghim phiên bản; không thêm server trên host.' \
            'Khóa ký: B4993B57323148E37977E5D873254CAD17978FAF. Không tự nâng hệ điều hành.'
        printf 'Cho phép thêm nguồn Xpra để chuẩn bị GUI dự phòng? [y/N] '
        read -r answer || fail 'Đã hủy; chưa thêm nguồn Xpra.'
        [[ $answer == y || $answer == Y || $answer == yes ]] || fail 'Đã hủy; chưa thêm nguồn Xpra. Dùng --allow-terminal-only nếu chủ động chỉ cần terminal.'
    fi
    enable_xpra_repository
}

enable_xpra_repository() (
    local suite=${UBUNTU_CODENAME:-${VERSION_CODENAME:-}} architecture stage package
    [[ $family == debian && ( ${ID:-} == ubuntu || -n ${UBUNTU_CODENAME:-} ) ]] || fail 'Nguồn Xpra này chỉ dành cho nền Ubuntu đã kiểm tra.'
    [[ $suite == noble || $suite == resolute ]] || fail 'Chỉ có cấu hình nguồn Xpra cho Ubuntu 24.04/26.04; không đoán phiên bản nền.'
    architecture="$(dpkg --print-architecture)" || fail 'Cannot identify APT architecture.'
    [[ $architecture == amd64 || $architecture == arm64 ]] || fail 'Nguồn Xpra chỉ được kiểm tra chỉ mục cho amd64/arm64.'
    printf 'Xpra source: https://xpra.org; suite=%s; architecture=%s; client=6.5.6-r0-1\n' "$suite" "$architecture"
    [[ ${mode:-install} != plan ]] || return 0
    missing_packages=()
    for package in ca-certificates gnupg; do
        package_installed "$package" || missing_packages+=("$package")
    done
    if ((${#missing_packages[@]})); then guarded_package_install; fi
    stage="$(mktemp -d /var/tmp/cyberlab-xpra-source-XXXXXXXX)"
    local -a created=()
    cleanup_xpra_source() {
        local status=$? entry destination
        if ((status)); then
            for entry in "${created[@]}"; do
                destination=${destinations[entry]}
                if [[ ! -L $destination ]] && cmp -s "$stage/${sources[entry]}" "$destination"; then
                    rm -f -- "$destination"
                fi
            done
            printf 'Xpra source setup failed; unchanged files created by this attempt removed, pre-existing/modified files preserved. Receipt: %s\n' "$stage" >&2
        fi
    }
    trap cleanup_xpra_source EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    python3 -B -I "$ROOT/tools/install/xpra_source.py" --suite "$suite" --architecture "$architecture" --stage "$stage"
    local -a sources=(key.asc xpra.pref xpra.sources)
    local -a destinations=(/etc/apt/keyrings/cyberlab-xpra.asc /etc/apt/preferences.d/cyberlab-xpra /etc/apt/sources.list.d/cyberlab-xpra.sources)
    local index destination
    for index in "${!sources[@]}"; do
        destination=${destinations[index]}
        [[ ! -L $destination && ! -L $(dirname -- "$destination") ]] || fail "Unsafe repository destination: $destination"
        if [[ -e $destination ]]; then
            cmp -s "$stage/${sources[index]}" "$destination" || fail "Existing Xpra configuration differs: $destination. Nothing was overwritten."
        fi
    done
    for index in "${!sources[@]}"; do
        destination=${destinations[index]}
        if [[ ! -e $destination ]]; then
            write_repository_file "$stage/${sources[index]}" "$destination"
            created+=("$index")
        fi
    done
    refresh_native_metadata
    for package in xpra-common xpra-client xpra-client-gtk3 xpra-codecs; do
        local candidate
        candidate="$(apt-cache policy "$package" | awk '/Candidate:/ {print $2}')"
        [[ $candidate == 6.5.6-r0-1 ]] || fail "Xpra candidate mismatch: $package=$candidate; refusing an unreviewed version or downgrade."
    done
    printf 'Verified Xpra source enabled; receipt: %s\n' "$stage"
)
