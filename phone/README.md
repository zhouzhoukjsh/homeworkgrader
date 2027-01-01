<div align="center">
  <img src="app/src/main/res/mipmap-xxhdpi/ic_launcher.png" width="92" alt="">
  <h1>ZhouSys作业批改<br>HomeworkGrader</h1>
  <p>拍照选图　配对上传　逐题批改</p>
  <p>
    <img alt="platform" src="https://img.shields.io/badge/Android-7.0%2B-16A05A?style=flat-square">
    <img alt="kotlin" src="https://img.shields.io/badge/Kotlin-1.9-16A05A?style=flat-square">
    <img alt="lan" src="https://img.shields.io/badge/LAN-on%20premises-93A0B3?style=flat-square">
  </p>
</div>

在手机上配对电脑用AI批改作业


## 功能

| 模块 | 功能 |
| :--- | :--- |
| **选图** | 点「选择图片」可选「拍照」或「从相册选择」（相册可多选，最多 20 张），照片压缩为长边 1600 的 JPEG。「上一张」「下一张」切换，显示正在批改的照片并可一键跳转  |
| **备注与重发** | 向AI提供提示；题目不清时在备注区补写正确答案后重新发送，AI 重新批改该题并输出完整结果 |
| **上传与批改** | 支持多张图片同时发送，电脑端创建任务交给 AI 批改 |
| **批改结果** | 正确、错误、未作答、不清晰；错误题直接显示解析 |
| **照片放大** | 点击图片进入放大页：双指缩放、单指拖动、双击还原，底部显示缩放百分比 |
| **批改过程** | 所有照片按顺序显示步骤、思考、完成与过程图片 |
| **配对电脑** | 自动搜索同一局域网里的电脑版，点「配对」并在电脑上点「允许」；配对后顶部显示电脑名称与地址 |

## 安装

| 项 | 说明 |
| :--- | :--- |
| 安装包 | `homeworkgrader-1.0.0.apk` |
| 包名 | `com.zhousys.homeworkgrader` |
| 版本 | 1.0.0（versionCode 1） |
| 系统 | Android 7.0（API 24）及以上，targetSdk 36 |

## 源码编译

| 项 | 版本 |
| :--- | :--- |
| JDK | 17 及以上 |
| Android SDK | compileSdk 36、build-tools 36，platform-tools |
| Gradle | 工程自带 Wrapper（8.7），无需另行安装 |

构建前按本机环境设置 `ANDROID_HOME`（或在工程根目录建 `local.properties` 写 `sdk.dir=...`），然后：

```bash
./gradlew assembleDebug
# 产物 app/build/outputs/apk/debug/app-debug.apk
```

构建完成后可执行 `./gradlew --stop` 释放 Gradle 守护进程。

## 使用方法

- 打开电脑版（监听 `33222`），确认手机与电脑在同一个局域网
- 手机点击顶部配对提示，选择对应电脑，在电脑弹窗上点击「允许」
- 上传图片并批改

## 数据

| 项 | 位置 |
| :--- | :--- |
| 配对与偏好 | SharedPreferences `hw_grader`（`phone_id`、`pc_ip`、`pc_port`、`pc_id`、`pc_name`、`pc_token`、`pc_paired_at`、`dark_mode`） |
| 界面状态 | `filesDir/state.json`（图片列表、当前序号、备注、批次） |
| 本地照片 | `filesDir/images/`（压缩后的 JPEG），拍照临时文件 `filesDir/camera/` |
| 过程图片缓存 | `cacheDir/process/` |

## 手机上传

与电脑版 `app/lanshare.py` 一致，端口 `33222`；帧格式为 4 字节大端无符号长度加 UTF-8 JSON，单帧上限 12 MB。

| 消息 | 说明 |
| :--- | :--- |
| 发现 | 手机 UDP 广播 `discover`（255.255.255.255 与子网广播），电脑单播回 `discover`（`role: pc`） |
| 配对 | TCP `pair` → 电脑弹窗确认后回 `pair_ok`（含 `token`），拒绝或 60 秒未确认回 `pair_deny` |
| 上传 | TCP `upload`（`batch`、`name`、`note`、`recheck`、`data` 为 JPEG 的 base64）→ `upload_ok`（含 `task_id`） |
| 查询 | TCP `results`（`tasks` 与可选的 `since` 行号）→ `results_ok`（各任务结果、过程总行数、新增过程条目） |
| 取图 | TCP `image`（过程图片文件名）→ `image_ok`（图片 base64） |

- 只在 RFC1918 私有网段工作，收到的包校验源地址；本机回环地址同样放行（供 Genymotion 等 NAT 模拟器联调）
- 同一批照片共用一个 `batch`；电脑收到新 `batch` 换掉当前批，旧任务与旧过程归档
- 补写备注后重发同一张带 `recheck`，电脑端保留旧结果，手机显示「重新批改中」

## 说明

- 本程序由 AI 生成。
