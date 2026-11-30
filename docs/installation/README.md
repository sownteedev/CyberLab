# Cài đặt, cập nhật và quản trị

Hướng dẫn dành cho máy Linux có desktop, systemd và System D-Bus. Trước khi
cài, đọc [nền tảng hỗ trợ](platforms.md): có adapter cho một distro không có
nghĩa mọi phiên bản của distro đó đã được nghiệm thu.

## 1. Yêu cầu

- Python từ 3.12; Quickshell native từ 0.3.1 với Qt/QML tương thích, hoặc
  runtime GUI riêng được bộ cài hỗ trợ trên nền Ubuntu 24.04 x86_64.
- Docker Engine hệ thống; không thay bằng Podman hoặc tự cấp quyền Docker cho user.
- Quyền quản trị qua terminal để cài package, dịch vụ và cấu hình hệ thống.
- Kết nối mạng khi tải source/dependency/image chưa có; dung lượng đủ cho build,
  image, bản lưu và rollback.
- Chạy Studio bằng tài khoản desktop thường, không dùng `sudo cyberlab-studio`.

Bộ cài không tự nâng hệ điều hành, thay Qt, tắt SELinux/AppArmor hoặc thêm
nguồn package ngoài sự chấp thuận. Sau khi đổi kernel, nếu thiếu module của
kernel đang chạy, cần khởi động lại theo chẩn đoán trước khi cài tiếp.

## 2. Cài mới

### Từ GitHub, không clone vào home

```bash
curl -fsSL https://raw.githubusercontent.com/sownteedev/CyberLab/master/install.sh | bash
```

Chỉ chạy script từ nguồn bạn tin cậy. Bootstrap cần `curl`, Python 3, HTTPS và
terminal cho `sudo`; adapter tiếp tục kiểm tra phiên bản Python/runtime cần thiết.
HTTPS và cố định commit không phải chữ ký độc lập của nhà phát hành.

Nếu thiếu Quickshell trong kho đang bật, bộ cài đề xuất nguồn phù hợp và hỏi
chấp thuận riêng trên terminal. Không thêm nguồn chỉ vì có `--yes`. Với APT,
kiểm tra trước nguồn có gói đúng nền/kiến trúc và phiên bản tối thiểu rồi mới
chuẩn bị khóa ký; APT vẫn xác minh chữ ký và dependency khi cài thật.
Ubuntu 24.04/Mint 22.x x86_64 thiếu runtime native sẽ dùng Qt/Quickshell riêng,
không thêm PPA rỗng. Xem [phạm vi và bằng chứng](platforms.md).

Lệnh lấy bản đã có trên `master`, **không lấy thay đổi local chưa push**. Kết quả
thử từ checkout không thay thế phép thử chính lệnh curl trên máy sạch.

### Danh sách phần mềm cho lần mở đầu

Sau khi xác minh bản cài mới, installer tải trước danh mục tên và mô tả gói
Ubuntu để Studio có thể tìm phần mềm ngay khi mở. Đây chỉ là metadata; không
tải hoặc cài sẵn toàn bộ Wireshark, Firefox hay các ứng dụng trong danh mục.

Bước này chạy bằng tài khoản desktop đã chọn (người gọi `sudo` hoặc `--user`),
không tải dữ liệu bằng root. Cache được lưu riêng tại
`~/.cache/cyberlab/package-search/` của tài khoản đó, thư mục `0700`, tệp `0600`.
Installer dùng vị trí cache mặc định này; nếu phiên desktop tự đặt
`XDG_CACHE_HOME` sang nơi khác, Studio dùng vị trí riêng đó và có thể cần tải lại.
Tài khoản Unix khác trên cùng máy cũng có cache riêng, không tự được cấp cache
của người cài.

- Cache hợp lệ đã có được giữ nguyên, kể cả khi cần làm mới. Studio tiếp tục
  tìm trong cache cũ trong lúc tải bản mới ở nền theo thời hạn cache 6 giờ.
- Khi chưa có cache, installer thử tải tối đa hai lần; toàn bộ tiến trình bị
  giới hạn 420 giây. Thời gian này là giới hạn, không phải thời gian chờ cố định.
- Lỗi tải hoặc ghi cache chỉ tạo cảnh báo; bản cài đã xác minh vẫn được giữ.
  Mở phần **Phần mềm** và chọn **Thử lại** nếu Studio báo tải thất bại.
- `--plan`, `--check`, `--deps-only`, `--prepare-ubuntu` và cập nhật thông thường
  không chạy bước này. `cyberlab update` và `install.sh --update` giữ cache cũ.

### Từ checkout phát triển

```bash
bash install.sh --plan
bash install.sh
cyberlab info
cyberlab-studio
```

Nếu chạy từ root shell, chỉ định tài khoản desktop bằng `--user NAME`.
Nếu kho đang bật thiếu Quickshell, xem và chấp thuận nguồn được hỗ trợ:

```bash
bash install.sh --plan --enable-quickshell-repo
bash install.sh --enable-quickshell-repo
```

Qua link, truyền cờ bằng `bash -s -- --enable-quickshell-repo`. Cờ này chấp
thuận nguồn bên thứ ba; `--yes` riêng lẻ không cấp quyền thêm nguồn. Khóa ký
được kiểm tra fingerprint; không ghi đè file nguồn có nội dung khác.
Ubuntu 24.04/Mint 22.x x86_64 không cần cờ này khi dùng runtime riêng.

### Runtime GUI riêng

Khi cần fallback trên nền Ubuntu 24.04 x86_64, installer tải Qt **6.10.3**
dựng sẵn và build Quickshell **0.3.2** không đặc quyền, sau đó cài cặp này
vào `/usr/lib/cyberlab/gui-runtime/`. Không build Qt, không thay Qt hệ thống,
không thêm biến môi trường toàn máy. Máy đã có Quickshell native tiếp tục
dùng đường native; máy đã cài runtime riêng tiếp tục dùng đúng cặp đó.

- Chuẩn bị tối thiểu **5 GiB trống trong `/var/tmp`** và **1 GiB tại `/usr/lib`**;
  lần đầu cần thời gian tải dependency và biên dịch Quickshell với hai worker.
- URL, phiên bản, kích thước và SHA-256 cố định trong
  [manifest](../../tools/install/gui-runtime.json). Không tải Qt mới nhất tùy ý.
- Source/SDK/build tạm được dọn; bản cài giữ runtime, manifest, license và SBOM,
  không giữ repo phát triển hoặc SDK trong home.
- Runtime riêng được kiểm tra Qt/QML và dependency plugin X11/Wayland. Probe
  không thay thế nghiệm thu desktop/GPU thật trên từng máy.
- `--update` cập nhật CyberLab, **giữ nguyên runtime GUI đã cài**; không âm thầm
  nâng Qt hoặc đổi nhà cung cấp GUI. Đổi cặp Qt/Quickshell cần đợt triển khai
  có kiểm thử riêng, không chỉnh manifest bằng tay để bỏ qua tương thích.

`--deps-only` có thể chuẩn bị runtime riêng trước khi cài mới; không dùng nó
để đổi GUI provider cho một bản CyberLab đang có. Bộ cài từ chối ghi đè runtime
đã tồn tại. Nếu lần cài ứng dụng thất bại sau khi runtime riêng đã chuẩn bị
xong, chỉ tiếp tục cài mới khi không có dấu vết cài dở nào khác.

### Các chế độ cần phân biệt

Cài mới chuẩn bị cả **Ubuntu 24.04 (sudo / apt)** và **BusyBox** cho máy lab.
Đây là môi trường container của bài thực hành, không phụ thuộc việc máy chủ
đang chạy Ubuntu hay Arch. Image Ubuntu dùng recipe cố định của CyberLab,
tài khoản `student` UID/GID 2000; quyền sudo chỉ ở trong container. Không sao
chép image phần mềm, bài hoặc cấu hình cá nhân từ máy phát triển.

Lần đầu chuẩn bị Ubuntu cần Internet và tối thiểu **3 GiB trống** tại nơi
Docker lưu dữ liệu và vùng tạm. Bộ cài giữ nguyên image hợp lệ đã có, không
ghi đè image không khớp recipe đã duyệt. Nếu tải/build/xác minh thất bại,
bộ cài không báo thành công với một bản cài chỉ có BusyBox. Wireshark, Firefox
và các gói chọn cho từng node vẫn được chuẩn bị theo cấu hình của bài.

| Lệnh/cờ | Mục đích |
| --- | --- |
| `--plan` | Xem kế hoạch, không thay package hoặc dịch vụ |
| `--prepare-ubuntu` | Chuẩn bị/bật Ubuntu cho bản cài đã có; không cập nhật app hay package hệ điều hành |
| `--check` | Kiểm tra môi trường native/QML, không triển khai |
| `--deps-only` | Chuẩn bị dependency hệ thống, không cài dịch vụ/kho CyberLab |
| `--no-deps` | Cài ứng dụng với dependency đã được chuẩn bị |
| `--allow-dependency-upgrades` | Chấp thuận trước việc nâng dependency đã xem xét; mặc định hỏi trong terminal, không nâng toàn OS |
| `--enable-xpra-repo` | Chấp thuận nguồn Xpra chính thức khi nền Ubuntu 24.04/26.04 thiếu client; không thay bản đang cài |
| `--allow-terminal-only` | Chủ động bỏ yêu cầu Xpra fallback; không đảm bảo cửa sổ ứng dụng GUI trong bài |
| `--update` | Cập nhật ứng dụng đang cài từ checkout này |

Lệnh cài mặc định qua link cũng hỏi xác nhận nếu cần nâng dependency đã có.
Xem danh sách gói rồi nhập `y` để tiếp tục, hoặc `n`/Enter để hủy giao dịch.
Không có terminal thì bộ cài không tự đồng ý: sau khi xem `--plan`, cần cả
`--allow-dependency-upgrades --yes` cho giao dịch nâng gói không tương tác.
Trên Kali, giao dịch yêu cầu gỡ/thay thư viện do chuyển ABI vẫn bị chặn;
đây không phải trường hợp chỉ cần đồng ý nâng phiên bản.

Bản cài đầy đủ yêu cầu Xpra fallback đạt kiểm tra trước khi build/cài runtime
CyberLab. Thiếu client hoặc probe thất bại sẽ dừng, thay vì chỉ cảnh báo rồi
báo hoàn tất. `--allow-terminal-only` là lựa chọn riêng để cài Studio và thực
hành terminal mà không chuẩn bị Xpra. Lựa chọn này không tắt native display
đã dùng được, nhưng không đảm bảo GUI của node trên máy đó.
Trên Debian/Ubuntu, khi kho có Xpra, bộ cài khai báo thêm GTK3 introspection,
PyGObject, cầu nối Cairo và Pillow, kể cả khi APT không cài các gói khuyến nghị.
Bước kiểm tra chạy bằng Python hệ thống dưới tài khoản desktop. Thiếu module
hoặc thư viện không tương thích được ghi thành cảnh báo kèm nguyên nhân, thay
vì để ngoại lệ Python thoát ra và kích hoạt hộp thoại báo crash của Ubuntu.
Kết quả kiểm tra âm tính có `ready: false`; mã thoát 0 chỉ xác nhận probe đã
trả kết quả hợp lệ, không xác nhận Xpra sẵn sàng.
Nếu đồng thời không có native display dùng được thì GUI trong node không hoạt
động. Cập nhật bằng giao diện cần `pkexec` và polkit agent của phiên desktop;
bộ cài không tự lựa chọn hoặc thay agent của người dùng.

### Chuẩn bị Xpra trên Ubuntu thiếu gói

Khi kho đang bật không có client, bộ cài đề nghị nguồn chính thức `xpra.org`
và hỏi xác nhận riêng. `--yes` không thay cho chấp thuận này. Nguồn chỉ được
chuẩn bị cho nền `noble`/`resolute`, kiến trúc `amd64`/`arm64`; không lấy gói
của Ubuntu khác phiên bản, không tự dùng nguồn Ubuntu cho Kali/Debian.

- Ghim bộ `xpra-common`, `xpra-client`, `xpra-client-gtk3`, `xpra-codecs` ở
  `6.5.6-r0-1`; không cài Xpra server trên host qua nguồn này.
- Kiểm tra fingerprint khóa, chữ ký Release, checksum chỉ mục và đủ bộ gói
  đúng phiên bản/kiến trúc trước khi thêm nguồn. APT tiếp tục kiểm tra chữ ký
  và checksum khi tải/cài gói.
- Chặn các gói khác từ nguồn này bằng APT preferences, không lấy bản 7 tự động.
  Không hạ phiên bản Xpra đang cài; giao dịch nâng dependency vẫn cần xác nhận.
- Giữ nguyên file cấu hình nguồn đã có nếu nội dung khác. Nếu thiết lập nguồn
  hoặc refresh thất bại, chỉ gỡ file do lần này tạo còn nguyên nội dung; giữ log
  chẩn đoán dưới `/var/tmp/cyberlab-xpra-source-*`.

Máy đã cài CyberLab nhưng thiếu fallback có thể chuẩn bị dependency riêng,
không gỡ ứng dụng hoặc thay bài lab:

```bash
curl -fsSL https://raw.githubusercontent.com/sownteedev/CyberLab/master/install.sh \
  | bash -s -- --deps-only --enable-xpra-repo
```

Lệnh dùng bản trên GitHub, nên chỉ nhận thay đổi sau khi được push. Từ checkout
đã sửa, dùng `bash install.sh --deps-only --enable-xpra-repo`. Xem cấu hình
nguồn trước bằng `bash install.sh --plan --enable-xpra-repo` (không ghi APT).
`cyberlab update` và `install.sh --update` không thêm nguồn hoặc package OS;
các cờ nguồn/dependency mới bị từ chối trong luồng update.

Sau khi cài, chạy `cyberlab gui-status` trong terminal của phiên desktop rồi
mở ứng dụng GUI trong một bài thử riêng. Probe dependency không mở màn hình;
không dùng kết quả import thành công thay cho nghiệm thu GUI thực tế.

## 3. Vị trí cài đặt

| Thành phần | Đường dẫn mặc định trên máy mới |
| --- | --- |
| Runtime / virtualenv | `/usr/lib/cyberlab/venv/` |
| Metadata bản cài | `/usr/lib/cyberlab/installation.json` |
| CLI / launcher | `/usr/local/bin/cyberlab`, `/usr/local/bin/cyberlab-studio` |
| Menu ứng dụng | `/usr/share/applications/cyberlab-studio.desktop` |
| Cấu hình daemon | `/etc/cyberlab/daemon.toml` |
| Kho bài | `/var/lib/cyberlab/labs/` |
| Bản nháp / thực hành | `/var/lib/cyberlab/authoring/` |
| Source/build tạm, log và phục hồi | Thư mục riêng dưới `/var/tmp/` |

Kho mới khởi đầu rỗng, thư mục riêng `0700`, tệp nội bộ `0600`. Installer
không thêm bài mẫu hoặc tự chạy Session để nghiệm thu. Python/QML cần chạy
vẫn nằm trong runtime; đây không phải cách mã hóa mã nguồn ứng dụng.
Tùy chọn cá nhân, cache của giao diện và tệp chủ động xuất có thể nằm trong home.

## 4. Cập nhật đúng nguồn

| Bạn muốn lấy bản nào? | Lệnh |
| --- | --- |
| Kiểm tra bản GitHub | `cyberlab update --check` |
| Cập nhật từ `master` trên GitHub | `cyberlab update` |
| Cài những sửa đổi đang có trong checkout | `bash install.sh --update` |

Trước khi thay runtime: lưu nội dung soạn bài, đóng Studio và đưa Session của
mọi tài khoản được phép về `STOPPED`. Không dùng updater để cưỡng ép dừng bài.
Tác vụ chuẩn bị phần mềm đang chạy cũng chặn thay runtime.

Kiểm tra cập nhật so sánh quan hệ commit, không chỉ so hai SHA khác nhau. Chỉ
quảng bá bản mới khi đích đi trước bản cài. Local đi trước, nhánh phân kỳ hoặc
không xác minh được quan hệ không được coi là có bản mới. Bản cài local không
có commit đáng tin cậy hiển thị **chưa xác định**, không báo nhầm mới nhất.

Trong **Cài đặt → Cập nhật**, Studio gọi cùng luồng quản trị. Cửa sổ updater
riêng tiếp tục chạy sau khi Studio đóng đúng quy trình. Phần trăm chỉ dùng
cho tải xuống có tổng kích thước; build/cài/xác minh dùng trạng thái đang xử lý,
không tạo phần trăm tổng giả. Thành công phải khớp cả mã thoát và receipt trước
khi đề nghị khởi động lại ứng dụng. Mật khẩu hệ thống đi qua polkit, không do
Studio đọc hoặc lưu.

## 5. Giao dịch và phục hồi

```mermaid
flowchart LR
    Resolve["Chốt commit"] --> Build["Tải và build không root"]
    Build --> Guard["Khóa bảo trì + kiểm tra phiên"]
    Guard --> Backup["Sao lưu"] --> Install["Thay runtime"]
    Install --> Verify["Xác minh"]
    Verify -->|Đạt| Receipt["Ghi metadata"]
    Verify -->|Lỗi| Rollback["Phục hồi runtime và trạng thái"]
```

- Snapshot và helper thuộc cùng commit; archive bị kiểm tra đường dẫn, liên
  kết, kích thước và kiểu tệp. Build/cache tạm không đặt trong home.
- Khóa installer và maintenance lease ngăn cập nhật trùng hoặc khởi tạo phiên
  mới giữa bước kiểm tra và thay runtime.
- Cập nhật không gọi trình quản lý package OS, không sửa catalog, mật khẩu,
  allowlist image hoặc tự di chuyển dữ liệu.
- Sau thay runtime, kiểm tra dependency, daemon/CLI, danh tính catalog,
  checkpoint và biên dịch QML. Biên dịch QML không phải nghiệm thu GUI tương tác.
- Dọn source/build tạm; giữ log riêng và dữ liệu rollback cần thiết. Cơ chế mới
  chỉ quản lý backup do chính nó đánh dấu, không dọn backup cũ không liên quan.

Nếu lỗi, giữ đường dẫn backup được in ra và đọc `install.log` cùng
`journalctl -u cyberlabd`. Không thử lại liên tục, xóa database hoặc ghép venv
cũ với database mới. Mất điện, SIGKILL hoặc lỗi phục hồi có thể cần quản trị
viên xử lý. Giao dịch package OS khi cài mới không được rollback như venv.
Backup chứa dữ liệu riêng; không công khai hoặc đổi quyền để đính kèm báo lỗi.

## 6. Quản trị bản cài cũ

### Daemon chưa hỗ trợ maintenance lease

Updater từ chối thay một daemon cũ đang chạy vì chưa khóa được thao tác đồng
thời. Chỉ sau khi xác nhận không còn phiên/công việc đang chạy, quản trị viên
mới dừng daemon rồi chạy `bash install.sh --update --offline`. Chế độ này yêu
cầu daemon đã dừng, không còn container quản lý và Session lưu đều `STOPPED`;
không phải lệnh để vượt kiểm tra phiên.

### Bổ sung Ubuntu cho bản cài trước đây chỉ có BusyBox

Đóng Studio sau khi lưu nội dung và dừng mọi phiên thực hành. Từ checkout có
bản sửa này:

```bash
bash install.sh --prepare-ubuntu
```

Khi bản sửa đã có trên GitHub, có thể dùng bootstrap mà không cần clone:

```bash
curl -fsSL https://raw.githubusercontent.com/sownteedev/CyberLab/master/install.sh \
  | bash -s -- --prepare-ubuntu
```

Lệnh dùng khóa installer và khóa bảo trì chung, kiểm tra tất cả tài khoản,
chuẩn bị image trước khi đổi cấu hình, giữ catalog/UID/image khác và quyền tệp
cũ. Nếu kích hoạt không đạt, cấu hình gốc được phục hồi và daemon được khởi
động lại. Log và bản cấu hình trước khi đổi nằm trong vùng `/var/tmp` riêng;
không tự xóa bài, bản nháp hay checkpoint. Máy đã bật Ubuntu chỉ được kiểm tra,
không khởi động lại dịch vụ khi không cần. Mở lại Studio sau khi lệnh hoàn tất.

`cyberlab update` và `install.sh --update` vẫn **không** tự thay allowlist.
Không sửa cấu hình bằng tay chỉ để mục Ubuntu hiện lên khi image chưa sẵn sàng.

### Chuyển kho home vào hệ thống

Đây là thao tác riêng, không nằm trong cập nhật thông thường:

```bash
sudo /usr/bin/python3 -E tools/admin/migrate_catalog.py --uid "$(id -u)"
```

Cần daemon có `maintenance-lock-v1`, Studio đã đóng và các phiên đã dừng.
Công cụ từ chối đích có sẵn, kiểm tra hash sau sao chép, áp quyền riêng, đổi
cấu hình và kiểm chứng daemon; có rollback cấu hình nếu kích hoạt lỗi.
**Không xóa kho home cũ.** Chỉ dọn bản cũ sau nghiệm thu và quyết định riêng.

### Lỗi lưu image phần mềm khi bắt đầu bài

Sau khi cài các package của bài, CyberLab lưu môi trường thành Docker image.
Bước commit dùng kết nối riêng với timeout 600 giây; các thao tác Docker thông
thường vẫn giữ timeout 30 giây. Khi mất phản hồi, daemon kiểm tra đúng tag của
lần commit đó một lần, không gửi lại yêu cầu commit.

Nếu chưa xác định được kết quả, CyberLab giữ container tạm có tên
`cyberlab-software-commit-<tag>`, chặn build phần mềm mới và tạm ngừng dọn image
trong cùng scope. Khởi động lại daemon cũng không tự xóa container này.
Quản trị viên cần đọc log để xác định container/tag và kiểm tra tác vụ Docker
đã kết thúc trước khi quyết định giữ image hoặc dọn tài nguyên tạm. Không dùng
`docker system prune`, không xóa container thực hành hay sửa kho bài để xử lý.

Các lệnh đọc trạng thái và log:

```bash
cyberlab sessions
sudo journalctl -u cyberlabd.service -b --no-pager
sudo journalctl -u docker.service -b --no-pager
```

Log daemon ghi lỗi gốc và định danh phiên/image; giao diện hiển thị thông báo
tiếng Việt riêng cho timeout, mất phản hồi và Docker từ chối commit. Việc hủy
trong lúc commit được xử lý sau khi lời gọi trả về hoặc hết timeout; UI không
được coi đó là xác nhận Docker đã dừng ngay lập tức.

**Đọc tiếp:** [Đối chiếu cài mới với máy phát triển](verification.md) · [Nền tảng đã thử](platforms.md) ·
[Bằng chứng kiểm thử](../archive/README.md) · [Phát triển](../development/README.md).
