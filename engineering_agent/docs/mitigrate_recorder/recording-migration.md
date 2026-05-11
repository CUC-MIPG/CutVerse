# 录制模块迁移文档（Electron + Vite）

本文档面向：你要把旧项目里的**视频录制**与**鼠标键盘录制（输入轨迹）**迁移到一个新的 `electron + vite` 架构项目中。  
你会自己处理 IPC 接线与 UI，本篇重点是：**录制部分的接口、数据/文件产物、关键行为与依赖说明**。

---

## 1. 模块边界与整体链路

录制模块在旧项目里的结构可以抽象为：

- **视频录制（Video Recorder）**
  - 核心服务：`frontend\src\features\recorder/recorder-service.ts`（`RecorderService`）
  - 负责：启动/停止 FFmpeg、维护录制状态、枚举屏幕源、输出 `.mkv`，并（可选）把输入录制产生的加密 SRT 附加进视频文件。

- **输入录制（Input Recorder）**
  - 核心：`frontend\src\features\recorder/input-listener.ts`（`InputListener`）
  - 负责：全局键盘/鼠标事件采集（`uiohook-napi`）、写入两个文件：
    - `action_trace_*.txt`：可读文本日志
    - `input_log_*.srt`：**加密**的 SRT（兼容 Python 端解密/解析的约定）

> 重要：当前视频录制的 FFmpeg 参数使用了 `gdigrab`（Windows 桌面抓取），因此**视频录制实现本质上是 Windows-only**。如果新项目要跨平台，需要替换 FFmpeg 输入源（例如 macOS `avfoundation`、Linux `x11grab/wayland` 等）。

---

## 2. 文件产物与保存位置约定

### 2.1 保存目录（统一）

视频与输入录制都默认创建并写入：

- `~/Downloads/record_save`

### 2.2 视频文件（Video）

- **扩展名**：`.mkv`
- **命名**：`{title}-{HH-MM-SS}.mkv`（title 会做简单清洗；未传 title 时用 `Recording`）
- **编码**：H.264（`libx264`），30fps，输出会把画面缩放到宽度 1920（高度按比例计算）

### 2.3 输入文件（Input）

输入录制停止后会产出两类文件（路径会作为 stop 返回值的一部分）：

- `action_trace_*.txt`
  - 包含录制时间、屏幕信息、以及按时间顺序的事件记录
- `input_log_*.srt`
  - 第一行是 key（用于解密/解析）
  - 后续是加密 payload（包含屏幕信息、metadata、以及事件序列）

### 2.4 “把输入 SRT 附加到 MKV” 的行为

停止视频录制时，如果拿到了 `input_log_*.srt`，会尝试用 FFmpeg 把该文件作为 attachment 写入 MKV：

- 仅附加 **加密 SRT**（不附加 txt）
- 通过 `-attach` + `mimetype=application/x-subrip` 写入
- 成功后会删除原始 `.srt`（附件已经进 MKV）

---

## 3. 视频录制接口（建议你在新项目里对外暴露）

旧项目里视频录制对外主要有以下“概念接口”。你在新项目里可以用 IPC / 自己的 service layer 做等价映射。

### 3.1 `refreshSources()`: 刷新屏幕源列表

- **作用**：枚举可录制屏幕（Electron `desktopCapturer.getSources({ types: ['screen'] })`），生成带缩略图的 sources 列表。
- **返回结构**（概念）：

```ts
type RecorderSource = {
  id: string
  name: string
  thumbnail: string // dataURL
}
```

- **行为要点**
  - `thumbnailSize` 约为 `150x150`
  - 会尝试把 display 信息拼进 `name`（包含分辨率、是否 Primary）
  - 失败时回退为空数组

### 3.2 `startRecording(sourceId?: string, title?: string): Promise<boolean>`

- **输入**
  - `sourceId`：可选。未传时会自动选择“主屏”或第一个 screen source。
  - `title`：可选。用于文件名前缀、视频 metadata（title / recording_time）。
- **返回**
  - `true`：成功启动录制（注意：以 FFmpeg stderr 出现 `frame=/fps=/time=` 作为启动判定）
  - `false`：已在录制中 / 无可用 source / 其他异常
- **副作用**
  - 启动 FFmpeg 子进程（并注册到进程管理器，id：`ffmpeg-recorder`）
  - `currentRecording` 会被设置：

```ts
type RecordingInfo = {
  isRecording: boolean
  duration: number // 秒
  filePath?: string
  startTime?: Date
  isStopping?: boolean
  stopComplete?: boolean
}
```

  - 每秒刷新一次 `duration`
  - **同时启动输入录制**（调用 `InputListener.startRecording()`；失败会 warn，但不会阻断视频录制）
  - 自动最小化窗口（排除 recording-control window）
  - 可选：创建录制控制悬浮窗（`RecordingControlWindow.create()`）

### 3.3 推荐使用的 stop：`initiateStopRecording(): { initiated: boolean; filePath?: string }`

旧项目的 stop 是“非阻塞”的：调用后立即返回，然后后台完成：

- 停止 FFmpeg（通过 process manager 发送 `q`，并有超时兜底）
- 停止输入录制并等待文件落盘
- 如果有 `.srt`，尝试 attach 进 `.mkv`
- 关闭悬浮窗、恢复被最小化的窗口
- 标记 stop 完成，并广播 stop-complete 事件

**返回结构（概念）**：

```ts
{ initiated: true, filePath?: string }
// 或 { initiated: false } 代表未在录制 / 已在 stopping
```

### 3.4 stop 状态查询：`getStopStatus()`

用于 UI 做“Stopping...”态的轮询。

```ts
{ isStopping: boolean; stopComplete: boolean; filePath?: string }
```

### 3.5 stop 完成事件（强烈建议新项目保留）

旧项目会向所有 renderer 广播：

- 事件名：`recording-stop-complete`
- payload（概念）：

```ts
{ filePath?: string; success: boolean; error?: string }
```

此外还会在 stop 刚开始时给出“stop initiated”信号（用于 UI 立即反馈）。

---

## 4. 输入录制接口（鼠标键盘）

输入录制主要是 `InputListener` 的 3 个接口：start/stop/status。

### 4.1 `startRecording(): Promise<{ srtPath: string; txtPath: string }>`

- **权限**：Windows 下需要管理员权限以捕获全局输入
  - 如果没有权限，会弹窗提示并尝试用 `sudo-prompt` 触发 UAC 以管理员权限重启应用
  - 用户拒绝或提权失败会抛错
- **成功后会做**
  - 创建 `record_save` 目录
  - 初始化两个输出文件（写 header）
  - 生成 Fernet 加密 key（为兼容 Python 端，包含“处理过的 key”写入 SRT 第一行）
  - `uIOhook.start()` 开始监听
  - 记录屏幕信息与 metadata

### 4.2 `stopRecording(): { srtPath: string; txtPath: string } | null`

- **返回**
  - 未在录制：返回 `null`
  - 正在录制：立即返回 `{srtPath, txtPath}`，并在后台异步完成 flush/close
- **关键行为（迁移时必须知道）**
  - **不会调用 `uIOhook.stop()`**：代码里明确说明 Windows 下调用 stop 可能导致应用卡死，因此采用“停止处理事件 + 等进程退出时清理”的策略。

### 4.3 `isRecordingActive(): boolean`

返回内部 `isRecording` 标记，用于 UI 判断是否正在采集输入。

---

## 5. “安全桌面 / UAC”场景的处理（录制暂停/恢复）

视频录制服务里有一个定时监控（约 500ms）：

- 当 `desktopCapturer.getSources({ types: ['screen'] })` 不可用（例如 UAC/安全桌面切换）：
  - 如果正在录制：对 FFmpeg 发送 `SIGSTOP` 暂停
  - 同时把输入录制标记为非录制（仅标记）
- 当桌面恢复可用：
  - 对 FFmpeg 发送 `SIGCONT` 恢复
  - 恢复输入录制标记

> 注意：Windows 下 `SIGSTOP/SIGCONT` 对子进程的行为受实现影响；迁移后建议你在新项目里做一次实际验证。

---

## 6. 依赖与打包要点（迁移最容易踩坑的部分）

### 6.1 NPM 依赖（录制相关）

- 视频录制：
  - `fluent-ffmpeg`
  - `ffmpeg-static`
  - `ffprobe-static`
- 输入录制：
  - `uiohook-napi`
  - `sudo-prompt`
  - `fernet`
- 若你保留 HTTP API（可选）：
  - `express`
  - `cors`

### 6.2 FFmpeg/FFprobe 二进制在“打包后”如何找到

旧项目的逻辑是：

- **开发环境**：优先从 pnpm 的 `.pnpm` 结构找 `ffmpeg.exe/ffprobe.exe`，找不到再尝试 `require('ffmpeg-static')` / `require('ffprobe-static').path`，再不行尝试系统 PATH
- **打包后**：优先找 `process.resourcesPath/ffmpeg.exe` 与 `process.resourcesPath/ffprobe.exe`

因此迁移到新项目时，你要二选一：

- **策略 1（保持一致）**：在 electron-builder 里用 `extraResources` 把 `ffmpeg.exe/ffprobe.exe` 拷到 resources 根目录  
- **策略 2（更轻量）**：修改“打包后逻辑”，也走 `ffmpeg-static/ffprobe-static`（不依赖 extraResources）

### 6.3 Windows-only：FFmpeg 输入源 `gdigrab`

当前录制参数类似：

- `-f gdigrab -i desktop -draw_mouse 1 -framerate 30 ...`

如果你未来要 macOS/Linux：

- 需要替换抓屏输入源与设备参数（这不在本文档范围内，但你要提前在新项目里做平台分支）。

---

## 7. 最小迁移建议（只搬录制，不搬 IPC）

你说 IPC 自己处理，那推荐你在新项目里封装出两个 service：

- `VideoRecorderService`
  - `refreshSources(): Promise<RecorderSource[]>`
  - `startRecording(sourceId?: string, title?: string): Promise<boolean>`
  - `initiateStopRecording(): { initiated: boolean; filePath?: string }`
  - `getStopStatus(): { isStopping: boolean; stopComplete: boolean; filePath?: string }`
  - `onStopComplete(cb)`：订阅 stop 完成事件（你可以用 IPC 广播或 event emitter）

- `InputRecorderService`
  - `startRecording(): Promise<{ srtPath: string; txtPath: string }>`
  - `stopRecording(): { srtPath: string; txtPath: string } | null`
  - `isRecordingActive(): boolean`

这样你可以把 UI / IPC 绑定到这些“稳定接口”上，录制实现内部怎么变都不影响上层。

---

## 8. 验收清单（迁移完成后你应该验证）

- **视频录制**
  - 能枚举屏幕源，缩略图能显示
  - `startRecording()` 后产生 `.mkv`
  - `initiateStopRecording()` 立即返回，后台最终产生 stop-complete 信号
  - 视频文件可播放，分辨率符合预期（宽 1920 等比缩放）

- **输入录制**
  - 首次启动能正确处理管理员权限（用户拒绝时有可理解的错误）
  - stop 后能生成 `action_trace_*.txt`
  - stop 后 SRT 文件要么存在，要么已成功附加进 MKV（取决于你是否保留 attach 行为）

- **组合行为**
  - stop 后窗口恢复（如果你保留了“自动最小化/恢复”）
  - UAC/安全桌面切换时录制不会崩溃（暂停/恢复行为可接受）


