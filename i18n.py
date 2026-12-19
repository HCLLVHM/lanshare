"""中 / 英 / 越 三语。

两种用法：
* ``t("gui.btn.start")``：带 key 的界面文字（桌面端用）；
* ``tr("分享链接已创建")``：按中文原文查翻译（网页端和服务端错误消息用，
  模板不用逐个改，渲染时整页替换即可）。

未收录的短语原样返回中文，保证任何情况下界面都不会变成空白。
"""
import re

LANGS = {"zh": "中文", "en": "English", "vi": "Tiếng Việt"}
DEFAULT_LANG = "zh"

# key: (zh, en, vi)
CATALOG = {
    "全部记录": ("全部记录", "All records", "Tất cả bản ghi"),
    "只看文件操作": ("只看文件操作", "File changes only", "Chỉ thay đổi tệp"),

    # ---- 通用 ----
    "common.close": ("关闭", "Close", "Đóng"),
    "common.cancel": ("取消", "Cancel", "Hủy"),
    "common.confirm": ("确定", "OK", "Đồng ý"),
    "common.save": ("保存", "Save", "Lưu"),
    "common.delete": ("删除", "Delete", "Xóa"),
    "common.refresh": ("刷新", "Refresh", "Làm mới"),
    "common.clear": ("清空", "Clear", "Xóa hết"),
    "common.copy": ("复制", "Copy", "Sao chép"),
    "common.copied": ("已复制", "Copied", "Đã sao chép"),
    "common.add": ("添加", "Add", "Thêm"),
    "common.open": ("打开", "Open", "Mở"),
    "common.restore": ("恢复", "Restore", "Khôi phục"),
    "common.search": ("搜索…", "Search…", "Tìm kiếm…"),
    "common.loading": ("加载中…", "Loading…", "Đang tải…"),
    "common.upload": ("上传", "Upload", "Tải lên"),
    "common.download": ("下载", "Download", "Tải xuống"),
    "common.items": ("项", "items", "mục"),
    # ---- 桌面端 ----
    "gui.subtitle": ("局域网共享 · 拖进去就能传",
                     "LAN sharing · drop to send",
                     "Chia sẻ LAN · thả tệp để gửi"),
    "gui.theme.light": ("浅色", "Light", "Sáng"),
    "gui.theme.dark": ("深色", "Dark", "Tối"),
    "gui.status.stopped": ("服务已停止", "Service stopped", "Đã dừng dịch vụ"),
    "gui.status.running": ("运行中", "Running", "Đang chạy"),
    "gui.port": ("端口", "Port", "Cổng"),
    "gui.url.placeholder": ("启动后这里显示访问地址",
                            "Address appears after start",
                            "Địa chỉ sẽ hiện sau khi khởi động"),
    "gui.btn.start": ("启动服务", "Start", "Khởi động"),
    "gui.btn.stop": ("停止服务", "Stop", "Dừng"),
    "gui.btn.open": ("浏览器打开", "Open browser", "Mở trình duyệt"),
    "gui.btn.qr": ("二维码", "QR code", "Mã QR"),
    "gui.alias.ok": ("IP {ip} · 别名可用",
                     "IP {ip} · alias works", "IP {ip} · bí danh dùng được"),
    "gui.alias.no_resolve": ("本机解析不了 .local，打开/复制将用 IP",
                             ".local can't resolve here; open/copy will use IP",
                             "Máy này không phân giải .local; sẽ dùng IP"),
    "gui.mounts.title": ("共享位置", "Shared locations", "Vị trí chia sẻ"),
    "gui.mounts.add": ("+ 添加", "+ Add", "+ Thêm"),
    "gui.mounts.remove": ("移除", "Remove", "Gỡ bỏ"),
    "gui.mode.rw": ("读写", "Read/write", "Đọc/ghi"),
    "gui.mode.ro": ("只读", "Read only", "Chỉ đọc"),
    "gui.mode.drop": ("投递箱", "Drop box", "Hộp nhận tệp"),
    "gui.settings.title": ("运行设置", "Settings", "Cài đặt"),
    "gui.settings.save": ("保存", "Save", "Lưu"),
    "gui.field.port": ("端口", "Port", "Cổng"),
    "gui.field.max_mb": ("单文件上限 MB", "Max file MB", "Tệp tối đa MB"),
    "gui.field.rate": ("限速 MB/s（0 不限）", "Rate MB/s (0 = unlimited)",
                       "Giới hạn MB/s (0 = không)"),
    "gui.field.conns": ("每 IP 连接数", "Conn/IP", "Kết nối/IP"),
    "gui.toggle.readonly": ("只读模式", "Read-only", "Chế độ chỉ đọc"),
    "gui.toggle.hidden": ("显示隐藏文件", "Show hidden", "Hiện tệp ẩn"),
    "gui.toggle.thumbs": ("图片缩略图", "Thumbnails", "Ảnh thu nhỏ"),
    "gui.toggle.fulltext": ("全文搜索", "Full-text search", "Tìm toàn văn"),
    "gui.toggle.mdns": ("mDNS 域名", "mDNS name", "Tên mDNS"),
    "gui.toggle.audit": ("审计日志", "Audit log", "Nhật ký"),
    "gui.toggle.autostart": ("开机自启", "Start on boot", "Tự chạy khi khởi động"),
    "gui.toggle.autostart_service": ("启动即开服务", "Start service on launch",
                                     "Tự khởi động dịch vụ"),
    "gui.metric.upload": ("上传", "Uploads", "Tải lên"),
    "gui.metric.download": ("下载", "Downloads", "Tải xuống"),
    "gui.metric.active": ("活跃", "Active", "Đang hoạt động"),
    "gui.metric.bytes": ("流量", "Traffic", "Lưu lượng"),
    "gui.tab.log": ("日志", "Log", "Nhật ký"),
    "gui.tab.members": ("成员", "Members", "Thành viên"),
    "gui.tab.audit": ("审计", "Audit", "Kiểm toán"),
    "gui.tab.shares": ("分享", "Shares", "Chia sẻ"),
    "gui.log.recent": ("最近 800 行", "Last 800 lines", "800 dòng gần nhất"),
    "gui.log.hint": ("启动服务后，这里会实时显示访问日志。",
                     "Access log appears here after the service starts.",
                     "Nhật ký truy cập sẽ hiện ở đây sau khi khởi động."),
    "gui.members.form": ("添加用户", "Add user", "Thêm người dùng"),
    "gui.members.username": ("用户名", "Username", "Tên đăng nhập"),
    "gui.members.password": ("密码（≥ 6 位）", "Password (≥ 6)", "Mật khẩu (≥ 6)"),
    "gui.members.change_pwd": ("改密", "Password", "Đổi mật khẩu"),
    "gui.audit.recent": ("最近 300 条", "Last 300 entries", "300 mục gần nhất"),
    "gui.shares.recent": ("活跃的临时链接", "Active links", "Liên kết đang dùng"),
    "gui.reset.title": ("为 {name} 设置新密码", "Set a new password for {name}",
                        "Đặt mật khẩu mới cho {name}"),
    "gui.reset.new": ("新密码（至少 6 位）", "New password (≥ 6)",
                      "Mật khẩu mới (≥ 6)"),
    "gui.reset.repeat": ("再输一次", "Repeat", "Nhập lại"),
    "gui.error.bad_pwd": ("密码至少 6 位", "Password must be at least 6 chars",
                          "Mật khẩu phải từ 6 ký tự"),
    "gui.error.pwd_mismatch": ("两次输入不一致", "Passwords do not match",
                               "Mật khẩu không khớp"),
    "gui.toast.copied": ("已复制访问地址 {url}", "Address copied: {url}",
                         "Đã sao chép địa chỉ {url}"),
    "gui.check.title": ("启动自检", "Startup check", "Kiểm tra khởi động"),
    "gui.alias.available": ("别名可用", "Alias works", "Bí danh dùng được"),
    "gui.tabs.log_hint": ("服务日志 · 自动滚动", "Service log · auto-scroll",
                          "Nhật ký · tự cuộn"),
    "gui.members.count_word": ("账号", "accounts", "tài khoản"),
    "gui.members.hint2": ("可重置密码", "password resettable",
                          "có thể đặt lại mật khẩu"),
    "gui.audit.recent_word": ("最近", "latest", "gần nhất"),
    "gui.audit.records": ("条记录", "entries", "bản ghi"),
    "gui.shares.links": ("条临时链接", "temporary links", "liên kết tạm"),
    "gui.users.empty": ("暂无用户", "No users", "Chưa có người dùng"),
    "gui.shares.empty": ("暂无分享", "No shares", "Chưa có chia sẻ"),
    "gui.qr.title": ("扫码访问", "Scan to open", "Quét để mở"),
    "gui.qr.hint": ("手机相机扫码，同一 WiFi 下即可打开",
                    "Scan with your phone camera on the same Wi-Fi",
                    "Quét bằng camera, cùng Wi-Fi"),
    "gui.log.empty": ("启动服务后，这里会实时显示访问日志。",
                      "Access log appears here after the service starts.",
                      "Nhật ký truy cập sẽ hiện sau khi khởi động."),

    # ---- 网页：公共/登录 ----
    "web.login.title": ("登录", "Sign in", "Đăng nhập"),
    "web.login.subtitle": ("请输入用户名和密码", "Enter username and password",
                           "Nhập tên đăng nhập và mật khẩu"),
    "web.login.username": ("用户名", "Username", "Tên đăng nhập"),
    "web.login.password": ("密码", "Password", "Mật khẩu"),
    "web.login.remember": ("记住我（7 天）", "Remember me (7 days)",
                           "Ghi nhớ tôi (7 ngày)"),
    "web.login.submit": ("登录", "Sign in", "Đăng nhập"),
    "web.login.need": ("请输入用户名和密码", "Please enter username and password",
                       "Vui lòng nhập tên và mật khẩu"),
    "web.login.fail": ("用户名或密码错误", "Wrong username or password",
                       "Sai tên đăng nhập hoặc mật khẩu"),
    "web.setup.title": ("首次使用", "First run", "Lần đầu sử dụng"),
    "web.setup.subtitle": ("请创建管理员账号", "Create the admin account",
                           "Tạo tài khoản quản trị"),
    "web.setup.confirm": ("确认密码", "Confirm password", "Nhập lại mật khẩu"),
    "web.setup.submit": ("创建并登录", "Create and sign in", "Tạo và đăng nhập"),
    "web.setup.short": ("密码至少 6 位", "Password must be at least 6 chars",
                        "Mật khẩu phải từ 6 ký tự"),
    "web.setup.mismatch": ("两次密码不一致", "Passwords do not match",
                           "Mật khẩu không khớp"),
    "web.share.title": ("分享链接", "Shared link", "Liên kết chia sẻ"),
    "web.share.locked": ("该分享受密码保护", "This share is password protected",
                         "Liên kết này có mật khẩu"),
    "web.share.password": ("请输入访问密码", "Enter the access password",
                           "Nhập mật khẩu truy cập"),
    "web.share.open": ("访问", "Open", "Mở"),
    "web.share.wrong": ("密码错误", "Wrong password", "Sai mật khẩu"),
    "web.share.used": ("该分享的下载次数已用完",
                       "This share has reached its download limit",
                       "Liên kết đã hết lượt tải"),

    # ---- 网页：文件页 ----
    "web.mounts.title": ("共享位置", "Shared locations", "Vị trí chia sẻ"),
    "web.mounts.subtitle": ("选择一个位置进入；带「只读」的只能下载，带「投递箱」的只能上传。",
                            "Pick a location. “Read only” allows download, “Drop box” allows upload only.",
                            "Chọn một vị trí. “Chỉ đọc” chỉ tải xuống, “Hộp nhận tệp” chỉ tải lên."),
    "web.mounts.empty": ("还没有配置共享位置", "No shared locations yet",
                         "Chưa có vị trí chia sẻ"),
    "web.index.upload": ("上传文件", "Upload files", "Tải tệp lên"),
    "web.index.upload_dir": ("上传文件夹", "Upload folder", "Tải thư mục lên"),
    "web.index.new_folder": ("新建文件夹", "New folder", "Thư mục mới"),
    "web.index.refresh": ("刷新", "Refresh", "Làm mới"),
    "web.index.total": ("共 {n} 项 · {size}", "{n} items · {size}",
                        "{n} mục · {size}"),
    "web.index.empty_title": ("此目录为空", "This folder is empty",
                              "Thư mục trống"),
    "web.index.drop_hint": ("拖拽文件到上方区域即可开始上传",
                            "Drop files above to start uploading",
                            "Thả tệp lên trên để bắt đầu tải lên"),
    "web.index.dropzone": ("拖拽文件到此处，或点击选择",
                           "Drop files here, or click to choose",
                           "Thả tệp vào đây hoặc bấm để chọn"),
    "web.index.pick": ("选择文件", "Choose files", "Chọn tệp"),
    "web.index.root": ("根目录", "Root", "Thư mục gốc"),
    "web.index.name": ("名称", "Name", "Tên"),
    "web.index.size": ("大小", "Size", "Kích thước"),
    "web.index.time": ("修改时间", "Modified", "Sửa đổi"),
    "web.filter.all": ("全部", "All", "Tất cả"),
    "web.filter.folder": ("文件夹", "Folders", "Thư mục"),
    "web.filter.image": ("图片", "Images", "Ảnh"),
    "web.filter.video": ("视频", "Video", "Video"),
    "web.filter.audio": ("音频", "Audio", "Âm thanh"),
    "web.filter.doc": ("文档", "Documents", "Tài liệu"),
    "web.filter.code": ("代码", "Code", "Mã"),
    "web.filter.archive": ("压缩包", "Archives", "Tệp nén"),
    "web.list.recent": ("最近 800 行", "Last 800 lines", "800 dòng gần nhất"),
    "web.list.hint": ("启动服务后，这里会实时显示访问日志。",
                      "Access log appears here after start.",
                      "Nhật ký truy cập sẽ hiện ở đây sau khi khởi động."),
    "web.batch.selected": ("项已选", "selected", "đã chọn"),
    "web.batch.zip": ("打包下载", "Download as zip", "Tải dạng zip"),
    "web.batch.delete": ("删除", "Delete", "Xóa"),
    "web.batch.clear": ("取消", "Clear", "Bỏ chọn"),
    "web.action.preview": ("预览", "Preview", "Xem trước"),
    "web.action.share": ("分享", "Share", "Chia sẻ"),
    "web.action.rename": ("重命名", "Rename", "Đổi tên"),
    "web.action.delete": ("删除", "Delete", "Xóa"),
    "web.action.download": ("下载", "Download", "Tải xuống"),
    "web.action.open": ("打开", "Open", "Mở"),
    "web.action.zip": ("打包下载", "Download zip", "Tải zip"),
    "web.dialog.rename": ("重命名", "Rename", "Đổi tên"),
    "web.dialog.new_name": ("新名称", "New name", "Tên mới"),
    "web.dialog.new_folder": ("新建文件夹", "New folder", "Thư mục mới"),
    "web.dialog.folder_name": ("文件夹名称", "Folder name", "Tên thư mục"),
    "web.dialog.create": ("创建", "Create", "Tạo"),
    "web.dialog.share_title": ("分享文件", "Share", "Chia sẻ"),
    "web.dialog.ttl": ("有效期", "Expires", "Hiệu lực"),
    "web.dialog.ttl_1h": ("1 小时", "1 hour", "1 giờ"),
    "web.dialog.ttl_1d": ("1 天", "1 day", "1 ngày"),
    "web.dialog.ttl_7d": ("7 天", "7 days", "7 ngày"),
    "web.dialog.ttl_30d": ("30 天", "30 days", "30 ngày"),
    "web.dialog.share_pwd": ("访问密码（可选）", "Password (optional)",
                             "Mật khẩu (tùy chọn)"),
    "web.dialog.share_pwd_hint": ("留空则无密码", "Leave empty for none",
                                  "Để trống nếu không cần"),
    "web.dialog.share_max": ("下载次数上限（0 为不限）",
                             "Download limit (0 = unlimited)",
                             "Giới hạn lượt tải (0 = không)"),
    "web.dialog.create_link": ("创建链接", "Create link", "Tạo liên kết"),
    "web.dialog.qr_hint": ("手机相机扫码即可打开", "Scan with your phone camera",
                           "Quét bằng camera điện thoại"),
    "web.search.placeholder": ("搜索…", "Search…", "Tìm kiếm…"),
    "web.search.name": ("名称", "Name", "Tên"),
    "web.search.content": ("内容", "Content", "Nội dung"),
    "web.search.results": ("搜索：{q}", "Search: {q}", "Tìm: {q}"),
    "web.search.none": ("无结果", "No results", "Không có kết quả"),
    "web.search.working": ("正在搜索…", "Searching…", "Đang tìm…"),
    "web.search.enter": ("请输入关键词", "Enter a keyword", "Nhập từ khóa"),
    "web.preview.unsupported": ("不支持预览此类型", "Preview not supported",
                                "Không hỗ trợ xem trước"),
    "web.preview.download": ("下载文件", "Download file", "Tải tệp"),
    "web.toast.deleted": ("已删除 {n} 项", "Deleted {n} items", "Đã xóa {n} mục"),
    "web.toast.renamed": ("重命名成功", "Renamed", "Đã đổi tên"),
    "web.toast.created": ("创建成功", "Created", "Đã tạo"),
    "web.toast.zipping": ("打包完成", "Archive ready", "Đã đóng gói"),
    "web.toast.share_ok": ("分享链接已创建", "Share link created",
                           "Đã tạo liên kết chia sẻ"),
    "web.toast.uploading": ("上传", "Uploading", "Đang tải lên"),
    "web.drop.title": ("投递箱 · {label}", "Drop box · {label}",
                       "Hộp nhận tệp · {label}"),
    "web.drop.subtitle": ("直接把文件拖进来或点选，上传后由管理员收取；这里看不到已有文件。",
                          "Drag or pick files to upload; existing files are not visible.",
                          "Kéo hoặc chọn tệp để tải lên; không xem được tệp có sẵn."),
    "web.drop.zone": ("拖拽文件到此处", "Drop files here", "Thả tệp vào đây"),
    "web.drop.pick": ("点击选择文件", "click to choose files", "bấm để chọn tệp"),
    "web.drop.multi": ("（可多选）", "(multiple)", "(nhiều tệp)"),
    "web.drop.received": ("已收到 {n} 个文件", "Received {n} files",
                          "Đã nhận {n} tệp"),
    "web.drop.who": ("当前身份：{name}", "Signed in as {name}",
                     "Đang đăng nhập: {name}"),

    # ---- 网页：管理后台 ----
    "web.admin.title": ("管理后台", "Admin", "Quản trị"),
    "web.admin.back": ("← 返回文件", "← Back to files", "← Về tệp"),
    "web.admin.logout": ("退出", "Sign out", "Đăng xuất"),
    "web.admin.users": ("用户管理", "Users", "Người dùng"),
    "web.admin.shares": ("分享链接", "Shares", "Chia sẻ"),
    "web.admin.trash": ("回收站", "Trash", "Thùng rác"),
    "web.admin.audit": ("审计日志", "Audit log", "Nhật ký kiểm toán"),
    "web.admin.info": ("服务信息", "Service info", "Thông tin dịch vụ"),
    "web.admin.add_user": ("添加用户", "Add user", "Thêm người dùng"),
    "web.admin.role": ("角色", "Role", "Vai trò"),
    "web.admin.role_viewer": ("只读 (viewer)", "Viewer", "Chỉ đọc (viewer)"),
    "web.admin.role_admin": ("管理员 (admin)", "Admin", "Quản trị (admin)"),
    "web.admin.add": ("添加", "Add", "Thêm"),
    "web.admin.switch_role": ("切换角色", "Toggle role", "Đổi vai trò"),
    "web.admin.delete": ("删除", "Delete", "Xóa"),
    "web.admin.trash_empty": ("回收站是空的", "Trash is empty", "Thùng rác trống"),
    "web.admin.purge": ("永久删除", "Delete forever", "Xóa vĩnh viễn"),
    "web.admin.restore": ("恢复", "Restore", "Khôi phục"),
    "web.admin.empty_all": ("清空", "Empty", "Dọn sạch"),
    "web.admin.keep": ("保留 {days} 天", "Kept {days} days", "Lưu {days} ngày"),
    "web.admin.no_users": ("暂无用户", "No users", "Chưa có người dùng"),
    "web.admin.service_info": ("服务信息", "Service info", "Thông tin dịch vụ"),
    "web.admin.mounts": ("共享位置", "Locations", "Vị trí chia sẻ"),
    "web.admin.port": ("监听端口", "Port", "Cổng"),
    "web.admin.mdns": ("mDNS", "mDNS", "mDNS"),
    "web.admin.users_count": ("用户数", "Users", "Số người dùng"),
    "web.admin.shares_count": ("分享数", "Shares", "Số chia sẻ"),


    # ---- 补充：页面里残留的短语 ----
    "web.extra.sessions": ("登录会话", "Sign-in sessions", "Phiên đăng nhập"),
    "web.extra.userlist": ("用户列表", "User list", "Danh sách người dùng"),
    "web.extra.created": ("创建时间", "Created", "Ngày tạo"),
    "web.extra.actions": ("操作", "Actions", "Thao tác"),
    "web.extra.atleast6": ("至少 6 位", "At least 6 characters", "Ít nhất 6 ký tự"),
    "web.extra.export_csv": ("导出 CSV", "Export CSV", "Xuất CSV"),
    "web.extra.recent200": ("最近 200 条", "Latest 200 entries", "200 mục gần nhất"),
    "web.extra.theme": ("切换主题", "Toggle theme", "Đổi giao diện"),
    "web.extra.all_files": ("全盘文件名", "All file names", "Tên tệp toàn bộ"),
    "web.extra.select_all": ("全选", "Select all", "Chọn tất cả"),
    "web.extra.or": ("或", "or", "hoặc"),
    "web.extra.signed_as": ("当前身份：", "Signed in as ", "Đang đăng nhập: "),
    "web.extra.search": ("搜索", "Search", "Tìm kiếm"),
    "web.extra.search_dots": ("搜索…", "Search…", "Tìm kiếm…"),
    "web.extra.manage": ("管理", "Manage", "Quản lý"),
    "web.extra.admin_login": ("请使用管理员账号登录",
                              "Please sign in with an admin account",
                              "Vui lòng đăng nhập bằng tài khoản quản trị"),
    "web.extra.loading": ("加载中...", "Loading...", "Đang tải..."),
    "web.extra.info": ("服务信息", "Service info", "Thông tin dịch vụ"),

    "gui.toggle.require_login": ("需要登录", "Require sign-in",
                                 "Yêu cầu đăng nhập"),
    "web.guest": ("访客", "Guest", "Khách"),
    "gui.log.saved": ("配置已保存", "Settings saved", "Đã lưu cài đặt"),
    "gui.log.started": ("服务已启动", "Service started", "Đã khởi động dịch vụ"),


    # ---- 补充：桌面端新增/遗漏的文案 ----
    "gui.extra.change_path": ("改路径", "Change path", "Đổi đường dẫn"),
    "gui.extra.first_run": ("首次运行", "First run", "Lần chạy đầu tiên"),
    "gui.extra.choose_folder": ("要现在选择共享哪个文件夹吗？",
                                "Choose which folder to share now?",
                                "Chọn thư mục chia sẻ ngay?"),
    "gui.extra.default_is": ("默认：", "Default: ", "Mặc định: "),
    "gui.extra.use_default": ("选「否」就用默认目录，之后也能在「共享位置」里改。",
                              "Press No to use the default folder; you can "
                              "change it later under Shared locations.",
                              "Chọn Không để dùng thư mục mặc định; sau này có "
                              "thể đổi trong Vị trí chia sẻ."),
    "gui.extra.pick_folder": ("选择要共享的文件夹",
                              "Choose the folder to share",
                              "Chọn thư mục để chia sẻ"),
    "gui.extra.pick_folder_again": ("要现在重新选一个文件夹吗？",
                                    "Choose another folder now?",
                                    "Chọn thư mục khác ngay?"),
    "gui.extra.share_gone": ("默认共享目录打不开，可能被删除或所在磁盘没插。",
                             "The default shared folder cannot be opened — "
                             "it may have been deleted or the drive is unplugged.",
                             "Không mở được thư mục chia sẻ mặc định — có thể "
                             "đã bị xóa hoặc ổ đĩa chưa gắn."),
    "gui.extra.share_unavailable": ("共享位置不可用",
                                    "Shared folder unavailable",
                                    "Thư mục chia sẻ không khả dụng"),
    "gui.extra.share_unavailable_msg": (
        "默认共享目录打不开，可能被删除或所在磁盘没插。\n\n"
        "要现在重新选一个文件夹吗？",
        "The default shared folder cannot be opened — it may have been "
        "deleted or the drive is unplugged.\n\nChoose another folder now?",
        "Không mở được thư mục chia sẻ mặc định — có thể đã bị xóa hoặc ổ đĩa "
        "chưa gắn.\n\nChọn thư mục khác ngay?"),
    "gui.extra.https_cert": ("HTTPS 需要证书", "HTTPS needs a certificate",
                             "HTTPS cần chứng chỉ"),
    "gui.extra.window_title": ("LanShare · 局域网共享",
                               "LanShare · LAN sharing",
                               "LanShare · Chia sẻ LAN"),
    "gui.extra.del_share": ("删除此分享链接？", "Delete this share link?",
                            "Xóa liên kết chia sẻ này?"),
    "gui.extra.bad_alias": ("别名不合法", "Invalid alias",
                            "Bí danh không hợp lệ"),
    "gui.extra.dup_alias": ("别名重复", "Duplicate alias",
                            "Bí danh bị trùng"),
    "gui.extra.bad_param": ("参数错误", "Invalid parameter",
                            "Tham số không hợp lệ"),
    "gui.extra.url_placeholder": ("启动后显示访问地址",
                                  "Address appears after start",
                                  "Địa chỉ hiện sau khi khởi động"),
    "gui.extra.start_failed": ("启动失败", "Failed to start",
                               "Khởi động thất bại"),
    "gui.extra.failed": ("失败", "Failed", "Thất bại"),
    "gui.extra.done": ("完成", "Done", "Xong"),
    "gui.extra.open_failed": ("打开失败", "Failed to open", "Mở thất bại"),
    "gui.extra.notice": ("提示", "Notice", "Thông báo"),
    "gui.extra.rename": ("改名", "Rename", "Đổi tên"),
    "gui.extra.no_qr_lib": ("未安装 qrcode/Pillow，无法生成二维码",
                            "qrcode/Pillow not installed; cannot generate a QR code",
                            "Chưa cài qrcode/Pillow, không tạo được mã QR"),
    "gui.extra.no_mount": ("没有共享位置", "No shared folder",
                           "Chưa có thư mục chia sẻ"),
    "gui.extra.bad_user_pwd": ("用户名不能为空，密码至少 6 位",
                               "Username required; password at least 6 characters",
                               "Cần tên đăng nhập; mật khẩu ít nhất 6 ký tự"),
    "gui.extra.no_dir": ("目录不存在", "Folder not found",
                         "Không tìm thấy thư mục"),
    "gui.extra.confirm": ("确认", "Confirm", "Xác nhận"),
    "gui.extra.port_used": ("端口被占用", "Port already in use",
                            "Cổng đang được dùng"),
    "gui.extra.keep_one": ("至少要保留一个共享位置",
                           "Keep at least one shared folder",
                           "Giữ ít nhất một thư mục chia sẻ"),
    "gui.extra.dup_default": (
        "已有默认共享位置，请给这个位置起一个别名",
        "A default shared folder already exists; give this one an alias",
        "Đã có thư mục chia sẻ mặc định; hãy đặt bí danh cho thư mục này"),
    "gui.extra.dup_default_hint": (
        "只有第一个共享位置可以留空别名；其他位置必须填写唯一的别名",
        "Only the first shared folder may use an empty alias; others need a unique alias",
        "Chỉ thư mục đầu tiên được để trống bí danh; các thư mục khác cần bí danh riêng"),
    "gui.extra.need_default_mount": (
        "请先添加一个默认共享位置（别名为空）",
        "Add a default shared folder first (empty alias)",
        "Hãy thêm thư mục chia sẻ mặc định trước (bí danh trống)"),
    "gui.extra.partial_fail": ("部分失败", "Some items failed",
                               "Một phần thất bại"),
    "gui.extra.rename_user": ("重命名用户", "Rename user",
                              "Đổi tên người dùng"),
    "gui.extra.reset_pwd": ("重置密码", "Reset password",
                            "Đặt lại mật khẩu"),

    "gui.tray.open": ("打开主界面", "Show window", "Mở cửa sổ"),
    "gui.tray.browser": ("在浏览器打开", "Open in browser",
                         "Mở trong trình duyệt"),
    "gui.tray.copy": ("复制访问地址", "Copy address", "Sao chép địa chỉ"),
    "gui.tray.folder": ("打开共享目录", "Open shared folder",
                        "Mở thư mục chia sẻ"),
    "gui.tray.restart": ("重启服务", "Restart service",
                         "Khởi động lại dịch vụ"),
    "gui.tray.stop": ("停止服务", "Stop service", "Dừng dịch vụ"),
    "gui.tray.quit": ("退出", "Quit", "Thoát"),
    "gui.tray.hidden": ("已最小化到系统托盘", "Minimized to the system tray",
                        "Đã thu nhỏ xuống khay hệ thống"),
    "gui.tray.hint": ("双击托盘图标可重新打开窗口",
                      "Double-click the tray icon to reopen",
                      "Nháy đúp biểu tượng khay để mở lại"),

    "web.status.400": ("请求有误", "Bad request", "Yêu cầu không hợp lệ"),
    "web.status.401": ("需要登录", "Sign-in required", "Cần đăng nhập"),
    "web.status.403": ("没有权限", "No permission", "Không có quyền"),
    "web.status.404": ("找不到", "Not found", "Không tìm thấy"),
    "web.status.405": ("方法不允许", "Method not allowed",
                       "Phương thức không được phép"),
    "web.status.409": ("冲突", "Conflict", "Xung đột"),
    "web.status.410": ("已失效", "Gone", "Đã hết hiệu lực"),
    "web.status.413": ("内容过大", "Payload too large", "Nội dung quá lớn"),
    "web.status.416": ("范围无效", "Range not satisfiable",
                       "Phạm vi không hợp lệ"),
    "web.status.429": ("请求太频繁", "Too many requests",
                       "Quá nhiều yêu cầu"),
    "web.status.500": ("服务器内部错误", "Internal server error",
                       "Lỗi máy chủ nội bộ"),
    "web.status.503": ("暂不可用", "Temporarily unavailable",
                       "Tạm thời không khả dụng"),
    "web.status.back": ("返回根目录", "Back to root", "Về thư mục gốc"),
    "web.status.error": ("出错了", "Something went wrong", "Đã xảy ra lỗi"),

    "gui.native.00": ('(默认)', '(default)', '(mặc định)'),
    "gui.native.01": ('上传分片', 'Upload chunks', 'Phân đoạn tải lên'),
    "gui.native.02": ('个文件', 'files', 'tệp'),
    "gui.native.03": ('保存设置', 'Save settings', 'Lưu cài đặt'),
    "gui.native.04": ('修改角色', 'Change role', 'Đổi vai trò'),
    "gui.native.05": ('停止服务出错', 'Failed to stop service', 'Dừng dịch vụ thất bại'),
    "gui.native.06": ('共享位置已变更，重启服务生效', 'Shared locations changed; restart to apply', 'Đã đổi vị trí chia sẻ; khởi động lại để áp dụng'),
    "gui.native.07": ('共享位置已更新', 'Shared location updated', 'Đã cập nhật vị trí chia sẻ'),
    "gui.native.08": ('共享目录设为', 'Shared folder set to', 'Thư mục chia sẻ đặt thành'),
    "gui.native.09": ('关于', 'About', 'Giới thiệu'),
    "gui.native.10": ('创建者', 'Owner', 'Người tạo'),
    "gui.native.11": ('删除用户', 'Delete user', 'Xóa người dùng'),
    "gui.native.12": ('别名', 'Alias', 'Bí danh'),
    "gui.native.13": ('别名可用，IP 为', 'Alias available, IP', 'Bí danh khả dụng, IP'),
    "gui.native.14": ('图标缓存', 'Icon cache', 'Bộ nhớ đệm biểu tượng'),
    "gui.native.15": ('夜间时段', 'Night window', 'Khung giờ ban đêm'),
    "gui.native.16": ('夜间时段格式应为 23:00-08:00', 'Night window must be like 23:00-08:00', 'Khung giờ đêm phải như 23:00-08:00'),
    "gui.native.17": ('夜间限速 MB/s', 'Night limit MB/s', 'Giới hạn ban đêm MB/s'),
    "gui.native.18": ('密码已重置', 'Password reset', 'Đã đặt lại mật khẩu'),
    "gui.native.19": ('密码（至少 6 位）', 'Password (min 6 chars)', 'Mật khẩu (ít nhất 6 ký tự)'),
    "gui.native.20": ('局域网共享', 'LAN sharing', 'Chia sẻ LAN'),
    "gui.native.21": ('工具', 'Tools', 'Công cụ'),
    "gui.native.22": ('已停止', 'Stopped', 'Đã dừng'),
    "gui.native.23": ('已创建共享目录', 'Created shared folder', 'Đã tạo thư mục chia sẻ'),
    "gui.native.24": ('已创建管理员账号', 'Admin account created', 'Đã tạo tài khoản quản trị'),
    "gui.native.25": ('已启用拖拽上传', 'Drag-and-drop upload enabled', 'Đã bật kéo thả tải lên'),
    "gui.native.26": ('已复制访问地址', 'Address copied', 'Đã sao chép địa chỉ'),
    "gui.native.27": ('已放入', 'uploaded', 'đã thêm'),
    "gui.native.28": ('已添加共享位置', 'Shared location added', 'Đã thêm vị trí chia sẻ'),
    "gui.native.29": ('帮助', 'Help', 'Trợ giúp'),
    "gui.native.30": ('成员管理', 'Members', 'Thành viên'),
    "gui.native.31": ('打包缓存', 'Zip cache', 'Bộ đệm nén'),
    "gui.native.32": ('打开审计日志', 'Open audit log', 'Mở nhật ký kiểm toán'),
    "gui.native.33": ('打开缓存目录', 'Open cache folder', 'Mở thư mục bộ đệm'),
    "gui.native.34": ('拖拽上传不可用', 'Drag-and-drop unavailable', 'Kéo thả không khả dụng'),
    "gui.native.35": ('文件', 'File', 'Tệp'),
    "gui.native.36": ('新的用户名', 'New username', 'Tên đăng nhập mới'),
    "gui.native.37": ('显示二维码', 'Show QR code', 'Hiện mã QR'),
    "gui.native.38": ('更改位置', 'Change location', 'Đổi vị trí'),
    "gui.native.39": ('服务日志', 'Service log', 'Nhật ký dịch vụ'),
    "gui.native.40": ('服务线程退出，尝试自动重启', 'Service thread exited; restarting', 'Luồng dịch vụ đã thoát; đang khởi động lại'),
    "gui.native.41": ('本机地址', 'Local address', 'Địa chỉ máy'),
    "gui.native.42": ('概览', 'Overview', 'Tổng quan'),
    "gui.native.43": ('模式', 'Mode', 'Chế độ'),
    "gui.native.44": ('浏览…', 'Browse…', 'Duyệt…'),
    "gui.native.45": ('添加共享目录', 'Add shared folder', 'Thêm thư mục chia sẻ'),
    "gui.native.46": ('清理', 'Clean', 'Dọn'),
    "gui.native.47": ('清理缓存', 'Clean cache', 'Dọn bộ đệm'),
    "gui.native.48": ('清理缓存…', 'Clean cache…', 'Dọn bộ đệm…'),
    "gui.native.49": ('清理缓存失败', 'Failed to clean cache', 'Dọn bộ đệm thất bại'),
    "gui.native.50": ('白天限速 MB/s', 'Day limit MB/s', 'Giới hạn ban ngày MB/s'),
    "gui.native.51": ('确定全部清除吗？', 'Clear everything?', 'Xóa toàn bộ?'),
    "gui.native.52": ('移除共享位置', 'Remove shared location', 'Xóa vị trí chia sẻ'),
    "gui.native.53": ('端口范围 1-65535', 'Port must be 1-65535', 'Cổng phải trong 1-65535'),
    "gui.native.54": ('缓存已清理', 'Cache cleaned', 'Đã dọn bộ đệm'),
    "gui.native.55": ('缓存目录', 'Cache folder', 'Thư mục bộ đệm'),
    "gui.native.56": ('缓存目录已更改', 'Cache folder changed', 'Đã đổi thư mục bộ đệm'),
    "gui.native.57": ('缓存：', 'Cache:', 'Bộ đệm:'),
    "gui.native.58": ('编辑', 'Edit', 'Sửa'),
    "gui.native.59": ('编辑共享位置', 'Edit shared location', 'Sửa vị trí chia sẻ'),
    "gui.native.60": ('缩略图', 'Thumbnails', 'Hình thu nhỏ'),
    "gui.native.61": ('角色已修改', 'Role updated', 'Đã đổi vai trò'),
    "gui.native.62": ('角色（viewer/admin）', 'Role (viewer/admin)', 'Vai trò (viewer/admin)'),
    "gui.native.63": ('设置', 'Settings', 'Cài đặt'),
    "gui.native.64": ('语言', 'Language', 'Ngôn ngữ'),
    "gui.native.65": ('请先启动服务', 'Start the service first', 'Hãy khởi động dịch vụ trước'),
    "gui.native.66": ('请妥善保存，登录后可修改。', 'Keep it safe; you can change it after sign-in.', 'Hãy giữ cẩn thận; có thể đổi sau khi đăng nhập.'),
    "gui.native.67": ('请输入数字', 'Please enter a number', 'Vui lòng nhập số'),
    "gui.native.68": ('路径', 'Path', 'Đường dẫn'),
    "gui.native.69": ('过期', 'Expires', 'Hết hạn'),
    "gui.native.70": ('选择文件夹', 'Choose folder', 'Chọn thư mục'),
    "gui.native.71": ('选择缓存目录', 'Choose cache folder', 'Chọn thư mục bộ đệm'),
    "gui.native.72": ('重启服务后生效', 'Takes effect after restart', 'Có hiệu lực sau khi khởi động lại'),

    "gui.native.browser": ("打开浏览器", "Open in browser", "Mở trong trình duyệt"),

    "web.cache.title": ("缓存", "Cache", "Bộ đệm"),
    "web.cache.clean_confirm": (
        "清理上传分片、缩略图、打包缓存？正在上传的文件会失败。",
        "Clean upload chunks, thumbnails and zip cache? "
        "Uploads in progress will fail.",
        "Dọn phân đoạn tải lên, hình thu nhỏ và bộ đệm nén? "
        "Các tệp đang tải lên sẽ thất bại."),
    "web.cache.cleaned": ("已清理", "Cleaned", "Đã dọn"),
    "web.cache.clear_resume": ("清除断点记录", "Clear resume records",
                               "Xóa bản ghi tiếp tục"),
    "web.cache.resume_cleared": ("已清除断点记录", "Resume records cleared",
                                 "Đã xóa bản ghi tiếp tục"),
    "web.cache.resume_fill": ("补齐", "filling", "bổ sung"),

    "gui.chrome.00": ('别名：', 'Alias: ', 'Bí danh: '),
    "gui.chrome.01": ('IP：', 'IP: ', 'IP: '),
    "gui.chrome.02": ('复制别名', 'Copy alias', 'Sao chép bí danh'),
    "gui.chrome.03": ('复制 IP', 'Copy IP', 'Sao chép IP'),
    "gui.chrome.04": ('不可用', 'Unavailable', 'Không khả dụng'),
    "gui.chrome.05": ('已复制别名地址', 'Alias address copied', 'Đã sao chép địa chỉ bí danh'),
    "gui.chrome.06": ('已复制 IP 地址', 'IP address copied', 'Đã sao chép địa chỉ IP'),
    "gui.chrome.07": ('设置已保存，立即生效', 'Settings saved and applied', 'Đã lưu và áp dụng ngay'),
    "gui.chrome.08": ('设置已保存，正在重启服务…', 'Settings saved; restarting service…', 'Đã lưu; đang khởi động lại dịch vụ…'),

    "gui.chrome.subtitle": ("拖进去就能传", "Drag & drop to share", "Kéo thả để chia sẻ"),

    "web.security.cross_site": ("跨站请求被拒绝", "Cross-site request blocked", "Yêu cầu chéo trang bị chặn"),

    "gui.wizard.00": ('首次运行向导', 'First-run wizard', 'Trình hướng dẫn lần đầu'),
    "gui.wizard.01": ('欢迎使用 LanShare', 'Welcome to LanShare', 'Chào mừng đến với LanShare'),
    "gui.wizard.02": ('三步完成：选共享目录、定端口、建管理员。', 'Three steps: pick a folder, choose a port, create an admin.', 'Ba bước: chọn thư mục, chọn cổng, tạo quản trị viên.'),
    "gui.wizard.03": ('共享目录', 'Shared folder', 'Thư mục chia sẻ'),
    "gui.wizard.04": ('管理员用户名', 'Admin username', 'Tên quản trị viên'),
    "gui.wizard.05": ('请选择共享目录', 'Please choose a shared folder', 'Vui lòng chọn thư mục chia sẻ'),
    "gui.wizard.06": ('两次输入不一致', 'Passwords do not match', 'Mật khẩu không khớp'),
    "gui.wizard.07": ('跳过', 'Skip', 'Bỏ qua'),
    "gui.wizard.08": ('完成', 'Finish', 'Hoàn tất'),
    "gui.wizard.09": ('首次运行向导已完成', 'First-run setup finished', 'Đã hoàn tất thiết lập lần đầu'),

    "gui.group.0": ('网络与上传', 'Network & uploads', 'Mạng & tải lên'),
    "gui.group.1": ('功能开关', 'Features', 'Tính năng'),
    "gui.group.2": ('其他', 'Other', 'Khác'),

    "gui.backup.0": ('备份配置…', 'Back up…', 'Sao lưu…'),
    "gui.backup.1": ('备份配置', 'Back up configuration', 'Sao lưu cấu hình'),
    "gui.backup.2": ('备份完成', 'Backup complete', 'Đã sao lưu xong'),

    # ---- 服务端错误 ----
    "err.need_login": ("未登录", "Not signed in", "Chưa đăng nhập"),
    "err.need_admin": ("需要管理员权限", "Admin required", "Cần quyền quản trị"),
    "err.no_write": ("无写入权限", "No write permission", "Không có quyền ghi"),
    "err.readonly": ("只读模式", "Read-only mode", "Chế độ chỉ đọc"),
    "err.bad_json": ("请求体不是合法 JSON", "Invalid JSON body", "Nội dung JSON không hợp lệ"),
    "err.too_large": ("请求体过大", "Body too large", "Nội dung quá lớn"),
    "err.not_found": ("目标不存在", "Not found", "Không tìm thấy"),
    "err.bad_path": ("禁止访问该路径", "Path not allowed", "Đường dẫn bị cấm"),
    "err.upload_big": ("文件超过上限", "File too large", "Tệp quá lớn"),
    "err.upload_bad": ("上传数据不完整", "Incomplete upload", "Tải lên không đầy đủ"),
    "err.share_missing": ("分享已过期或不存在", "Share expired or missing",
                          "Liên kết hết hạn hoặc không tồn tại"),
    "err.bad_pwd": ("用户名或密码错误", "Wrong username or password",
                    "Sai tên đăng nhập hoặc mật khẩu"),
    "err.throttled": ("尝试过多，请稍后再试", "Too many attempts, try later",
                      "Thử quá nhiều, hãy đợi"),
    "err.drop_only_upload": ("投递箱只接受上传，不能浏览或下载",
                             "Drop box accepts uploads only", "Hộp nhận chỉ nhận tải lên"),
    "err.mount_ro": ("该共享位置是只读的", "This location is read-only",
                     "Vị trí này chỉ đọc"),
    "err.unknown_mount": ("未知的共享位置", "Unknown location", "Vị trí không xác định"),
}


# ---------------------------------------------------------------- 3.x 补充
# 动态文案 / 前端 JS 里拼接的短语。带空格的 key 必须与模板完全一致。
CATALOG.update({
    "ui.cancel_upload": ("已取消上传", "Upload cancelled", "Đã hủy tải lên"),
    "ui.deleted_n": ("已删除 ", "Deleted ", "Đã xóa "),
    "ui.delete_confirm_tail": (" 项？此操作不可恢复。", " items? This cannot be undone.",
                               " mục? Không thể hoàn tác."),
    "ui.delete_confirm_head": ("确定删除 ", "Delete ", "Xóa "),
    "ui.load_failed_retry": ("加载失败，请重试", "Load failed, please retry",
                             "Tải thất bại, vui lòng thử lại"),
    "ui.load_more": ("加载更多", "Load more", "Tải thêm"),
    "ui.chunk_prefix": ("分片 ", "Chunk ", "Phân mảnh "),
    "ui.chunk_fail": ("失败，可重试续传", "failed; retry to resume",
                      "thất bại; thử lại để tiếp tục"),
    "ui.move_files": ("移动文件", "Move files", "Di chuyển tệp"),
    "ui.move_here": ("移动到这里", "Move here", "Di chuyển đến đây"),
    "ui.copy_here": ("复制到这里", "Copy here", "Sao chép đến đây"),
    "ui.dest_hint": ("留空=当前目录，或填 别名/子目录",
                     "Blank = current folder, or Alias/subfolder",
                     "Để trống = thư mục hiện tại, hoặc Alias/thư mục con"),
    "ui.dest_warn": ("目标不存在会报错；重名自动加后缀。",
                     "A missing target is an error; duplicates get a suffix.",
                     "Thư mục đích không tồn tại sẽ báo lỗi; trùng tên tự thêm hậu tố."),
    "ui.target_dir": ("目标目录", "Target folder", "Thư mục đích"),
    "ui.access_scope": ("访问范围", "Access scope", "Phạm vi truy cập"),
    "ui.anyone": ("任何人", "Anyone", "Mọi người"),
    "ui.lan_only": ("仅内网", "LAN only", "Chỉ mạng LAN"),
    "ui.specific_ip": ("指定 IP / 网段", "Specific IP / subnet", "IP / mạng cụ thể"),
    "ui.allowed_ips": ("允许的 IP", "Allowed IPs", "IP được phép"),
    "ui.ip_example": ("例如 192.168.1.0/24, 10.0.0.5",
                      "e.g. 192.168.1.0/24, 10.0.0.5",
                      "ví dụ 192.168.1.0/24, 10.0.0.5"),
    "ui.queue": ("队列 ", "queued ", "hàng đợi "),
    "ui.resume": ("继续", "Resume", "Tiếp tục"),
    "ui.pause": ("暂停", "Pause", "Tạm dừng"),
    "ui.clear": ("清除", "Clear", "Xóa bỏ"),
    "ui.network_error": ("网络错误", "Network error", "Lỗi mạng"),
    "ui.live_activity": ("实时活动", "Live activity", "Hoạt động trực tiếp"),
    "ui.activity": ("活动", "Activity", "Hoạt động"),
    "ui.toggle_view": ("切换网格/列表视图", "Toggle grid/list view",
                       "Chuyển chế độ lưới/danh sách"),
    "ui.click_enlarge": ("点击放大", "Click to enlarge", "Nhấn để phóng to"),
    "ui.no_preview": ("该类型不支持预览", "Preview not supported for this type",
                      "Không hỗ trợ xem trước loại này"),
    "ui.search_all": ("全盘搜索：", "Search all disks: ", "Tìm toàn bộ ổ đĩa: "),
    "ui.searching": ("正在搜索…", "Searching…", "Đang tìm…"),
    "ui.session_expired": ("会话已过期，请重新登录", "Session expired. Please sign in again",
                           "Phiên đã hết hạn. Vui lòng đăng nhập lại"),
    "ui.done": ("已完成", "Done", "Đã xong"),
    "ui.instant_done": ("秒传完成：", "Instant upload: ", "Tải nhanh hoàn tất: "),
})

CATALOG.update({
    "ui.cancelled": ("已取消", "Cancelled", "Đã hủy"),
    "ui.retry": ("重试", "Retry", "Thử lại"),
    "ui.retry_all": ("全部重试", "Retry all", "Thử lại tất cả"),
    "ui.move": ("移动", "Move", "Di chuyển"),
    "ui.deleted": ("已删除", "Deleted", "Đã xóa"),
    "ui.searching2": ("正在搜索...", "Searching...", "Đang tìm..."),
    "ui.searching3": ("正在搜索", "Searching", "Đang tìm"),
    "ui.session_expired_short": ("会话已过期", "Session expired", "Phiên đã hết hạn"),
})

CATALOG.update({
    "ui.target_folder": ("目标文件夹", "Target folder", "Thư mục đích"),
    "ui.login_expired": ("登录已过期，请重新登录", "Session expired. Please sign in again",
                         "Phiên đã hết hạn. Vui lòng đăng nhập lại"),
    "ui.login_expired_short": ("登录已过期", "Session expired", "Phiên đã hết hạn"),
})

CATALOG.update({
    "ctx.copy_link": ("复制链接", "Copy link", "Sao chép liên kết"),
    "ctx.props": ("属性", "Properties", "Thuộc tính"),
    "ctx.kind": ("类型", "Type", "Loại"),
    "ctx.copied_link": ("已复制链接", "Link copied", "Đã sao chép liên kết"),
    "ctx.move_dir": ("移动文件夹", "Move folder", "Di chuyển thư mục"),
    "ctx.copy_dir": ("复制文件夹", "Copy folder", "Sao chép thư mục"),
    "ctx.share_file": ("分享文件", "Share", "Chia sẻ"),
})

CATALOG.update({
    "配额": ("配额", "Quota", "Hạn mức"),
    "不限": ("不限", "Unlimited", "Không giới hạn"),
    "设置配额": ("设置配额", "Set quota", "Đặt hạn mức"),
    "配额（MB，0 = 不限）": ("配额（MB，0 = 不限）", "Quota (MB, 0 = unlimited)",
                          "Hạn mức (MB, 0 = không giới hạn)"),
    "请输入数字": ("请输入数字", "Please enter a number", "Vui lòng nhập số"),
})

CATALOG.update({
    "永久": ("永久", "Permanent", "Vĩnh viễn"),
    "（一次性）": ("（一次性）", " (one-time)", " (một lần)"),
    "分享已失效": ("分享已失效", "Share link expired", "Liên kết đã hết hạn"),
    "此分享链接已达到下载次数上限": (
        "此分享链接已达到下载次数上限",
        "This share link reached its download limit",
        "Liên kết này đã đạt giới hạn lượt tải"),
})

CATALOG.update({
    "标签与备注": ("标签与备注", "Tags & note", "Thẻ & ghi chú"),
    "标签（逗号分隔，最多 8 个）": ("标签（逗号分隔，最多 8 个）",
                            "Tags (comma separated, up to 8)",
                            "Thẻ (phân cách bằng dấu phẩy, tối đa 8)"),
    "备注": ("备注", "Note", "Ghi chú"),
    "给这个文件写一句备注": ("给这个文件写一句备注",
                      "Write a short note for this file",
                      "Viết ghi chú ngắn cho tệp này"),
    "例如：合同, 2026, 待审核": ("例如：合同, 2026, 待审核",
                          "e.g. contract, 2026, review",
                          "ví dụ: hợp đồng, 2026, duyệt"),
    "已保存": ("已保存", "Saved", "Đã lưu"),
})

CATALOG.update({
    "检查更新…": ("检查更新…", "Check for updates…", "Kiểm tra cập nhật…"),
    "检查更新": ("检查更新", "Check for updates", "Kiểm tra cập nhật"),
    "未配置更新地址。请在 server_config.json 里设置 update_url，指向版本清单 JSON。": (
        "未配置更新地址。请在 server_config.json 里设置 update_url，指向版本清单 JSON。",
        "No update URL configured. Set update_url in server_config.json to a "
        "version manifest JSON.",
        "Chưa cấu hình địa chỉ cập nhật. Đặt update_url trong server_config.json "
        "trỏ tới tệp JSON phiên bản."),
    "正在检查更新…": ("正在检查更新…", "Checking for updates…",
                 "Đang kiểm tra cập nhật…"),
    "检查更新失败：": ("检查更新失败：", "Update check failed: ",
                 "Kiểm tra cập nhật thất bại: "),
    "已是最新版本：": ("已是最新版本：", "You are up to date: ",
                 "Bạn đang dùng bản mới nhất: "),
    "发现新版本": ("发现新版本", "New version available",
              "Đã có phiên bản mới"),
    "现在下载并更新吗？": ("现在下载并更新吗？", "Download and update now?",
                   "Tải và cập nhật ngay?"),
    "正在下载更新…": ("正在下载更新…", "Downloading update…",
                 "Đang tải bản cập nhật…"),
    "更新失败": ("更新失败", "Update failed", "Cập nhật thất bại"),
    "更新已下载，程序将退出并自动替换，随后重新启动。": (
        "更新已下载，程序将退出并自动替换，随后重新启动。",
        "Update downloaded. LanShare will close, replace itself, and restart.",
        "Đã tải bản cập nhật. LanShare sẽ đóng, tự thay thế rồi khởi động lại."),
    "永久": ("永久", "Never expires", "Vĩnh viễn"),
    "（一次性）": ("（一次性）", " (one-time)", " (một lần)"),
    "标签与备注": ("标签与备注", "Tags & note", "Thẻ & ghi chú"),
    "标签（逗号分隔，最多 8 个）": (
        "标签（逗号分隔，最多 8 个）", "Tags (comma-separated, up to 8)",
        "Thẻ (cách nhau bằng dấu phẩy, tối đa 8)"),
    "备注": ("备注", "Note", "Ghi chú"),
    "给这个文件写一句备注": ("给这个文件写一句备注", "Add a short note",
                    "Thêm ghi chú ngắn"),
    "例如：合同, 2026, 待审核": ("例如：合同, 2026, 待审核",
                         "e.g. contract, 2026, pending",
                         "ví dụ: hợp đồng, 2026, chờ duyệt"),
    "已保存": ("已保存", "Saved", "Đã lưu"),
    "标签": ("标签", "Tags", "Thẻ"),
})

CATALOG.setdefault("把文件放在局域网里，<br>谁都能拿，也谁都放得下。", (
    "把文件放在局域网里，<br>谁都能拿，也谁都放得下。",
    "Your files on your LAN —<br>anyone can grab them, anyone can drop some off.",
    "Tệp nằm trong mạng LAN —<br>ai cũng lấy được, ai cũng gửi được."))
CATALOG.setdefault("浏览器打开即用，不装客户端；支持断点续传、分享链接、WebDAV 挂载和 HTTPS，数据只留在你自己的电脑上。", (
    "浏览器打开即用，不装客户端；支持断点续传、分享链接、WebDAV 挂载和 HTTPS，数据只留在你自己的电脑上。",
    "Works right in the browser, no client to install. Resumable uploads, "
    "share links, WebDAV and HTTPS — your data never leaves your machine.",
    "Mở trình duyệt là dùng, không cần cài đặt. Hỗ trợ tải tiếp, liên kết "
    "chia sẻ, WebDAV và HTTPS — dữ liệu chỉ nằm trên máy của bạn."))
CATALOG.setdefault("局域网直连", ("局域网直连", "LAN direct", "LAN trực tiếp"))
CATALOG.setdefault("WebDAV 挂载", ("WebDAV 挂载", "WebDAV mount", "Gắn WebDAV"))
CATALOG.setdefault("断点续传", ("断点续传", "Resumable", "Tải tiếp"))
CATALOG.setdefault("三语界面", ("三语界面", "3 languages", "3 ngôn ngữ"))
CATALOG.setdefault("输入用户名", ("输入用户名", "Enter username", "Nhập tên đăng nhập"))
CATALOG.setdefault("输入密码", ("输入密码", "Enter password", "Nhập mật khẩu"))
CATALOG.setdefault("尝试过多", ("尝试过多", "Too many attempts", "Quá nhiều lần thử"))

CATALOG.setdefault('回收站', ('回收站', 'Recycle bin', 'Thùng rác'))
CATALOG.setdefault('恢复', ('恢复', 'Restore', 'Khôi phục'))
CATALOG.setdefault('彻底删除', ('彻底删除', 'Delete forever', 'Xóa vĩnh viễn'))
CATALOG.setdefault('已恢复', ('已恢复', 'Restored', 'Đã khôi phục'))
CATALOG.setdefault('已彻底删除', ('已彻底删除', 'Permanently deleted', 'Đã xóa vĩnh viễn'))
CATALOG.setdefault('回收站是空的', ('回收站是空的', 'Recycle bin is empty', 'Thùng rác trống'))
CATALOG.setdefault('彻底删除后无法恢复，确定？', ('彻底删除后无法恢复，确定？', 'Delete permanently? This cannot be undone.', 'Xóa vĩnh viễn? Không thể hoàn tác.'))
CATALOG.setdefault('下载二维码海报', ('下载二维码海报', 'Download QR poster', 'Tải poster mã QR'))
CATALOG.setdefault('海报', ('海报', 'Poster', 'Poster'))
CATALOG.setdefault('可读写 (editor)', ('可读写 (editor)', 'Read/write (editor)', 'Đọc/ghi (editor)'))
CATALOG.setdefault('只读 (viewer)', ('只读 (viewer)', 'Read-only (viewer)', 'Chỉ đọc (viewer)'))
CATALOG.setdefault('管理员 (admin)', ('管理员 (admin)', 'Admin (admin)', 'Quản trị (admin)'))
CATALOG.setdefault('无写入权限（只读账号）', ('无写入权限（只读账号）', 'No write permission (read-only account)', 'Không có quyền ghi (tài khoản chỉ đọc)'))
CATALOG.setdefault('无写入权限', ('无写入权限', 'No write permission', 'Không có quyền ghi'))
CATALOG.setdefault('设定角色', ('设定角色', 'Set role', 'Đặt vai trò'))
CATALOG.setdefault('我的回收站', ('我的回收站', 'My recycle bin', 'Thùng rác của tôi'))
CATALOG.setdefault('永久', ('永久', 'Permanent', 'Vĩnh viễn'))
CATALOG.setdefault('（一次性）', ('（一次性）', ' (one-time)', ' (một lần)'))
CATALOG.setdefault('一次性链接', ('一次性链接', 'One-time link', 'Liên kết một lần'))
CATALOG.setdefault('访问密码', ('访问密码', 'Access password', 'Mật khẩu truy cập'))
CATALOG.setdefault('只读', ('只读', 'Read-only', 'Chỉ đọc'))
CATALOG.setdefault('可读写', ('可读写', 'Read/write', 'Đọc/ghi'))
CATALOG.setdefault('管理员', ('管理员', 'Admin', 'Quản trị'))
CATALOG.setdefault('选择角色', ('选择角色', 'Choose role', 'Chọn vai trò'))
CATALOG.setdefault('选择这个账号的角色：', ('选择这个账号的角色：', 'Choose the role for this account:', 'Chọn vai trò cho tài khoản này:'))
CATALOG.setdefault('登录中…', ('登录中…', 'Signing in…', 'Đang đăng nhập…'))
CATALOG.setdefault('网络错误，请检查连接后重试', ('网络错误，请检查连接后重试', 'Network error. Check the connection and try again.', 'Lỗi mạng. Kiểm tra kết nối rồi thử lại.'))
CATALOG.setdefault('不能修改自己的管理员角色', ('不能修改自己的管理员角色', 'You cannot change your own admin role.', 'Không thể đổi vai trò quản trị của chính bạn.'))
CATALOG.setdefault('忘记密码？在服务器电脑的 LanShare 窗口 → 成员 → 重置密码', ('忘记密码？在服务器电脑的 LanShare 窗口 → 成员 → 重置密码', 'Forgot the password? On the server, open LanShare → Members → Reset password', 'Quên mật khẩu? Trên máy chủ, mở LanShare → Thành viên → Đặt lại mật khẩu'))
CATALOG.setdefault('__v47__', ('4.7', '4.7', '4.7'))
CATALOG.setdefault('域名与 DNS…', ('域名与 DNS…', 'Domain & DNS…', 'Tên miền & DNS…'))
CATALOG.setdefault('域名/别名：', ('域名/别名：', 'Domain / alias:', 'Tên miền / bí danh:'))
CATALOG.setdefault('访问域名（可选）', ('访问域名（可选）', 'Public domain (optional)', 'Tên miền truy cập (tùy chọn)'))
CATALOG.setdefault('例如 lanshare.lan', ('例如 lanshare.lan', 'e.g. lanshare.lan', 'ví dụ lanshare.lan'))
CATALOG.setdefault('本机 IP（可选）', ('本机 IP（可选）', 'Local IP (optional)', 'IP máy này (tùy chọn)'))
CATALOG.setdefault('多网卡时手动选一个', ('多网卡时手动选一个', 'Pick one when you have multiple NICs', 'Chọn một khi có nhiều card mạng'))
CATALOG.setdefault('AdGuard 地址', ('AdGuard 地址', 'AdGuard address', 'Địa chỉ AdGuard'))
CATALOG.setdefault('DNS 重写域名', ('DNS 重写域名', 'DNS rewrite domain', 'Tên miền ghi đè DNS'))
CATALOG.setdefault('启动时自动同步', ('启动时自动同步', 'Sync automatically on start', 'Tự động đồng bộ khi khởi động'))
CATALOG.setdefault('同步结果', ('同步结果', 'Sync result', 'Kết quả đồng bộ'))
CATALOG.setdefault('同步失败', ('同步失败', 'Sync failed', 'Đồng bộ thất bại'))
CATALOG.setdefault('同步到 AdGuard', ('同步到 AdGuard', 'Sync to AdGuard', 'Đồng bộ tới AdGuard'))
CATALOG.setdefault('生成 hosts 脚本…', ('生成 hosts 脚本…', 'Generate hosts script…', 'Tạo script hosts…'))
CATALOG.setdefault('用管理员身份运行它，即可让这台电脑解析域名。', ('用管理员身份运行它，即可让这台电脑解析域名。', 'Run it as administrator to make this PC resolve the domain.', 'Chạy với quyền quản trị để máy này phân giải được tên miền.'))
CATALOG.setdefault('已生成 hosts 脚本', ('已生成 hosts 脚本', 'Hosts script generated', 'Đã tạo script hosts'))
del CATALOG['__v47__']
CATALOG.setdefault('生成 hosts', ('生成 hosts', 'Make hosts', 'Tạo hosts'))
CATALOG.setdefault('AdGuard Home 只对用它做 DNS 的设备生效；没有 AG 时用 hosts 脚本。', ('AdGuard Home 只对用它做 DNS 的设备生效；没有 AG 时用 hosts 脚本。', 'AdGuard Home only affects devices that use it as DNS; without AG, use the hosts script.', 'AdGuard Home chỉ ảnh hưởng thiết bị dùng nó làm DNS; nếu không có AG, hãy dùng script hosts.'))
CATALOG.setdefault('复制域名', ('复制域名', 'Copy domain', 'Sao chép tên miền'))
CATALOG.setdefault('已复制域名地址', ('已复制域名地址', 'Domain copied', 'Đã sao chép tên miền'))
CATALOG.setdefault('网络已变化，已更新访问地址', ('网络已变化，已更新访问地址', 'Network changed; access address updated', 'Mạng đã thay đổi; đã cập nhật địa chỉ truy cập'))
CATALOG.setdefault('正在停止服务并退出…', ('正在停止服务并退出…',
                                           'Stopping service and exiting…',
                                           'Đang dừng dịch vụ và thoát…'))
CATALOG.setdefault('已退出登录', ('已退出登录', 'Signed out', 'Đã đăng xuất'))
CATALOG.setdefault('账户与密码', ('账户与密码', 'Account & password', 'Tài khoản & mật khẩu'))
CATALOG.setdefault('修改密码', ('修改密码', 'Change password', 'Đổi mật khẩu'))
CATALOG.setdefault('当前密码', ('当前密码', 'Current password', 'Mật khẩu hiện tại'))
CATALOG.setdefault('新密码', ('新密码', 'New password', 'Mật khẩu mới'))
CATALOG.setdefault('确认新密码', ('确认新密码', 'Confirm new password', 'Xác nhận mật khẩu mới'))
CATALOG.setdefault('两次输入不一致', ('两次输入不一致', 'Passwords do not match', 'Mật khẩu nhập lại không khớp'))
CATALOG.setdefault('新密码至少 6 位', ('新密码至少 6 位', 'New password must be at least 6 characters', 'Mật khẩu mới phải có ít nhất 6 ký tự'))
CATALOG.setdefault('密码已修改', ('密码已修改', 'Password changed', 'Đã đổi mật khẩu'))
CATALOG.setdefault('当前密码不正确', ('当前密码不正确', 'Current password is incorrect', 'Mật khẩu hiện tại không đúng'))
CATALOG.setdefault('访客只读模式', ('访客只读模式', 'Guest read-only mode', 'Chế độ khách chỉ đọc'))
CATALOG.setdefault('登录后可上传和管理', ('登录后可上传和管理', 'Sign in to upload and manage', 'Đăng nhập để tải lên và quản lý'))
CATALOG.setdefault('一键配置', ('一键配置', 'One-click setup', 'Thiết lập một chạm'))
CATALOG.setdefault('未连接 AdGuard，已生成 hosts 脚本：', ('未连接 AdGuard，已生成 hosts 脚本：', 'AdGuard unreachable; a hosts script was generated:', 'Không kết nối được AdGuard; đã tạo script hosts:'))
CATALOG.setdefault('管理员验证', ('管理员验证', 'Administrator check', 'Xác thực quản trị viên'))
CATALOG.setdefault('要{action}，请输入管理员密码', ('要{action}，请输入管理员密码', 'Enter the administrator password to {action}', 'Nhập mật khẩu quản trị viên để {action}'))
CATALOG.setdefault('账号或密码不正确，需要管理员账号', ('账号或密码不正确，需要管理员账号', 'Wrong account or password; an administrator account is required', 'Sai tài khoản hoặc mật khẩu; cần tài khoản quản trị viên'))
CATALOG.setdefault('还有 %s 个未完成上传；退出后分片会保留，下次启动可继续。现在退出？', ('还有 %s 个未完成上传；退出后分片会保留，下次启动可继续。现在退出？', '%s uploads are unfinished; their chunks are kept for the next launch. Exit now?', 'Còn %s tệp tải lên chưa xong; các phần đã tải sẽ được giữ cho lần sau. Thoát ngay?'))
CATALOG.setdefault('全部下线', ('全部下线', 'Sign out all', 'Đăng xuất tất cả'))
CATALOG.setdefault('可读用户', ('可读用户', 'Readers', 'Người được đọc'))
CATALOG.setdefault('可写用户', ('可写用户', 'Writers', 'Người được ghi'))
CATALOG.setdefault('访问', ('访问', 'Access', 'Truy cập'))
CATALOG.setdefault('读', ('读', 'Read', 'Đọc'))
CATALOG.setdefault('写', ('写', 'Write', 'Ghi'))
CATALOG.setdefault('全部', ('全部', 'All', 'Tất cả'))
CATALOG.setdefault('留空=所有人', ('留空=所有人', 'Empty = everyone', 'Để trống = mọi người'))
CATALOG.setdefault('可多选', ('可多选', 'multi-select', 'chọn nhiều'))
CATALOG.setdefault('多个账号用逗号分隔', ('多个账号用逗号分隔', 'Separate accounts with commas', 'Phân tách tài khoản bằng dấu phẩy'))
CATALOG.setdefault('未勾选 = 所有人（可多选）', ('未勾选 = 所有人（可多选）', 'Unchecked = everyone (multi-select)', 'Không chọn = mọi người (chọn nhiều)'))
CATALOG.setdefault('暂无用户', ('暂无用户', 'No users yet', 'Chưa có người dùng'))
CATALOG.setdefault('未完成上传分片已保留', ('未完成上传分片已保留', 'Unfinished upload chunks kept', 'Đã giữ các phần tải lên chưa xong'))


CATALOG.setdefault("分享管理", ("分享管理", "Share manager", "Quản lý chia sẻ"))
CATALOG.setdefault("暂无分享链接", ("暂无分享链接", "No share links yet", "Chưa có liên kết chia sẻ"))
CATALOG.setdefault("次访问", ("次访问", "visits", "lượt truy cập"))
CATALOG.setdefault("确定删除这个分享链接？", ("确定删除这个分享链接？", "Delete this share link?", "Xóa liên kết chia sẻ này?"))
CATALOG.setdefault("个文件", ("个文件", "files", "tệp"))

CATALOG.setdefault('上传并解压', ('上传并解压', 'Upload & unzip', 'Tải lên và giải nén'))
CATALOG.setdefault('请选择 zip 压缩包', ('请选择 zip 压缩包', 'Choose a .zip file', 'Chọn tệp zip'))
CATALOG.setdefault('正在上传压缩包：', ('正在上传压缩包：', 'Uploading archive: ', 'Đang tải lên tệp nén: '))
CATALOG.setdefault('正在解压…', ('正在解压…', 'Extracting…', 'Đang giải nén…'))
CATALOG.setdefault('解压失败：', ('解压失败：', 'Extract failed: ', 'Giải nén thất bại: '))
CATALOG.setdefault('文件校验失败，请重试', ('文件校验失败，请重试', 'File checksum failed, please retry', 'Kiểm tra tệp thất bại, vui lòng thử lại'))
CATALOG.setdefault('压缩包内文件过多', ('压缩包内文件过多', 'Too many files in archive', 'Quá nhiều tệp trong tệp nén'))
CATALOG.setdefault('压缩包解压后过大', ('压缩包解压后过大', 'Archive is too large after extraction', 'Tệp nén quá lớn sau khi giải nén'))
CATALOG.setdefault('不是有效的 zip 压缩包', ('不是有效的 zip 压缩包', 'Not a valid zip archive', 'Không phải tệp zip hợp lệ'))
CATALOG.setdefault('压缩包已损坏', ('压缩包已损坏', 'Archive is corrupted', 'Tệp nén bị hỏng'))
CATALOG.setdefault('压缩包路径为空', ('压缩包路径为空', 'Archive path is empty', 'Đường dẫn tệp nén trống'))
CATALOG.setdefault('压缩包不存在', ('压缩包不存在', 'Archive not found', 'Không tìm thấy tệp nén'))
CATALOG.setdefault('已解压 ', ('已解压 ', 'Extracted ', 'Đã giải nén '))

CATALOG.setdefault("✅ 上传完成", ("✅ 上传完成", "✅ Upload complete", "✅ Tải lên hoàn tất"))
CATALOG.setdefault("上传完成", ("上传完成", "Upload complete", "Tải lên hoàn tất"))
CATALOG.setdefault("个文件", ("个文件", "files", "tệp"))
CATALOG.setdefault("队列 ", ("队列 ", "queued ", "trong hàng đợi "))
CATALOG.setdefault("失败 ", ("失败 ", "failed ", "thất bại "))
CATALOG.setdefault("秒传 ", ("秒传 ", "instant ", "tức thì "))
CATALOG.setdefault("已恢复 ", ("已恢复 ", "Resumed ", "Đã khôi phục "))
CATALOG.setdefault("个未完成上传", ("个未完成上传", " unfinished uploads", " tải lên chưa hoàn tất"))
CATALOG.setdefault("正在上传，完成后会自动刷新", ("正在上传，完成后会自动刷新", "Uploading — the page refreshes when done", "Đang tải lên — trang sẽ tự làm mới khi xong"))
CATALOG.setdefault("上传失败，正在重试：", ("上传失败，正在重试：", "Upload failed, retrying: ", "Tải lên thất bại, đang thử lại: "))
CATALOG.setdefault("上传失败 (HTTP ", ("上传失败 (HTTP ", "Upload failed (HTTP ", "Tải lên thất bại (HTTP "))
CATALOG.setdefault("次访问", ("次访问", "views", "lượt xem"))
CATALOG.setdefault("已复制链接", ("已复制链接", "Link copied", "Đã sao chép liên kết"))
CATALOG.setdefault("已删除", ("已删除", "Deleted", "Đã xóa"))
CATALOG.setdefault("暂无分享链接", ("暂无分享链接", "No share links yet", "Chưa có liên kết chia sẻ"))
CATALOG.setdefault("确定删除这个分享链接？", ("确定删除这个分享链接？", "Delete this share link?", "Xóa liên kết chia sẻ này?"))
CATALOG.setdefault("上传并发分片", ("上传并发分片", "Upload concurrency", "Số phần tải song song"))
CATALOG.setdefault("1-6，默认 3", ("1-6，默认 3", "1-6, default 3", "1-6, mặc định 3"))
CATALOG.setdefault("链接", ("链接", "Link", "Liên kết"))
CATALOG.setdefault("访问", ("访问", "Views", "Lượt xem"))
CATALOG.setdefault("复制链接", ("复制链接", "Copy link", "Sao chép liên kết"))
CATALOG.setdefault("打开分享", ("打开分享", "Open share", "Mở chia sẻ"))
CATALOG.setdefault("海报", ("海报", "Poster", "Áp phích"))
CATALOG.setdefault("提示", ("提示", "Notice", "Thông báo"))
CATALOG.setdefault("请选择一条分享", ("请选择一条分享", "Select a share first", "Chọn một liên kết chia sẻ"))
CATALOG.setdefault("已复制分享链接", ("已复制分享链接", "Share link copied", "Đã sao chép liên kết chia sẻ"))
CATALOG.setdefault("请先启动服务", ("请先启动服务", "Start the service first", "Hãy khởi động dịch vụ trước"))
CATALOG.setdefault("（有密码）", ("（有密码）", "(password)", "(mật khẩu)"))
CATALOG.setdefault("正在读取文件夹…", ("正在读取文件夹…", "Reading folder…", "Đang đọc thư mục…"))
CATALOG.setdefault("读取文件夹失败：", ("读取文件夹失败：", "Failed to read folder: ", "Không đọc được thư mục: "))
CATALOG.setdefault("已创建空文件夹", ("已创建空文件夹", "Empty folder created", "Đã tạo thư mục trống"))
CATALOG.setdefault("发现 ", ("发现 ", "Found ", "Đã tìm thấy "))
CATALOG.setdefault(" 个未完成上传，是否继续？", (" 个未完成上传，是否继续？", " unfinished uploads. Continue?", " tệp chưa tải xong. Tiếp tục?"))
CATALOG.setdefault("取消则保留记录，下次再继续。", ("取消则保留记录，下次再继续。", "Cancel keeps them for next time.", "Hủy sẽ giữ lại để tiếp tục sau."))
CATALOG.setdefault("已保留 ", ("已保留 ", "Kept ", "Đã giữ "))
CATALOG.setdefault(" 个未完成上传", (" 个未完成上传", " unfinished uploads", " tệp chưa tải xong"))
CATALOG.setdefault("松开即可上传", ("松开即可上传", "Drop to upload", "Thả để tải lên"))
CATALOG.setdefault("文件和文件夹都可以，文件夹会保留空目录结构",
                   ("文件和文件夹都可以，文件夹会保留空目录结构",
                    "Files and folders are both supported; empty folders are kept",
                    "Hỗ trợ tệp và thư mục; thư mục trống được giữ lại"))
CATALOG.setdefault("已暂停上传", ("已暂停上传", "Upload paused", "Đã tạm dừng tải lên"))
CATALOG.setdefault("继续上传", ("继续上传", "Resume upload", "Tiếp tục tải lên"))
CATALOG.setdefault("已完成 ", ("已完成 ", "Completed ", "Đã xong "))
CATALOG.setdefault("已暂停", ("已暂停", "Paused", "Đã tạm dừng"))
CATALOG.setdefault("正在重试 ", ("正在重试 ", "Retrying ", "Đang thử lại "))
CATALOG.setdefault("个失败任务", ("个失败任务", "failed tasks", "tác vụ lỗi"))
CATALOG.setdefault("命名设备", ("命名设备", "Name device", "Đặt tên thiết bị"))
CATALOG.setdefault("设备名称", ("设备名称", "Device name", "Tên thiết bị"))
CATALOG.setdefault("设备名称不能为空", ("设备名称不能为空", "Device name is required", "Tên thiết bị không được để trống"))
CATALOG.setdefault("设备名称已保存", ("设备名称已保存", "Device name saved", "Đã lưu tên thiết bị"))
CATALOG.setdefault("给这台设备起个名字（例如：书房电脑、客厅 iPad）",
                   ("给这台设备起个名字（例如：书房电脑、客厅 iPad）",
                    "Name this device (e.g. Study PC, Living room iPad)",
                    "Đặt tên cho thiết bị này (ví dụ: Máy phòng đọc, iPad phòng khách)"))
CATALOG.setdefault("设备", ("设备", "Device", "Thiết bị"))
CATALOG.setdefault("上一页", ("上一页", "Previous", "Trang trước"))
CATALOG.setdefault("下一页", ("下一页", "Next", "Trang sau"))
CATALOG.setdefault("说明", ("说明", "Notes", "Ghi chú"))
CATALOG.setdefault("修改后点“保存设置”立即生效；端口/HTTPS/mDNS 变更会自动重启服务。",
                   ("修改后点“保存设置”立即生效；端口/HTTPS/mDNS 变更会自动重启服务。",
                    "Changes apply after Save; port/HTTPS/mDNS restart the server.",
                    "Thay đổi có hiệu lực sau khi Lưu; cổng/HTTPS/mDNS sẽ khởi động lại dịch vụ."))
CATALOG.setdefault("上传并发分片越高越快，网络差时建议 2-3。",
                   ("上传并发分片越高越快，网络差时建议 2-3。",
                    "More parallel chunks is faster; use 2-3 on weak networks.",
                    "Nhiều phần song song hơn thì nhanh hơn; mạng yếu nên dùng 2-3."))
CATALOG.setdefault("最新在上 · 最近 800 行",
                   ("最新在上 · 最近 800 行", "Newest first · last 800 lines",
                    "Mới nhất ở trên · 800 dòng gần nhất"))
CATALOG.setdefault("全选本页", ("全选本页", "Select page", "Chọn trang"))
CATALOG.setdefault("批量改密码", ("批量改密码", "Change passwords", "Đổi mật khẩu"))
CATALOG.setdefault("全部改密码", ("全部改密码", "Change all passwords", "Đổi tất cả mật khẩu"))
CATALOG.setdefault("新密码（留空=取消密码）",
                   ("新密码（留空=取消密码）", "New password (blank = remove)",
                    "Mật khẩu mới (để trống = bỏ)"))
CATALOG.setdefault("请先勾选分享链接", ("请先勾选分享链接", "Select share links first",
                                      "Hãy chọn liên kết chia sẻ trước"))
CATALOG.setdefault("已更新 ", ("已更新 ", "Updated ", "Đã cập nhật "))
CATALOG.setdefault(" 个分享", (" 个分享", " shares", " liên kết"))
CATALOG.setdefault("全部设备", ("全部设备", "All devices", "Tất cả thiết bị"))
CATALOG.setdefault("在线", ("在线", "Online", "Trực tuyến"))
CATALOG.setdefault("最近活跃", ("最近活跃", "Last active", "Hoạt động gần nhất"))
CATALOG.setdefault("没有可修改的分享链接",
                   ("没有可修改的分享链接", "No share links to change",
                    "Không có liên kết chia sẻ để đổi"))
CATALOG.setdefault("密码至少 2 位", ("密码至少 2 位", "Password must be at least 2 characters",
                                  "Mật khẩu phải có ít nhất 2 ký tự"))
CATALOG.setdefault("将修改 %s 个分享的访问密码，继续？",
                   ("将修改 %s 个分享的访问密码，继续？",
                    "Change access password for %s share(s)?",
                    "Đổi mật khẩu truy cập cho %s liên kết?"))
CATALOG.setdefault("已更新分享密码：%s 个",
                   ("已更新分享密码：%s 个", "Updated passwords: %s share(s)",
                    "Đã cập nhật mật khẩu: %s liên kết"))
CATALOG.setdefault('本机设备名称', ('本机设备名称', 'Server device name', 'Tên thiết bị máy chủ'))
CATALOG.setdefault('网页端显示这台服务器的名字', ('网页端显示这台服务器的名字', "Shown on web pages as this server's name", 'Hiển thị trên trang web dưới dạng tên máy chủ này'))
CATALOG.setdefault('部分失败', ('部分失败', 'Some items failed', 'Một số mục thất bại'))
CATALOG.setdefault('请改名后重新选择', ('请改名后重新选择', 'Rename the file and select it again',
                                       'Hãy đổi tên tệp rồi chọn lại'))
CATALOG.setdefault('文件名不合法，请改名后重新选择',
                   ('文件名不合法，请改名后重新选择',
                    'Invalid file name. Rename it and select it again',
                    'Tên tệp không hợp lệ. Hãy đổi tên rồi chọn lại'))
CATALOG.setdefault('有文件名不合法，请改名后重新选择',
                   ('有文件名不合法，请改名后重新选择',
                    'Some file names are invalid. Rename them and select again',
                    'Một số tên tệp không hợp lệ. Hãy đổi tên rồi chọn lại'))
CATALOG.setdefault('服务器设备', ('服务器设备', 'Server device', 'Thiết bị máy chủ'))

CATALOG.setdefault('仅允许局域网访问', ('仅允许局域网访问', 'LAN access only', 'Chỉ truy cập mạng LAN'))
CATALOG.setdefault('本机自动登录', ('本机自动登录', 'Local auto sign-in', 'Tự đăng nhập trên máy này'))
CATALOG.setdefault('网络已断开，正在重连…', ('网络已断开，正在重连…', 'Disconnected — reconnecting…', 'Mất kết nối — đang kết nối lại…'))
CATALOG.setdefault('已重新连接，正在刷新…', ('已重新连接，正在刷新…', 'Reconnected — refreshing…', 'Đã kết nối lại — đang làm mới…'))
CATALOG.setdefault('本机登录链接已失效，请在程序里重新打开浏览器', ('本机登录链接已失效，请在程序里重新打开浏览器', 'This local sign-in link expired. Open the browser from the app again.', 'Liên kết đăng nhập đã hết hạn. Hãy mở lại trình duyệt từ ứng dụng.'))

CATALOG.setdefault('设备准入', ('设备准入', 'Device approval', 'Phê duyệt thiết bị'))
CATALOG.setdefault('设备已提交，等待管理员批准后再登录', ('设备已提交，等待管理员批准后再登录', 'Device submitted. Wait for admin approval before signing in.', 'Thiết bị đã được gửi. Chờ quản trị viên phê duyệt.'))
CATALOG.setdefault('这台设备尚未获批，请联系管理员', ('这台设备尚未获批，请联系管理员', 'This device is not approved yet. Contact the administrator.', 'Thiết bị này chưa được phê duyệt. Liên hệ quản trị viên.'))
CATALOG.setdefault('设备标识缺失，请刷新页面后重试', ('设备标识缺失，请刷新页面后重试', 'Device ID missing. Refresh the page and try again.', 'Thiếu mã thiết bị. Hãy làm mới trang và thử lại.'))

CATALOG.setdefault('备份目录（可填 NAS/UNC）', ('备份目录（可填 NAS/UNC）', 'Backup folder (NAS/UNC allowed)', 'Thư mục sao lưu (NAS/UNC)'))
CATALOG.setdefault('备份间隔小时', ('备份间隔小时', 'Backup interval (hours)', 'Chu kỳ sao lưu (giờ)'))
CATALOG.setdefault('保留份数', ('保留份数', 'Backups to keep', 'Số bản sao lưu giữ lại'))
CATALOG.setdefault('WebDAV 配置', ('WebDAV 配置', 'WebDAV setup', 'Cấu hình WebDAV'))
CATALOG.setdefault('WebDAV 配置…', ('WebDAV 配置…', 'WebDAV setup…', 'Cấu hình WebDAV…'))
CATALOG.setdefault('WebDAV 挂载', ('WebDAV 挂载', 'WebDAV mount', 'Gắn kết WebDAV'))
CATALOG.setdefault('启用 WebDAV', ('启用 WebDAV', 'Enable WebDAV', 'Bật WebDAV'))
CATALOG.setdefault('WebDAV 地址', ('WebDAV 地址', 'WebDAV address', 'Địa chỉ WebDAV'))
CATALOG.setdefault('复制地址', ('复制地址', 'Copy address', 'Sao chép địa chỉ'))
CATALOG.setdefault('已复制 WebDAV 地址', ('已复制 WebDAV 地址', 'WebDAV address copied', 'Đã sao chép địa chỉ WebDAV'))
CATALOG.setdefault('保存 WebDAV 设置', ('保存 WebDAV 设置', 'Save WebDAV settings', 'Lưu cài đặt WebDAV'))
CATALOG.setdefault('WebDAV 设置已保存，正在重启服务…', ('WebDAV 设置已保存，正在重启服务…', 'WebDAV settings saved; restarting…', 'Đã lưu cài đặt WebDAV; đang khởi động lại…'))
CATALOG.setdefault('WebDAV 设置已保存', ('WebDAV 设置已保存', 'WebDAV settings saved', 'Đã lưu cài đặt WebDAV'))
CATALOG.setdefault('浏览器上传之外，资源管理器/手机文件管理器可把共享挂成网盘，像本地磁盘一样读写。', ('浏览器上传之外，资源管理器/手机文件管理器可把共享挂成网盘，像本地磁盘一样读写。', 'Besides browser uploads, Explorer or a phone file manager can mount the share as a drive for direct read/write.', 'Ngoài tải lên qua trình duyệt, Explorer hoặc trình quản lý tệp trên điện thoại có thể gắn thư mục chia sẻ như ổ đĩa để đọc/ghi trực tiếp.'))
CATALOG.setdefault('Windows：资源管理器 → 映射网络驱动器 → 文件夹填上面的地址；用户名和密码就是 LanShare 账号。', ('Windows：资源管理器 → 映射网络驱动器 → 文件夹填上面的地址；用户名和密码就是 LanShare 账号。', 'Windows: Explorer → Map network drive → enter the address above; use your LanShare username and password.', 'Windows: Explorer → Ánh xạ ổ đĩa mạng → nhập địa chỉ trên; dùng tài khoản và mật khẩu LanShare.'))
CATALOG.setdefault('Windows 若提示无权限：把 WebClient 的 BasicAuthLevel 改为 2，或改用 rclone / WinSCP。', ('Windows 若提示无权限：把 WebClient 的 BasicAuthLevel 改为 2，或改用 rclone / WinSCP。', 'If Windows denies access: set WebClient BasicAuthLevel to 2, or use rclone / WinSCP.', 'Nếu Windows báo không có quyền: đặt BasicAuthLevel của WebClient thành 2, hoặc dùng rclone / WinSCP.'))
CATALOG.setdefault('可靠性实验室可把测试日志、原始数据直接写到挂载盘，删除的文件同样进回收站。', ('可靠性实验室可把测试日志、原始数据直接写到挂载盘，删除的文件同样进回收站。', 'Reliability labs can write test logs and raw data directly to the mounted drive; deleted files go to the recycle bin.', 'Phòng thí nghiệm độ tin cậy có thể ghi log và dữ liệu thô trực tiếp vào ổ đĩa gắn kết; tệp bị xóa vẫn vào thùng rác.'))
CATALOG.setdefault('从备份还原…', ('从备份还原…', 'Restore from backup…', 'Khôi phục từ bản sao lưu…'))
CATALOG.setdefault('从备份还原', ('从备份还原', 'Restore from backup', 'Khôi phục từ bản sao lưu'))
CATALOG.setdefault('将用备份覆盖当前配置、账号和分享链接，现有文件会留存副本。', ('将用备份覆盖当前配置、账号和分享链接，现有文件会留存副本。', 'This will overwrite the current config, accounts and share links; existing files are kept as backups.', 'Thao tác này sẽ ghi đè cấu hình, tài khoản và liên kết chia sẻ hiện tại; tệp cũ được giữ làm bản sao.'))
CATALOG.setdefault('还原完成后程序会自动重启，确定继续吗？', ('还原完成后程序会自动重启，确定继续吗？', 'The app will restart after restoring. Continue?', 'Ứng dụng sẽ khởi động lại sau khi khôi phục. Tiếp tục?'))
CATALOG.setdefault('还原完成', ('还原完成', 'Restore complete', 'Khôi phục hoàn tất'))
CATALOG.setdefault('还原失败', ('还原失败', 'Restore failed', 'Khôi phục thất bại'))
CATALOG.setdefault('已还原：', ('已还原：', 'Restored: ', 'Đã khôi phục: '))
CATALOG.setdefault('程序即将重新启动。', ('程序即将重新启动。', 'The app will restart now.', 'Ứng dụng sẽ khởi động lại ngay.'))
CATALOG.setdefault('重启失败', ('重启失败', 'Restart failed', 'Khởi động lại thất bại'))
CATALOG.setdefault('手动添加', ('手动添加', 'Add manually', 'Thêm thủ công'))
CATALOG.setdefault('已添加', ('已添加', 'Added', 'Đã thêm'))
CATALOG.setdefault('跨 VLAN 可手动添加地址。', ('跨 VLAN 可手动添加地址。', 'For cross-VLAN, add the address manually.', 'Với khác VLAN, hãy thêm địa chỉ thủ công.'))
CATALOG.setdefault('http://192.168.1.10:8765', ('http://192.168.1.10:8765', 'http://192.168.1.10:8765', 'http://192.168.1.10:8765'))
CATALOG.setdefault('备份间隔/保留份数必须是数字', ('备份间隔/保留份数必须是数字', 'Backup interval and keep count must be numbers', 'Chu kỳ và số bản giữ lại phải là số'))

CATALOG.setdefault('设备准入', ('设备准入', 'Device approval', 'Phê duyệt thiết bị'))
CATALOG.setdefault('默认关闭。开启后，新设备首次登录需要管理员在这里批准；管理员自己的设备始终放行。',
                  ('默认关闭。开启后，新设备首次登录需要管理员在这里批准；管理员自己的设备始终放行。',
                   'Off by default. When enabled, new devices need admin approval here before first sign-in; admin devices are always allowed.',
                   'Mặc định tắt. Khi bật, thiết bị mới cần quản trị viên phê duyệt tại đây; thiết bị của quản trị viên luôn được phép.'))
CATALOG.setdefault('已批准', ('已批准', 'Approved', 'Đã phê duyệt'))
CATALOG.setdefault('已拒绝', ('已拒绝', 'Rejected', 'Đã từ chối'))
CATALOG.setdefault('待批准', ('待批准', 'Pending approval', 'Chờ phê duyệt'))
CATALOG.setdefault('批准', ('批准', 'Approve', 'Phê duyệt'))
CATALOG.setdefault('拒绝', ('拒绝', 'Reject', 'Từ chối'))
CATALOG.setdefault('移除', ('移除', 'Remove', 'Xóa'))
CATALOG.setdefault('暂无设备记录', ('暂无设备记录', 'No devices yet', 'Chưa có thiết bị'))
CATALOG.setdefault('未命名设备', ('未命名设备', 'Unnamed device', 'Thiết bị chưa đặt tên'))
CATALOG.setdefault('设备已提交，等待管理员批准后再登录', ('设备已提交，等待管理员批准后再登录', 'Device submitted. Wait for admin approval before signing in.', 'Thiết bị đã được gửi. Chờ quản trị viên phê duyệt.'))
CATALOG.setdefault('这台设备尚未获批，请联系管理员', ('这台设备尚未获批，请联系管理员', 'This device is not approved yet. Contact the administrator.', 'Thiết bị chưa được phê duyệt. Liên hệ quản trị viên.'))
CATALOG.setdefault('设备标识缺失，请刷新页面后重试', ('设备标识缺失，请刷新页面后重试', 'Device ID missing. Refresh and try again.', 'Thiếu mã thiết bị. Làm mới trang và thử lại.'))

CATALOG.setdefault('文件请求箱', ('文件请求箱', 'File request', 'Yêu cầu tệp'))
CATALOG.setdefault('权限矩阵', ('权限矩阵', 'Permission matrix', 'Ma trận quyền'))
CATALOG.setdefault('生成一个只允许上传的链接。对方无需账号，只能向指定目录投递文件，不能浏览或下载。',
                  ('生成一个只允许上传的链接。对方无需账号，只能向指定目录投递文件，不能浏览或下载。',
                   'Create an upload-only link. No account needed; the recipient can only drop files into the target folder, without browsing or downloading.',
                   'Tạo liên kết chỉ cho phép tải lên. Không cần tài khoản; chỉ có thể gửi tệp vào thư mục đích, không xem hay tải xuống.'))
CATALOG.setdefault('目标目录', ('目标目录', 'Target folder', 'Thư mục đích'))
CATALOG.setdefault('有效期（小时，0=永久）', ('有效期（小时，0=永久）', 'Valid for (hours, 0 = forever)', 'Hiệu lực (giờ, 0 = vĩnh viễn)'))
CATALOG.setdefault('单文件上限 MB', ('单文件上限 MB', 'Max file size (MB)', 'Giới hạn mỗi tệp (MB)'))
CATALOG.setdefault('生成请求链接', ('生成请求链接', 'Create request link', 'Tạo liên kết yêu cầu'))
CATALOG.setdefault('已生成的请求箱', ('已生成的请求箱', 'Existing requests', 'Yêu cầu đã tạo'))
CATALOG.setdefault('暂无请求链接', ('暂无请求链接', 'No request links yet', 'Chưa có liên kết yêu cầu'))
CATALOG.setdefault('复制链接', ('复制链接', 'Copy link', 'Sao chép liên kết'))
CATALOG.setdefault('确定删除这个请求链接？已上传的文件不会被删除。',
                  ('确定删除这个请求链接？已上传的文件不会被删除。',
                   'Delete this request link? Uploaded files are not removed.',
                   'Xóa liên kết yêu cầu này? Các tệp đã tải lên sẽ không bị xóa.'))
CATALOG.setdefault('请求链接已生成，复制发给对方：', ('请求链接已生成，复制发给对方：', 'Request link created. Copy it to the recipient:', 'Đã tạo liên kết. Sao chép gửi cho người nhận:'))
CATALOG.setdefault('加载失败：', ('加载失败：', 'Load failed: ', 'Tải thất bại: '))
CATALOG.setdefault('次上传', ('次上传', ' uploads', ' lần tải lên'))
CATALOG.setdefault('文件会保存到：', ('文件会保存到：', 'Files will be saved to: ', 'Tệp sẽ được lưu vào: '))
CATALOG.setdefault('点击选择文件，或拖到这里', ('点击选择文件，或拖到这里', 'Click to choose files, or drop them here', 'Nhấp chọn tệp hoặc kéo thả vào đây'))
CATALOG.setdefault('单文件不超过 ', ('单文件不超过 ', 'Max ', 'Tối đa '))
CATALOG.setdefault(' MB，可多选', (' MB，可多选', ' MB per file, multiple allowed', ' MB mỗi tệp, được chọn nhiều'))
CATALOG.setdefault('由 LanShare 提供 · 只允许上传，不能浏览或下载其他文件',
                  ('由 LanShare 提供 · 只允许上传，不能浏览或下载其他文件',
                   'Powered by LanShare · Upload only; browsing or downloading other files is disabled',
                   'Cung cấp bởi LanShare · Chỉ tải lên; không xem hay tải tệp khác'))
CATALOG.setdefault('等待', ('等待', 'Waiting', 'Đang chờ'))
CATALOG.setdefault('完成', ('完成', 'Done', 'Hoàn tất'))
CATALOG.setdefault('失败', ('失败', 'Failed', 'Thất bại'))
CATALOG.setdefault('网络错误', ('网络错误', 'Network error', 'Lỗi mạng'))
CATALOG.setdefault('超过大小限制', ('超过大小限制', 'Too large', 'Vượt giới hạn'))
CATALOG.setdefault('请求链接不存在或已过期', ('请求链接不存在或已过期', 'This request link is invalid or expired', 'Liên kết không tồn tại hoặc đã hết hạn'))
CATALOG.setdefault('文件超过大小限制', ('文件超过大小限制', 'File exceeds the size limit', 'Tệp vượt giới hạn dung lượng'))
CATALOG.setdefault('上传中断', ('上传中断', 'Upload interrupted', 'Tải lên bị gián đoạn'))
CATALOG.setdefault('保存失败', ('保存失败', 'Save failed', 'Lưu thất bại'))
CATALOG.setdefault('请选择一个可写共享目录', ('请选择一个可写共享目录', 'Choose a writable share folder', 'Chọn thư mục chia sẻ có thể ghi'))
CATALOG.setdefault('目录不存在', ('目录不存在', 'Folder does not exist', 'Thư mục không tồn tại'))
CATALOG.setdefault('仅管理员可管理请求箱', ('仅管理员可管理请求箱', 'Only admins can manage requests', 'Chỉ quản trị viên quản lý yêu cầu'))
CATALOG.setdefault('请求链接不存在', ('请求链接不存在', 'Request link not found', 'Không tìm thấy liên kết'))
CATALOG.setdefault('浏览/下载', ('浏览/下载', 'Browse / download', 'Xem / tải xuống'))
CATALOG.setdefault('改名/删除', ('改名/删除', 'Rename / delete', 'Đổi tên / xóa'))
CATALOG.setdefault('用户管理', ('用户管理', 'User management', 'Quản lý người dùng'))

CATALOG.setdefault('标题', ('标题', 'Title', 'Tiêu đề'))
CATALOG.setdefault('例如：季度报告收集', ('例如：季度报告收集', 'e.g. Quarterly reports', 'Ví dụ: Báo cáo quý'))
CATALOG.setdefault('/资料/收集箱 或留空为根目录', ('/资料/收集箱 或留空为根目录', '/Docs/Inbox, or leave blank for root', '/Docs/Inbox hoặc để trống cho thư mục gốc'))

CATALOG.setdefault('局域网发现…', ('局域网发现…', 'LAN discovery…', 'Khám phá mạng LAN…'))
CATALOG.setdefault('同一局域网内运行 LanShare 的设备：', ('同一局域网内运行 LanShare 的设备：', 'LanShare devices on this LAN:', 'Thiết bị LanShare trong mạng LAN này:'))
CATALOG.setdefault('正在扫描…', ('正在扫描…', 'Scanning…', 'Đang quét…'))
CATALOG.setdefault('发现 %d 台设备', ('发现 %d 台设备', 'Found %d device(s)', 'Tìm thấy %d thiết bị'))
CATALOG.setdefault('未发现其他设备', ('未发现其他设备', 'No other devices found', 'Không tìm thấy thiết bị khác'))
CATALOG.setdefault('仅管理员可查看告警', ('仅管理员可查看告警', 'Only admins can view alerts', 'Chỉ quản trị viên xem cảnh báo'))
CATALOG.setdefault('有 ', ('有 ', 'There are ', 'Có '))
CATALOG.setdefault(' 台设备等待批准（设备准入）', (' 台设备等待批准（设备准入）', ' device(s) awaiting approval (device access)', ' thiết bị chờ phê duyệt'))
CATALOG.setdefault('暂无告警', ('暂无告警', 'No alerts', 'Không có cảnh báo'))

CATALOG.setdefault('附近设备', ('附近设备', 'Nearby devices', 'Thiết bị gần đây'))
CATALOG.setdefault('扫描当前局域网内运行 LanShare 的设备。双方需在同一网段，并放行 UDP 37021。',
                   ('扫描当前局域网内运行 LanShare 的设备。双方需在同一网段，并放行 UDP 37021。',
                    'Scans for LanShare devices on this LAN. Both sides must be on the same subnet and allow UDP 37021.',
                    'Quét thiết bị LanShare trong mạng LAN này. Hai bên phải cùng mạng con và cho phép UDP 37021.'))
CATALOG.setdefault('正在扫描局域网…', ('正在扫描局域网…', 'Scanning the LAN…', 'Đang quét mạng LAN…'))
CATALOG.setdefault('未发现其他设备。确认双方都开启了 LanShare，且在同一局域网。',
                   ('未发现其他设备。确认双方都开启了 LanShare，且在同一局域网。',
                    'No other devices found. Make sure both sides run LanShare and are on the same LAN.',
                    'Không tìm thấy thiết bị khác. Hãy chắc hai bên đều chạy LanShare và cùng mạng LAN.'))
CATALOG.setdefault('扫描失败：', ('扫描失败：', 'Scan failed: ', 'Quét thất bại: '))
CATALOG.setdefault('复制地址', ('复制地址', 'Copy address', 'Sao chép địa chỉ'))

CATALOG.setdefault('最近设备', ('最近设备', 'Recent devices', 'Thiết bị gần đây'))
CATALOG.setdefault('清除记录', ('清除记录', 'Clear history', 'Xóa lịch sử'))
CATALOG.setdefault('清除最近设备记录？', ('清除最近设备记录？', 'Clear recent device history?', 'Xóa lịch sử thiết bị gần đây?'))
CATALOG.setdefault('离线', ('离线', 'Offline', 'Ngoại tuyến'))

CATALOG.setdefault('状态', ('状态', 'Status', 'Trạng thái'))
CATALOG.setdefault(' · 最近 %d 台', (' · 最近 %d 台', ' · %d recent', ' · %d gần đây'))

CATALOG.setdefault('使用说明书…', ('使用说明书…', 'User manual…', 'Hướng dẫn sử dụng…'))
CATALOG.setdefault('使用说明书', ('使用说明书', 'User manual', 'Hướng dẫn sử dụng'))
CATALOG.setdefault('目录', ('目录', 'Contents', 'Mục lục'))
CATALOG.setdefault('切换浅色/深色', ('切换浅色/深色', 'Toggle light/dark', 'Chuyển sáng/tối'))
CATALOG.setdefault('返回文件', ('返回文件', 'Back to files', 'Quay lại tệp'))
CATALOG.setdefault('打印 / 保存 PDF', ('打印 / 保存 PDF', 'Print / Save PDF', 'In / Lưu PDF'))
CATALOG.setdefault('搜索说明书…', ('搜索说明书…', 'Search manual…', 'Tìm hướng dẫn…'))
CATALOG.setdefault('说明书随版本更新；找不到答案时看“常见问题”。',
                   ('说明书随版本更新；找不到答案时看“常见问题”。',
                    'The manual is updated with each version; check “FAQ” if you cannot find an answer.',
                    'Hướng dẫn được cập nhật theo phiên bản; nếu không tìm thấy câu trả lời, hãy xem “Câu hỏi thường gặp”.'))
CATALOG.setdefault('设置进入 PIN…', ('设置进入 PIN…', 'Set launch PIN…', 'Đặt PIN khởi động…'))
CATALOG.setdefault('输入进入 PIN', ('输入进入 PIN', 'Enter launch PIN', 'Nhập PIN khởi động'))
CATALOG.setdefault('解锁 LanShare', ('解锁 LanShare', 'Unlock LanShare', 'Mở khóa LanShare'))
CATALOG.setdefault('解锁', ('解锁', 'Unlock', 'Mở khóa'))
CATALOG.setdefault('退出 LanShare', ('退出 LanShare', 'Quit LanShare', 'Thoát LanShare'))
CATALOG.setdefault('输入 PIN 解锁', ('输入 PIN 解锁', 'Enter PIN to unlock', 'Nhập PIN để mở khóa'))
CATALOG.setdefault('PIN 不正确', ('PIN 不正确', 'Incorrect PIN', 'PIN không đúng'))
CATALOG.setdefault('PIN 不正确，还可尝试 {n} 次', ('PIN 不正确，还可尝试 {n} 次', 'Incorrect PIN; {n} attempt(s) left', 'PIN không đúng; còn {n} lần thử'))
CATALOG.setdefault('当前 PIN', ('当前 PIN', 'Current PIN', 'PIN hiện tại'))
CATALOG.setdefault('验证进入 PIN', ('验证进入 PIN', 'Verify launch PIN', 'Xác minh PIN khởi động'))
CATALOG.setdefault('旧 PIN 不正确', ('旧 PIN 不正确', 'Current PIN is incorrect', 'PIN hiện tại không đúng'))
CATALOG.setdefault('新 PIN（至少 4 位，留空关闭）', ('新 PIN（至少 4 位，留空关闭）', 'New PIN (4+ digits, blank to disable)', 'PIN mới (ít nhất 4 ký tự, để trống để tắt)'))
CATALOG.setdefault('设置进入 PIN', ('设置进入 PIN', 'Launch PIN', 'PIN khởi động'))
CATALOG.setdefault('当前未启用进入 PIN', ('当前未启用进入 PIN', 'Launch PIN is not enabled', 'PIN khởi động chưa được bật'))
CATALOG.setdefault('已关闭进入 PIN', ('已关闭进入 PIN', 'Launch PIN disabled', 'Đã tắt PIN khởi động'))
CATALOG.setdefault('PIN 至少 4 位', ('PIN 至少 4 位', 'PIN must be at least 4 characters', 'PIN phải có ít nhất 4 ký tự'))
CATALOG.setdefault('需要登录后才能访问', ('需要登录后才能访问', 'Require sign-in', 'Yêu cầu đăng nhập'))
CATALOG.setdefault('启用 HTTPS / TLS（自签证书）', ('启用 HTTPS / TLS（自签证书）', 'Enable HTTPS / TLS (self-signed certificate)', 'Bật HTTPS / TLS (chứng chỉ tự ký)'))
CATALOG.setdefault('本机 PIN（可选，4 位以上）', ('本机 PIN（可选，4 位以上）', 'Local PIN (optional, 4+ digits)', 'PIN máy này (tùy chọn, từ 4 ký tự)'))
CATALOG.setdefault('再输一次 PIN', ('再输一次 PIN', 'Repeat PIN', 'Nhập lại PIN'))
CATALOG.setdefault('再次输入新 PIN', ('再次输入新 PIN', 'Repeat the new PIN', 'Nhập lại PIN mới'))
CATALOG.setdefault('两次输入不一致', ('两次输入不一致', 'The two PINs do not match', 'Hai PIN không khớp'))
CATALOG.setdefault('已启用进入 PIN。下次打开程序需要输入；它只锁本机界面，不替代账号密码。', ('已启用进入 PIN。下次打开程序需要输入；它只锁本机界面，不替代账号密码。', 'Launch PIN enabled. You will need it next time; it only locks this screen and does not replace account passwords.', 'Đã bật PIN khởi động. Lần sau bạn cần nhập PIN; PIN chỉ khóa màn hình này, không thay thế mật khẩu tài khoản.'))

CATALOG.setdefault('HTTPS / TLS', ('HTTPS / TLS', 'HTTPS / TLS', 'HTTPS / TLS'))
CATALOG.setdefault('打开控制台', ('打开控制台', 'Open console', 'Mở bảng điều khiển'))
CATALOG.setdefault('要打开控制台，请输入管理员密码', ('要打开控制台，请输入管理员密码', 'Enter the administrator password to open the console', 'Nhập mật khẩu quản trị để mở bảng điều khiển'))
CATALOG.setdefault('进入 PIN', ('进入 PIN', 'Entry PIN', 'PIN vào'))
CATALOG.setdefault('退出/托盘需管理员', ('退出/托盘需管理员', 'Admin for exit/tray', 'Admin khi thoát/khay'))
CATALOG.setdefault('空闲自动锁定（分钟，0=关）', ('空闲自动锁定（分钟，0=关）', 'Auto-lock idle (min, 0=off)', 'Tự khóa khi rảnh (phút, 0=tắt)'))
CATALOG.setdefault('无操作到时间自动缩到托盘并锁定', ('无操作到时间自动缩到托盘并锁定', 'Minimize to tray and lock after idle', 'Thu nhỏ vào khay và khóa khi rảnh'))
CATALOG.setdefault('网络诊断…', ('网络诊断…', 'Network diagnostics…', 'Chẩn đoán mạng…'))
CATALOG.setdefault('网络诊断', ('网络诊断', 'Network diagnostics', 'Chẩn đoán mạng'))
CATALOG.setdefault('WebDAV 锁', ('WebDAV 锁', 'WebDAV locks', 'Khóa WebDAV'))
CATALOG.setdefault('暂无锁。', ('暂无锁。', 'No active locks.', 'Không có khóa.'))
CATALOG.setdefault('剩余', ('剩余', 'Remaining', 'Còn lại'))
CATALOG.setdefault('解锁', ('解锁', 'Unlock', 'Mở khóa'))
CATALOG.setdefault('锁列表加载失败：', ('锁列表加载失败：', 'Failed to load locks: ', 'Không tải được khóa: '))
CATALOG.setdefault('强制解除这个 WebDAV 锁？', ('强制解除这个 WebDAV 锁？', 'Force-release this WebDAV lock?', 'Buộc mở khóa WebDAV này?'))
CATALOG.setdefault('已解除锁', ('已解除锁', 'Lock released', 'Đã mở khóa'))
CATALOG.setdefault('分钟', ('分钟', ' min', ' phút'))
CATALOG.setdefault('已锁定，点击托盘图标解锁', ('已锁定，点击托盘图标解锁', 'Locked; click the tray icon to unlock', 'Đã khóa; bấm biểu tượng khay để mở'))

_index = {}
for _k, _v in CATALOG.items():
    zh, en, vi = _v
    # 同一个中文短语可能有多条（不同页面的 key），保留第一条翻译
    _index.setdefault(zh, (en, vi))

_current = DEFAULT_LANG


def set_lang(code: str):
    global _current
    code = (code or "").strip().lower()
    _current = code if code in LANGS else DEFAULT_LANG
    return _current


def get_lang() -> str:
    return _current


def norm_lang(code: str) -> str:
    code = (code or "").strip().lower().split("-")[0]
    return code if code in LANGS else DEFAULT_LANG


def t(key: str, lang: str = "", **kwargs) -> str:
    """按 key 取翻译，缺 key 时返回 key 本身。"""
    lang = norm_lang(lang or _current)
    entry = CATALOG.get(key)
    if not entry:
        return key
    text = entry[0] if lang == "zh" else (entry[1] if lang == "en" else entry[2])
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, IndexError):
            return text
    return text


def tr(zh_text: str, lang: str = "") -> str:
    """按中文原文查翻译（网页模板 / 错误消息用）。"""
    lang = norm_lang(lang or _current)
    if lang == "zh" or not zh_text:
        return zh_text
    hit = _index.get(zh_text)
    if not hit:
        return zh_text
    return hit[0] if lang == "en" else hit[1]


_SCRIPT_BLOCK = re.compile(r"(<script\b[^>]*>)(.*?)(</script\s*>)", re.S | re.I)
_JS_LITERAL = re.compile(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'')


def _localize_js(js: str, lang: str) -> str:
    """只替换完整的 JS 字符串字面量，避免把动态拼接的句子拆成半英文。"""
    def one(m):
        lit = m.group(0)
        body = lit[1:-1]
        if "\\" in body or "/" in body or "\n" in body:
            return lit
        trs = _index.get(body)
        if not trs:
            return lit
        text = trs[0] if lang == "en" else trs[1]
        q = lit[0]
        text = text.replace("\\", "\\\\").replace(q, "\\" + q)
        text = text.replace("\r", "\\r").replace("\n", "\\n")
        return q + text + q
    return _JS_LITERAL.sub(one, js)


def _localize_text(html: str, lang: str) -> str:
    total = (r"{n} items · {size}" if lang == "en"
             else r"{n} mục · {size}")
    html = re.sub(r"共\s*(\d+)\s*项\s*·\s*([^<\n]+)",
                  lambda m: total.format(n=m.group(1), size=m.group(2).strip()),
                  html)
    for zh_text, trs in sorted(_index.items(), key=lambda kv: len(kv[0]), reverse=True):
        if zh_text in html:
            html = html.replace(zh_text, trs[0] if lang == "en" else trs[1])
    return html


def localize_html(html: str, lang: str = "") -> str:
    """翻译页面文本；script 内只翻译完整字符串，不碰动态拼接。"""
    lang = norm_lang(lang or _current)
    if lang == "zh":
        return html
    out = []
    pos = 0
    for m in _SCRIPT_BLOCK.finditer(html):
        out.append(_localize_text(html[pos:m.start()], lang))
        out.append(m.group(1) + _localize_js(m.group(2), lang) + m.group(3))
        pos = m.end()
    out.append(_localize_text(html[pos:], lang))
    return "".join(out)


def js_lang_table(lang: str) -> str:
    """给前端用的短语表（本地生成的 toast / 动态 DOM 文案）。"""
    import json
    lang = norm_lang(lang)
    if lang == "zh":
        return "{}"
    data = {zh: (en if lang == "en" else vi) for zh, (en, vi) in _index.items()}
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


# 4.31 TOTP admin UI
CATALOG.setdefault('我的两步验证', ('我的两步验证', 'My two-factor authentication', 'Xác thực hai yếu tố của tôi'))
CATALOG.setdefault('为当前管理员账号绑定 TOTP 动态码（Google Authenticator / Microsoft Authenticator）。', ('为当前管理员账号绑定 TOTP 动态码（Google Authenticator / Microsoft Authenticator）。', 'Bind a TOTP code to this admin account (Google Authenticator / Microsoft Authenticator).', 'Liên kết mã TOTP với tài khoản quản trị này (Google Authenticator / Microsoft Authenticator).'))
CATALOG.setdefault('状态', ('状态', 'Status', 'Trạng thái'))
CATALOG.setdefault('已启用', ('已启用', 'Enabled', 'Đã bật'))
CATALOG.setdefault('未启用', ('未启用', 'Not enabled', 'Chưa bật'))
CATALOG.setdefault('请用验证器导入下面密钥或 URI，然后输入 6 位动态码启用。', ('请用验证器导入下面密钥或 URI，然后输入 6 位动态码启用。', 'Import the secret or URI below into your authenticator, then enter the 6-digit code to enable.', 'Nhập khóa hoặc URI bên dưới vào ứng dụng xác thực, sau đó nhập mã 6 chữ số để bật.'))
CATALOG.setdefault('复制密钥', ('复制密钥', 'Copy secret', 'Sao chép khóa'))
CATALOG.setdefault('生成密钥', ('生成密钥', 'Generate secret', 'Tạo khóa'))
CATALOG.setdefault('启用', ('启用', 'Enable', 'Bật'))
CATALOG.setdefault('停用', ('停用', 'Disable', 'Tắt'))
CATALOG.setdefault('密钥已生成，请在验证器中导入', ('密钥已生成，请在验证器中导入', 'Secret generated. Import it into your authenticator.', 'Đã tạo khóa. Hãy nhập vào ứng dụng xác thực.'))
CATALOG.setdefault('请输入 6 位动态码', ('请输入 6 位动态码', 'Enter the 6-digit code', 'Nhập mã 6 chữ số'))
CATALOG.setdefault('两步验证已启用', ('两步验证已启用', 'Two-factor authentication enabled', 'Đã bật xác thực hai yếu tố'))
CATALOG.setdefault('两步验证已停用', ('两步验证已停用', 'Two-factor authentication disabled', 'Đã tắt xác thực hai yếu tố'))
CATALOG.setdefault('停用前请输入当前动态码', ('停用前请输入当前动态码', 'Enter the current code before disabling', 'Nhập mã hiện tại trước khi tắt'))
CATALOG.setdefault('确定停用两步验证？', ('确定停用两步验证？', 'Disable two-factor authentication?', 'Tắt xác thực hai yếu tố?'))
CATALOG.setdefault('已复制', ('已复制', 'Copied', 'Đã sao chép'))
CATALOG.setdefault('复制失败', ('复制失败', 'Copy failed', 'Sao chép thất bại'))

CATALOG.setdefault('两步验证码（未启用可留空）', ('两步验证码（未启用可留空）', 'Two-factor code (leave empty if not enabled)', 'Mã hai yếu tố (để trống nếu chưa bật)'))

CATALOG.setdefault('设置已保存', ('设置已保存', 'Settings saved', 'Đã lưu cài đặt'))
CATALOG.setdefault('验证审计链', ('验证审计链', 'Verify audit chain', 'Xác minh chuỗi kiểm toán'))
CATALOG.setdefault('审计链完整', ('审计链完整', 'Audit chain intact', 'Chuỗi kiểm toán toàn vẹn'))
CATALOG.setdefault('审计链异常', ('审计链异常', 'Audit chain broken', 'Chuỗi kiểm toán bị hỏng'))
CATALOG.setdefault('验证失败', ('验证失败', 'Verification failed', 'Xác minh thất bại'))
CATALOG.setdefault('管理后台', ('管理后台', 'Admin console', 'Bảng quản trị'))
# rebuild index after late 2FA keys
_index = {}
for _k, _v in CATALOG.items():
    zh, en, vi = _v
    _index.setdefault(zh, (en, vi))
