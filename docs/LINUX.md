# Linux 原生版（1.5.2rc1，预发布）
Windows 继续使用同一源码和原有 EXE 构建脚本；Linux 发布为独立的 x86_64 ELF 程序目录，不依赖 Wine，不修改系统 Python。Linux 提供 PyInstaller onedir tar.gz 与真正的 AppImage Type 2 两种包（同一原生 ELF，不依赖 Wine）。

## 使用
**AppImage（推荐桌面用户）**：给 TelegramVideoDownloader-<version>-x86_64.AppImage 执行权限（文件属性或 chmod +x），双击或在终端执行，使用 --version 或 --self-test 自检。普通运行需要 FUSE；若发行版没有 FUSE 2，可通过 APPIMAGE_EXTRACT_AND_RUN=1 ./TelegramVideoDownloader-<version>-x86_64.AppImage 启动（从包内解压后执行，无需安装系统包）。AppImage 使用发行版本机 Fontconfig/FreeType/Expat/HarfBuzz，避免较旧打包字体库解析新版 KDE 字体配置时发生兼容警告。

**tar.gz（备用/便携目录）**：
解压后进入 telegram-video-downloader 目录，执行 ./telegram-video-downloader。请保留同目录的 _internal 文件夹；不能只复制单独 ELF。先用 ./telegram-video-downloader --self-test 检查资源、Qt 界面和后台线程（临时合成数据、无真实账号、退出自动清理）。--version 显示版本号。

Fedora KDE 和 Ubuntu KDE 可使用 Qt Wayland（QT_QPA_PLATFORM=wayland）；若旧驱动的原生 Wayland 出现兼容问题，可单次用 QT_QPA_PLATFORM=xcb 启动。没有系统托盘时，关闭主窗口会安全退出，不会把程序隐藏到无法打开的地方。XDG Downloads 的实际位置由 user-dirs.dirs 确定。

## 依赖和安全边界
- Telegram 的代理仍默认 SOCKS5 127.0.0.1:7890；按自己的代理设置检查，不自动修改代理。
- 系统 FFmpeg/FFprobe（需 libx265 支持）用于上传前无损重封装和 H.265 压缩；Linux “检测系统 FFmpeg”只检测，不私自安装系统包。Ubuntu 可通过发行版 APT 安装 ffmpeg；Fedora 可使用其适用软件源安装完整 FFmpeg。可手选任意原生 FFmpeg 可执行文件。
- API Hash 与 OpenList 密码由 Linux Secret Service 或受支持的 KDE Wallet 安全后端保存。应在桌面登录会话启动并解锁钱包。如果没有安全后端，程序会明确提示，不降级为明文文件；下载器不会自动安装或重置钱包。
- 私有 OpenList v4.2.3 使用官方 Linux amd64 包，SHA256 校验通过后只提取唯一 ELF。选择 15444–15463 独立本地监听端口，必须确认监听由本程序启动的进程持有；不接管其他 OpenList，不访问外部地址或重定向，不改系统服务。停止/退出只结束本程序所启动的进程。云盘默认禁用，需用户重新授权并显式测试挂载。

## Linux 用户数据
- XDG_DATA_HOME/telegram-video-downloader（默认 ~/.local/share/telegram-video-downloader）：SQLite、Telegram session、OpenList/tools、上传临时数据。
- XDG_CONFIG_HOME/telegram-video-downloader（默认 ~/.config/telegram-video-downloader）：config.json。
- XDG_STATE_HOME/telegram-video-downloader（默认 ~/.local/state/telegram-video-downloader）：app.log。
- 视频存放在实际下载目录/Telegram Video Downloader，或用户自行选择；压缩文件在源视频同目录的唯一临时文件中构建、验证，再安全提交。同名不同扩展目标已存在或源文件变化时，拒绝覆盖。

Windows 的 LOCALAPPDATA 原配置、旧文件路径与凭据管理器完全保留；本版不会复制/共用 Windows session、数据库或 OpenList 凭据。若后续需要迁移历史，请先停止双端并备份、核实文件路径映射和账号授权，不要直接双写 SQLite。

## 开发与维护
使用独立 Python 3.11–3.13（建议 3.13），依据 requirements-dev.txt 安装依赖，执行 python -m pytest。Linux 打包调用 TVD_PYTHON=/path/to/venv/bin/python ./build-linux.sh；输出 work/linux-build 的 tar.gz 与 SHA256。需要本机 Qt 依赖、FFmpeg；在 Linux 上原生构建，不能跨用 Windows EXE。

AppImage 构建：先运行 build-linux.sh，再使用相同 TVD_BUILD_DIR 运行 ./build-appimage.sh。可通过 TVD_APPIMAGETOOL 指向已下载的官方 1.9.1 x86_64 工具；脚本固定校验其 SHA256，并抽取和校验其内部 Type 2 runtime，不使用未固定的在线 runtime。生成 zstd SquashFS、检查真正 Type 2 格式及空更新元数据、执行打包 GUI 自检；输出 AppImage 与 SHA256。仅 AppImage 副本移除四种字体栈库（Fontconfig、FreeType、Expat、HarfBuzz）；保留其他 Qt/Python 库及原 onedir 文件。请勿跨架构构建或随意删移其他动态库。官方工具来源：https://github.com/AppImage/appimagetool/releases/expanded_assets/1.9.1 。
