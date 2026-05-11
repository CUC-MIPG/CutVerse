# 工作流创建流程文档

本文档详细说明基于Dify的平台中完整的工作流创建流程，包括前端显示、Electron录制功能、后端解析以及结果展示。

## 概述

工作流创建流程分为三个步骤：
1. **描述** - 用户提供任务描述和应用详情
2. **录制** - 用户录制屏幕操作过程（可选）
3. **分析** - 系统处理录制内容并创建工作流

## 架构组件

### 前端组件 (`frontend/web/`)

#### 创建应用弹窗
**位置**: `frontend/web/app/components/app/create-app-modal/index.tsx`

**主要功能**:
- 基于步骤的界面设计，带有进度指示器
- 多语言支持 (i18n)
- 应用图标选择器集成
- 实时进度监控
- 录制时的屏幕源选择

**UI流程**:
```typescript
const steps = ['Describe', 'Record', 'Analyze']
const stepDescriptions = [
  'Describe the agent you want to build.',
  'Record the process of operating the application.',
  'The agent will analyze the recorded process and learn to operate independently.'
]
```

#### 分步骤流程

**步骤1: 描述**
```typescript
// 创建应用所需的用户输入
interface AppDescriptionStep {
  description: string        // 任务描述（必填）
  appIcon: AppIconSelection  // 应用图标和背景
  appMode: 'workflow'        // 固定为工作流模式
}
```

**步骤2: 录制**
```typescript
// 录制状态管理
interface RecordingState {
  recordingState: 'idle' | 'recording' | 'recorded'
  availableScreens: RecorderSource[]  // 可用的录制屏幕
  selectedScreenId: string            // 选中的录制屏幕
  recordedFileInfo: {                // 存储的文件信息
    filePath: string
    file: File | null
    isElectronFile: boolean
  }
}
```

**屏幕选择界面**:
- 通过Electron API自动检测可用屏幕
- 显示屏幕缩略图供选择
- 支持主屏幕/副屏幕检测
- 屏幕检测刷新功能

**步骤3: 分析**
```typescript
// 分析进度跟踪
interface AnalysisStatus {
  status: 'Uploading' | 'Analyzing' | 'Completed' | 'Error'
  progress: number                    // 0-100百分比
  realTimeProgress: {                // 实时进度详情
    current_stepId: number
    total_action_num: number
    running: 'waiting' | 'running' | 'finished' | 'error'
    error_info?: string
  }
}
```

### Electron录制系统 (`electron-app/`)

#### 录制服务
**位置**: `electron-app/useit-electron-app/src/main/recorder-service.ts`

**核心功能**:
- 使用FFmpeg和gdigrab进行屏幕录制（Windows）
- 使用uiohook-napi捕获键盘和鼠标输入
- 多屏幕支持和屏幕源检测
- 加密输入日志保证安全性
- 录制期间的自动窗口管理

#### 录制配置
```typescript
// FFmpeg录制参数
const ffmpegArgs = [
  '-f', 'gdigrab',                    // Windows屏幕捕获
  '-draw_mouse', '1',                 // 显示鼠标光标
  '-framerate', '30',                 // 30帧录制
  '-i', 'desktop',                    // 捕获桌面
  '-vf', `scale=${targetWidth}:${targetHeight}`, // 缩放到1920x1080
  '-c:v', 'libx264',                  // H.264编码
  '-preset', 'ultrafast',             // 快速编码
  '-tune', 'zerolatency',            // 低延迟
  '-b:v', '10000k',                   // 10Mbps码率
  outputPath                          // MKV输出文件
]
```

#### 输入录制
- **安全性**: 使用Fernet加密记录输入日志
- **格式**: SRT字幕格式记录时间戳事件
- **集成**: 附加到视频文件作为元数据
- **捕获事件**:
  - 鼠标点击和移动
  - 键盘输入（带安全过滤）
  - 窗口焦点变化
  - 同步时间戳

#### 文件管理
```typescript
// 录制输出结构
interface RecordingOutput {
  videoFile: string        // ~/Downloads/record_save/Recording-HH-MM-SS.mkv
  inputLogs: {
    srtPath: string       // 加密的SRT文件包含输入事件
    txtPath: string       // 纯文本日志（用于调试）
  }
  metadata: {
    title: string         // 用户提供的标题
    timestamp: string     // ISO时间戳
    dimensions: string    // 屏幕分辨率
  }
}
```

#### 录制控制窗口
- **目的**: 录制期间的浮动控制窗口
- **功能**: 停止录制按钮、录制状态指示器
- **集成**: 通过IPC与主应用通信
- **自动管理**: 录制期间窗口最小化/恢复

### 后端集成

#### 视频上传API
**端点**: `POST /files/upload/workflow-video`

**前端实现**:
```typescript
// 上传服务配置
class UploadService {
  async uploadWorkflowVideo(
    file: File,              // 视频文件（MKV/MP4/WebM）
    appId: string,           // 步骤1中的应用ID
    onProgress?: (progress: number) => void
  ): Promise<UploadResponse>
}

// 支持的视频格式
const supportedFormats = [
  'video/mkv',              // Electron的主要格式
  'video/mp4',              // 备选格式
  'video/webm',             // Web格式
  'video/x-matroska'        // 标准MKV MIME类型
]
```

**上传响应**:
```typescript
interface UploadResponse {
  success: boolean
  preview_url?: string      // 预览视频URL
  graph_dir?: string        // 分析用的目录路径（优先）
  file_id: string          // 上传文件标识符
  storage_info: {
    provider: string        // 存储提供商（本地/S3等）
    path: string           // 存储路径
  }
}
```

#### Demo Parser服务
**目的**: 分析录制的工作流并生成自动化逻辑

**分析启动**:
```typescript
// Demo parser分析请求
interface DemoParserAnalyzeRequest {
  video_url?: string           // 视频URL（如果没有graph_dir）
  graph_dir?: string           // 图形目录（首选方法）
  task_description: string     // 用户任务描述
  debug?: boolean             // 启用调试模式
  icon_domain?: string        // 图标识别域
  parser_domain?: string      // 解析器服务域
  prompt_software_name?: string // 目标软件名称
  sam_all?: boolean           // 启用SAM（分割任何模型）
  efs_domain?: string         // 存储EFS域
  llm_model?: string          // 分析用LLM模型
}
```

**API端点**:
- `POST /apps/{appId}/demo-parser/analyze` - 启动分析
- `GET /apps/{appId}/demo-parser/progress` - 获取进度
- `POST /apps/{appId}/demo-parser/trace` - 获取跟踪数据
- `POST /apps/{appId}/demo-parser/sync-graph` - 同步结果

#### 进度监控
```typescript
// 实时进度结构
interface ProgressResponse {
  status: string
  progress: {
    current_stepId: number      // 当前处理步骤
    total_action_num: number    // 总处理步骤数
    running: 'waiting' | 'running' | 'finished' | 'error'
    error_info?: string         // 失败时的错误详情
    start_time?: string         // 分析开始时间
    end_time?: string          // 分析完成时间
  }
}
```

**前端进度监控**:
```typescript
// 进度轮询实现
const startProgressMonitoring = useCallback(() => {
  const checkProgress = async () => {
    try {
      const response = await demoParserService.getAnalysisProgress(appId)
      const progress = response.progress
      
      // 根据进度状态更新UI
      if (progress.running === 'waiting') {
        setAnalysisStatus('Analyzing')
        setAnalysisProgress(10)
      } else if (progress.running === 'running') {
        // 计算进度百分比
        const progressPercentage = Math.min(
          Math.round((progress.current_stepId / progress.total_action_num) * 100), 
          99
        )
        setAnalysisProgress(progressPercentage)
      } else if (progress.running === 'finished') {
        setAnalysisStatus('Completed')
        setAnalysisProgress(100)
        stopProgressMonitoring()
      }
    } catch (error) {
      console.error('Failed to get progress:', error)
    }
  }
  
  // 每8秒轮询一次
  const progressInterval = setInterval(checkProgress, 8000)
  checkProgress() // 初始检查
}, [appId])
```

## 完整工作流流程

### 1. 初始设置
```typescript
// 应用创建流程
const handleNextStep = async () => {
  // 从描述生成应用名称
  const nameResponse = await generateAppName({ description })
  
  // 创建基本应用结构
  const app = await createApp({
    name: nameResponse.name,
    description,
    icon_type: appIcon.type,
    icon: appIcon.icon,
    mode: 'workflow'
  })
  
  setNewlyCreatedApp(app)
  setCurrentStep(2) // 进入录制步骤
}
```

### 2. 录制流程

#### 屏幕源检测
```typescript
// Electron IPC屏幕检测
const loadScreenSources = useCallback(async () => {
  const result = await callElectronAPI('get-screen-sources')
  if (result.success && result.sources) {
    setAvailableScreens(result.sources)
    // 自动选择主屏幕
    if (result.sources.length > 0) {
      setSelectedScreenId(result.sources[0].id)
    }
  }
}, [])
```

#### 录制启动
```typescript
// 通过Electron启动录制
const handleRecordButtonClick = async () => {
  setRecordingState('recording')
  
  // 检查录制状态
  const statusResult = await callElectronAPI('get-recording-status')
  
  // 启动新录制
  const startResult = await callElectronAPI('start-recording', {
    sourceId: selectedScreenId,
    title: appName
  })
  
  if (startResult.success) {
    // 录制启动成功
    console.log('Recording started successfully')
  }
}
```

#### 录制完成
```typescript
// 停止录制和文件处理
const stopRecording = useCallback(async () => {
  const stopResult = await callElectronAPI('stop-recording')
  
  if (stopResult.success) {
    // 等待文件处理
    await new Promise(resolve => setTimeout(resolve, 3000))
    
    // 通过Electron IPC读取文件
    const fileData = await callElectronAPI('readRecordedFile', filePath)
    
    // 转换为浏览器File对象
    const recordedFile = new File([blob], fileData.fileName, { 
      type: fileData.mimeType 
    })
    
    setRecordedFileInfo({
      filePath: fileData.filePath,
      file: recordedFile,
      isElectronFile: true
    })
  }
}, [])
```

### 3. 上传和分析

#### 视频上传过程
```typescript
const triggerUpload = useCallback(async (file: File) => {
  setCurrentStep(3)
  setAnalysisStatus('Uploading')
  
  // 上传视频文件
  const uploadResult = await uploadVideo(file)
  
  if (uploadResult) {
    setAnalysisStatus('Analyzing')
    
    // 启动demo parser分析
    const analyzeParams = {
      task_description: description,
      debug: false
    }
    
    // 优先使用graph_dir而非video_url
    if (uploadResult.graph_dir) {
      analyzeParams.graph_dir = uploadResult.graph_dir
    } else if (uploadResult.preview_url) {
      analyzeParams.video_url = uploadResult.preview_url
    }
    
    const analysisResult = await demoParserService.startAnalysis(
      appId, 
      analyzeParams
    )
    
    // 启动进度监控
    startProgressMonitoring()
  }
}, [appId, uploadVideo, description, startProgressMonitoring])
```

#### 分析结果集成
```typescript
// 使用分析结果最终创建应用
const handleFinalCreate = async () => {
  try {
    // 生成最终应用名称
    const nameResponse = await generateAppName({ description })
    
    // 使用生成的工作流更新应用
    await updateAppInfo({
      appID: app.id,
      name: nameResponse.name,
      description: description
    })
    
    // 导航到工作流编辑器
    onSuccess()
    onClose()
    getRedirection(isCurrentWorkspaceEditor, app, push, true)
  } catch (error) {
    notify({ type: 'error', message: 'Failed to create app' })
  }
}
```

## 错误处理和边界情况

### 录制错误
- **服务未运行**: 检查Electron录制服务状态
- **屏幕访问拒绝**: 处理UAC/安全限制
- **FFmpeg未找到**: 回退到系统FFmpeg或显示错误
- **文件大小限制**: 强制执行5GB最大文件大小

### 上传错误
- **网络问题**: 指数退避的重试机制
- **文件格式**: 仅接受MKV/MP4/WebM
- **身份验证**: Bearer token验证
- **存储限制**: 上传前检查配额

### 分析错误
- **服务不可用**: Demo parser服务健康检查
- **处理超时**: 长时间运行分析监控
- **解析失败**: 进度响应中的错误详情
- **资源限制**: 分析时的内存/CPU约束

## 安全考虑

### 输入日志安全
- **加密**: 所有输入日志使用Fernet加密
- **过滤**: 记录前过滤敏感数据
- **存储**: 处理后清理临时文件
- **访问**: 只有授权的分析服务才能解密

### 文件上传安全
- **类型验证**: MIME类型和扩展名检查
- **大小限制**: 强制文件大小限制
- **身份验证**: 上传需要Bearer token
- **存储**: 带访问控制的安全存储

### 数据隐私
- **临时存储**: 上传后清理录制文件
- **元数据清理**: 移除敏感信息
- **访问日志**: 记录上传和分析活动
- **保留**: 可配置的数据保留策略

## 配置和定制

### 录制设置
```typescript
// 可配置的录制参数
interface RecordingConfig {
  framerate: number          // 默认: 30 FPS
  bitrate: string           // 默认: '10000k'
  resolution: {             // 目标分辨率
    width: number           // 默认: 1920
    height: number          // 默认: 1080
  }
  format: 'mkv' | 'mp4'     // 输出格式
  mouseCapture: boolean     // 显示鼠标光标
  audioCapture: boolean     // 捕获系统音频（可选）
}
```

### 上传配置
```typescript
// 上传服务设置
interface UploadConfig {
  maxFileSize: number       // 默认: 5GB
  chunkSize: number         // 分块上传大小
  timeout: number           // 请求超时
  retryAttempts: number     // 重试次数
  supportedFormats: string[] // 允许的MIME类型
}
```

### 分析配置
```typescript
// Demo parser设置
interface AnalysisConfig {
  debug: boolean            // 启用调试输出
  llm_model: string         // 分析模型
  sam_enabled: boolean      // 启用SAM进行UI检测
  timeout: number           // 分析超时
  polling_interval: number  // 进度检查间隔
}
```

## 性能优化

### 录制性能
- **硬件加速**: 可用时使用GPU加速编码
- **自适应码率**: 根据屏幕复杂度调整
- **内存管理**: 流式写入磁盘避免RAM限制
- **后台处理**: 非阻塞录制操作

### 上传性能
- **分块上传**: 大文件分块上传
- **进度跟踪**: 实时进度更新
- **压缩**: 上传前视频压缩
- **并发处理**: 并行上传和分析准备

### 分析性能
- **预处理**: 视频预处理加快分析
- **缓存**: 缓存中间分析结果
- **资源分配**: 动态资源扩展
- **进度优化**: 高效进度报告

## 故障排除指南

### 常见问题

1. **录制无法启动**
   - 检查Electron录制服务状态
   - 验证FFmpeg安装和权限
   - 确保已授予屏幕捕获权限

2. **上传错误**
   - 验证网络连接
   - 检查文件格式和大小
   - 验证身份验证token

3. **分析卡住**
   - 监控demo parser服务健康状况
   - 检查资源利用率
   - 查看错误日志中的具体失败

4. **性能问题**
   - 降低录制质量/码率
   - 关闭不必要的应用程序
   - 检查可用磁盘空间

### 调试信息
- **前端**: 浏览器开发者工具查看网络/控制台错误
- **Electron**: 主进程和渲染器日志
- **后端**: API服务器日志和demo parser服务日志
- **录制**: FFmpeg输出和输入监听器日志

本综合文档涵盖了从用户交互到录制、上传、分析和最终工作流生成的完整工作流创建过程。