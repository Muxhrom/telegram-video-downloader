# 架构说明

## 进程与线程

程序只有一个桌面进程，Qt 主线程负责界面。三个后台工作线程各自维护独立的 asyncio 事件循环：

- `TelegramWorker`：登录、群聊列表、媒体扫描、下载队列和新增消息监听。
- `UploadWorker`：FFmpeg 标准化、OpenList 生命周期、WebDAV 查重/上传/校验。
- `CompressionWorker`：H.265 压缩、FFprobe 校验、压缩队列和上传原文件暂存。

界面通过 Qt Signal 与工作线程交换普通字典和标量。Telegram 的 64 位聊天 ID 使用 `Signal(object)` 传递，避免 Qt 32 位整数截断。

## 核心模块

- `main.py`：创建数据目录、日志、Qt 应用和主窗口。
- `paths.py`：集中定义用户数据、下载目录和工具目录。
- `config.py`：非秘密设置的 JSON 读写。
- `credentials.py`：通过 Windows keyring 或 Linux Secret Service/KDE Wallet 保存 API Hash 和 OpenList 密码。
- `storage.py`：SQLite 表结构与下载/上传/自动规则记录。
- `library.py`：聊天和视频缓存、分页位置、下载任务、云端清单及改名记录。
- `cloud_catalog.py`：根据可信上传记录、稳定标识或同名线索分级匹配云端文件。
- `cloud_ui.py`：云端清单、疑似匹配确认和改名实测入口。
- `telegram_service.py`：Telethon 登录、筛选分页、下载和自动监听。
- `upload_service.py`：FFmpeg、WebDAV 队列和远端校验。
- `compression_service.py`：H.265 压缩等级、进度、失败保护和重启恢复。
- `openlist_manager.py`：OpenList 安装、配置、启动、停止和端口选择。
- `ui.py`：主界面、登录和下载管理。
- `upload_ui.py`：云盘设置和上传管理。

## Telegram 数据流

1. 启动前检测 `127.0.0.1:7890`。
2. Telethon 只使用 SOCKS5 代理建立连接。
3. 历史扫描分别使用 Video、RoundVideo 与 Document 服务端筛选。
4. 结果以聊天 ID 和消息 ID 去重后逐批写入 SQLite 并发送到界面；重启和切换聊天先读取缓存。
5. 大文件使用 `parallel_download.py` 经 Telethon 公开的 `iter_download` 同时读取 4 个对齐区段，写入同一 `.part` 的互不重叠区域；小文件使用 `download_media`。仅在区段全部完整后原子改名并写入 SQLite。
6. 开启自动规则后，新消息事件复用同一媒体识别与下载流程。

切换群聊会取消旧扫描。FloodWait 会保留已有结果并按 Telegram 指示等待。
打开已有缓存的聊天只查询缓存最新消息之后的媒体；历史消息编辑或删除由用户手动点击“重新核对历史”处理。

## 上传数据流

1. 启动后读取已完成下载与云端清单；云盘缺失而本地仍在的文件按设置进入上传队列。新下载也按设置进入队列。
2. FFmpeg 使用 `-c copy` 写入临时 staging 文件。
3. WebDAV 依次执行 PROPFIND、MKCOL 和 PUT。
4. 新上传文件名包含聊天 ID 和消息 ID。可信上传路径或新标识可直接确认，旧同名文件仅标为疑似；任何目标路径已存在但大小不同均暂停，绝不覆盖。
5. PUT 完成后重新查询远端大小，一致后才记录完成并清理 staging。
6. 程序不提供删除云端视频的操作。旧云端视频改名仅在用户预览、临时小文件实测和逐项选中后执行。

## 压缩数据流

1. 手动或自动压缩任务进入单文件压缩队列。
2. FFprobe 读取时长和视频流，FFmpeg 使用 libx265、CRF 20/24/28 和 playable stream 映射。
3. 输出写入 compression_staging，校验成功且体积变小后原子替换本地文件。
4. 下载记录保持 completed，压缩记录保存原始和当前文件信息；失败时不删除原视频。
5. 上传未完成时先暂存原文件，云端上传原始版本，本地保留压缩版本。

OpenList、FFmpeg 工具下载和 WebDAV 客户端均设置 `trust_env=False` 或清除代理环境；Telegram 代理与云盘直连边界不可混用。

## 持久化结构

用户数据根目录是 `%LOCALAPPDATA%\TelegramVideoDownloader`。

SQLite 主要包含：

- `auto_rules`：群聊、启用状态、目录和启用时间。
- `downloads`：聊天 ID、消息 ID、最终路径、大小和状态。
- `uploads`：源路径、处理后名称、远端路径、大小、ETag、优先级和状态。
- `compression_records`：原始路径/大小、当前路径/大小、压缩等级、节省比例、临时文件和状态。
- `library_chats` / `library_videos` / `library_state`：上次聊天、视频元数据、分页位置和云端上次核对时间。
- `download_tasks`：下载队列、优先级和上次状态。
- `cloud_inventory` / `cloud_renames`：已核对的云端文件清单与旧文件改名映射。

本地文件存在状态是派生信息。删除本地视频不会删除已验证的云端上传记录。

## 扩展新功能

- 新媒体类型：修改 `TelegramWorker._video_info` 并增加 `test_media_detection.py`。
- 新下载状态：同步修改工作线程、主表标签和下载管理窗口。
- 新上传阶段：扩展 `UploadWorker._process_job`、SQLite 状态和上传管理界面。
- 新设置项：先扩展 `AppConfig`，再接入设置界面；秘密不得写入 `config.json`。
- 数据库字段变更：增加向后兼容迁移，不能假设用户数据库为空。
