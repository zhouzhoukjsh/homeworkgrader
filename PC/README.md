<div align="center">
  <img src="assets/app_icon.png" width="92" alt="">
  <h1>ZhouSys作业批改<br>HomeworkGrader</h1>
  <p>批量选图　逐题批改　手机上传</p>
  <p>
    <img alt="platform" src="https://img.shields.io/badge/Windows%20%7C%20macOS%20%7C%20Linux-16A05A?style=flat-square">
    <img alt="python" src="https://img.shields.io/badge/Python-3.8%2B-16A05A?style=flat-square">
    <img alt="pyqt5" src="https://img.shields.io/badge/PyQt5-5.15-16A05A?style=flat-square">
  </p>
</div>

在电脑上AI批改作业


## 功能

| 模块 | 功能 |
| :--- | :--- |
| **选图与切换** | 一次可选多张作业图片（也可由已配对的手机上传）；「上一张」「下一张」切换，显示正在批改的照片并可一键跳转 |
| **批改结果** | 正确、错误、未作答、不清晰；错误题直接显示解析|
| **备注与重发** | 向AI提供提示；题目不清时在备注区补写正确答案后重新发送，AI 重新批改该题并输出完整结果 |
| **批量发送** | 支持多张图片同时发送 |
| **照片放大** | 点击图片打开放大窗口：滚轮以鼠标位置为中心缩放、按住左键拖动、双击还原 |
| **批改过程** | 所有照片按顺序显示步骤、思考、完成与过程图片|
| **手机上传** | 局域网内监听，手机请求配对时弹窗确认；上传的照片直接进入当前批改列表 |

## 运行

### 直接安装运行

| 系统 | 说明 |
| :--- | :--- |
| Windows | `homeworkgrader_X.X.X_setup.exe`|
| Debian-Linux | `homeworkgrader_X.X.X_setup.deb`|

### 脚本运行

| 项 | 说明 |
| :--- | :--- |
| 依赖 | Python 3.8 及以上、PyQt5 5.15 及以上（`pip install -r requirements.txt`） |
| Linux / macOS | `./start.sh` |
| Windows | `start.bat` |
| 命令行 | `python main.py` |

## 使用方法

图片识别与批改由外部批改AI完成，请完成以下准备：
- 提供本地agent`./aidocs`目录
- 在本软件上传图片并发送批改数据
- 向agent下达开始批改的指令
- 可以为agent创建技能(skill)或专家(expert)

## 数据目录

| 系统 | 位置 |
| :--- | :--- |
| Windows | `%APPDATA%\HomeworkGrader` |
| macOS | `~/Library/Application Support/HomeworkGrader` |
| Linux | `~/.local/share/HomeworkGrader` |

| 文件或目录 | 说明 |
| :--- | :--- |
| `state.json` | 当前图片列表、备注、任务号、批改结果 |
| `exchange/pending/` | 待批改任务 `task_<任务号>.json` 与图片副本 |
| `exchange/done/` | 批改结果 `result_<任务号>.json`（AI 写回，逐题更新，`done` 标记是否完成） |
| `exchange/archive/` | 已完成的任务、旧批任务与旧过程流水 |
| `exchange/logs/progress.jsonl` | 全局批改过程流水（步骤、思考、图片、完成） |
| `exchange/logs/images/` | 过程图片 |
| `phone_uploads/` | 手机上传的原图（按批次分目录） |
| `pc_device.json`、`phone_devices.json` | 本机标识与已配对手机 |


## 手机上传

与手机版在同一局域网时可用，端口 `33222`（UDP 发现 + TCP 配对、上传、查询、取图）。帧格式为 4 字节大端无符号长度加 UTF-8 JSON，单帧上限 12 MB；只在 RFC1918 私有网段工作并校验源地址，本机回环地址同样放行

| 消息 | 说明 |
| :--- | :--- |
| 发现 | 手机 UDP 广播 `discover`（255.255.255.255 与子网广播），电脑单播回 `discover`（`role: pc`） |
| 配对 | TCP `pair` → 电脑弹窗确认后回 `pair_ok`（含 `token`），拒绝或 60 秒未确认回 `pair_deny` |
| 上传 | TCP `upload`（`batch`、`name`、`note`、`recheck`、`data` 为 JPEG 的 base64）→ `upload_ok`（含 `task_id`） |
| 查询 | TCP `results`（`tasks` 与可选的 `since` 行号）→ `results_ok`（各任务结果、过程总行数、新增过程条目） |
| 取图 | TCP `image`（过程图片文件名）→ `image_ok`（图片 base64） |

- 手机请求配对时电脑弹出确认窗，允许后双方保存令牌
- 收到手机照片（含共用备注）直接加入批改列表；新批次会换掉当前批并归档旧任务与旧过程
- 同批同名重发按「重新批改」处理


## 说明

- 图片识别与批改由外部批改AI完成；本程序负责界面、任务交换与手机上传。
- 本程序由 AI 生成。
