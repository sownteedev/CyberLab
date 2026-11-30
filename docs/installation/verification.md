# Đối chiếu bản cài với máy phát triển

Tài liệu này phân biệt những gì đã kiểm tra trên máy Arch phát triển với những
gì chỉ được kiểm tra cách ly. Không dùng nó để kết luận mọi distro đều đã được
nghiệm thu.

## Máy Arch phát triển

- Daemon `cyberlabd.service` đang hoạt động qua System D-Bus.
- `cyberlab info` có Docker runtime, authoring, machine setup, Checkwork,
  Quiz, package preparation, lưu/tiếp tục Session và import/export gói bài.
- `cyberlab draft info` có `busybox:1.37.0` và
  `cyberlab/ubuntu:24.04-1`; Ubuntu được đánh dấu workstation.
- `cyberlab gui-status` xác nhận native XWayland; Xpra được kiểm tra riêng như
  đường dự phòng.
- Người dùng có terminal native; daemon vẫn là thành phần duy nhất được phép
  thao tác Docker.
- Không dùng quyền thành viên nhóm `docker` cho tài khoản desktop.

## Kiểm tra bản cài và bộ cài

- Cấu hình cài mới sinh ra cả BusyBox và Ubuntu workstation; Ubuntu dùng recipe
  cố định, image được kiểm tra label, user, thư mục làm việc và lệnh khởi động.
- Image hợp lệ được tái sử dụng; image cùng tên nhưng khác recipe không bị ghi
  đè. Tải/build/xác minh lỗi thì không đổi chính sách daemon.
- Máy đã cài chỉ có BusyBox dùng `bash install.sh --prepare-ubuntu`. Lệnh này
  dùng khóa installer và maintenance, kiểm tra Session của tất cả tài khoản,
  giữ catalog và phục hồi cấu hình khi xác minh thất bại.
- Xpra trên Debian/Ubuntu được kiểm tra thêm GTK3, cầu nối Cairo, rencodeplus
  và Pillow; thiếu thành phần vẽ thì không báo GUI fallback là sẵn sàng.
- Wheel đã build được kiểm tra tài nguyên QML, manifest, icon và smoke probe;
  kiểm thử thật Docker trên VM sạch vẫn là bước nghiệm thu riêng.

## Hồi quy khóa bảo trì khi cập nhật

Luồng cập nhật giữ khóa bảo trì đến hết bước xác minh và ghi nhận phiên bản.
`cyberlab draft info` chỉ đọc schema và khả năng biên soạn, nên được phép chạy
trong bước này cùng với kiểm tra phiên bản, danh mục và danh sách Session.
Các thao tác sửa bài, nhập gói và khởi chạy lab vẫn bị chặn; không tháo khóa
sớm hoặc bỏ qua bước xác minh để tránh lỗi `CyberLab đang cập nhật`.

Kiểm thử cách ly cho cả cấu hình BusyBox và Ubuntu:

```bash
/usr/lib/cyberlab/venv/bin/python -B tools/tests/unit/check_maintenance.py
/usr/lib/cyberlab/venv/bin/python -B tools/tests/unit/check_private_catalog.py
/usr/lib/cyberlab/venv/bin/python -B tools/tests/unit/check_upgrade_runtime.py
```

Các bài kiểm tra dùng khóa thật và D-Bus riêng, không thay runtime hệ thống.
Chúng không thay thế nghiệm thu cập nhật có xác thực quản trị trên VM Ubuntu.

## Giới hạn nghiệm thu

### Chuẩn bị cache phần mềm trong installer (30/11/2026)

- 187 kiểm thử cách ly đạt trong các nhóm `check_package_search` (41),
  `check_install_parity` (32), `check_installer_distros` (52),
  `check_xpra_installer` (19), `check_system_update` (19),
  `check_private_runtime` (19), `check_tool_layout` (5).
- Bao phủ cache mới/cũ, thử lại có giới hạn, lỗi ghi tệp, khóa tải đồng thời,
  từ chối root/symlink, nguồn Mozilla tạm lỗi và cấu hình subprocess hạ quyền
  về UID/GID của tài khoản desktop. Lỗi hoặc timeout chỉ cảnh báo, không làm
  thất bại bước cài runtime đã xác minh.
- Wheel build thành công. Entry point `--prefetch` được chạy với Python `-I`
  từ wheel trong venv tạm, dùng danh mục fixture và dependency đã có trên máy;
  subprocess của installer đọc lại được cache riêng `0700`/`0600`. Không tải
  danh mục thật, không thay runtime hay cache của tài khoản đang sử dụng.
- Chưa nghiệm thu cài mới qua sudo trên VM sạch với mạng thật. Cần kiểm tra
  lần mở đầu Studio có kết quả tìm kiếm, quyền sở hữu cache đúng tài khoản
  `--user`, và trường hợp mất mạng vẫn hoàn tất cài đặt kèm cảnh báo.

### Luồng Xpra bổ sung (30/11/2026)

- 215 kiểm thử cách ly đạt trong các nhóm `check_xpra_installer` (19),
  `check_installer_distros` (52), `check_install_parity` (27),
  `check_private_runtime` (19), `check_desktops` (74),
  `check_system_update` (19), `check_tool_layout` (5).
- Kiểm tra trực tiếp khóa, chữ ký Release và chỉ mục từ `xpra.org` đạt cho
  `noble`/`resolute`, mỗi nền trên `amd64` và `arm64`; bộ client ghim
  `6.5.6-r0-1` có đủ bốn package. Chỉ tải vào thư mục tạm, không thêm nguồn
  vào APT của máy phát triển.
- Đã tải và kiểm tra checksum các gói common/client/GTK3 của `resolute/amd64`,
  xác nhận các điểm tích hợp `make_client`, `cook_metadata`,
  `_process_startup_complete` còn tồn tại. Đây là kiểm tra tĩnh, chưa chạy
  client Python 3.14 trong môi trường Ubuntu.
- Chưa nghiệm thu giao dịch APT và mở ứng dụng GUI của lab trên VM Ubuntu
  24.04/26.04 sạch. Cần thử cả phiên desktop, Xpra fallback, bàn phím/chuột,
  máy đã cài thiếu dependency và trường hợp từ chối nguồn/mất mạng.

### Phạm vi chung

- Máy Arch hiện tại không chứng minh bộ cài chạy được trên Kali, Fedora,
  Debian hoặc Ubuntu khác phiên bản.
- Chưa tự chạy Docker thật trên VM mới trong lượt rà soát này vì không được
  thay đổi máy thử hoặc dữ liệu thực hành của người dùng.
- Cài đặt từ GitHub chỉ được coi là bản mới sau khi các thay đổi này được push
  lên `master` và thử lại bằng lệnh bootstrap trên máy sạch.
