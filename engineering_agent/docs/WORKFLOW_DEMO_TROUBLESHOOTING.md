# Workflow Demo Creation Troubleshooting Guide

本文档帮助解决 "Create Agent from a Demonstration" 功能的常见问题。

## 问题诊断

### 1. API连接问题

如果你看到以下错误：
```
POST http://localhost:8325/files/upload/workflow-video/presign net::ERR_CONNECTION_REFUSED
POST http://localhost:8325/files/analyze/workflow-video/trace 502 (Bad Gateway)
```

这说明前端无法连接到后端API服务。

#### 解决方案：

**步骤1：检查后端服务是否运行**

确保后端服务正在运行并监听正确的端口。默认情况下：
- 后端API应该运行在 `http://localhost:8001`
- Local Engine应该运行在 `http://localhost:8324`

**步骤2：检查前端配置**

在 `frontend` 目录下创建或编辑 `.env` 文件：

```bash
# frontend/.env
VITE_API_URL=http://localhost:8001
VITE_LOCAL_ENGINE_URL=http://localhost:8324

VITE_SUPABASE_URL=https://your-project.supabase.co
VITE_SUPABASE_ANON_KEY=your_supabase_anon_key
```

**重要**：修改 `.env` 文件后，必须**重启前端开发服务器**才能生效。

**步骤3：验证后端服务端口**

检查 `backend/.env` 或 `backend/env.example` 文件，确认后端服务的端口配置：

```bash
# backend/.env
BACKEND_HOST=0.0.0.0
BACKEND_PORT=8001  # 确保这个端口与前端的 VITE_API_URL 匹配
```

**步骤4：检查防火墙和网络**

确保没有防火墙阻止本地服务之间的通信。

### 2. Demo Parser 服务错误

如果你看到以下错误：
```
Demo Parser Error: 500 Server Error: INTERNAL SERVER ERROR for url: http://ec2-...compute.amazonaws.com:7777/get_trace
```

这说明远程的 Demo Parser 服务出现了问题。

#### 解决方案：

**不用担心！** 即使 Demo Parser 服务失败，系统会自动创建一个基础的 workflow。

1. **继续创建 Workflow**：点击 "Create Workflow Anyway" 按钮
2. **手动编辑**：在创建的空 workflow 基础上手动添加节点
3. **稍后重试**：等待 Demo Parser 服务恢复后重新尝试

**如果你是管理员**，可以检查：
- Demo Parser 服务是否正常运行
- 后端配置中的 `DEMO_PARSER_URL` 是否正确
- 网络连接是否正常

### 3. Workflow 创建后是空的

如果点击 "Create Agent" 后，workflow 是空的或只有一个 Start 节点：

#### 原因分析：

1. **Trace 数据获取失败**：Demo Parser 服务返回了错误
2. **数据格式不匹配**：返回的数据格式与期望不符
3. **保存失败**：workflow 创建成功但保存失败

#### 解决方案：

**检查浏览器控制台**

打开浏览器开发者工具（F12），查看 Console 标签页，寻找详细的错误信息：

```
[INFO] Analysis is done, fetching trace...
[INFO] Trace response: {...}
[INFO] Converting trace to graph...
[ERROR] Failed to apply trace to graph: ...
```

**常见情况：**

1. **正常的 Fallback 行为**：
   - 如果 Demo Parser 失败，系统会创建一个包含你描述的 Start 节点
   - 这是预期行为，你可以在此基础上手动构建 workflow

2. **数据格式问题**：
   - 已修复：现在支持多种 trace 数据格式
   - 后端会自动规范化响应格式

3. **保存失败**：
   - 检查 Supabase 连接是否正常
   - 确认用户有权限保存 workflow

## 功能改进（已完成）

### 1. 增强的错误处理

- ✅ 更详细的错误信息显示
- ✅ 自动 fallback 到基础 workflow
- ✅ 支持在分析失败后仍可创建 workflow

### 2. 改进的数据格式兼容性

- ✅ 支持多种 trace 数据格式：
  - `{ trace_data: {...} }`
  - `{ data: {...} }`
  - `{ trace: {...} }`
  - 直接包含 `steps` 字段的对象

### 3. 更好的用户体验

- ✅ 清晰的进度指示
- ✅ 友好的错误提示
- ✅ 即使分析失败也能创建 workflow
- ✅ 保留用户输入的描述信息

## 测试步骤

### 完整流程测试：

1. **启动服务**
   ```bash
   # 启动后端
   cd backend
   python -m uvicorn app.main:app --reload --port 8001
   
   # 启动前端
   cd frontend
   npm run dev
   ```

2. **创建 Demonstration Workflow**
   - 进入 Workflow 创建页面
   - 选择 "From Demonstration"
   - 填写描述
   - 录制（或跳过）
   - 上传分析
   - 创建 Agent

3. **验证结果**
   - 检查 workflow 是否正确创建
   - 验证节点和边是否正确
   - 确认可以保存和编辑

### 错误场景测试：

1. **后端服务未运行**
   - 预期：显示连接错误
   - 解决：启动后端服务

2. **Demo Parser 失败**
   - 预期：显示分析错误，但仍可创建 workflow
   - 验证：点击 "Create Workflow Anyway" 创建基础 workflow

3. **网络超时**
   - 预期：显示超时错误
   - 解决：检查网络连接和服务状态

## 常见配置问题

### 端口冲突

如果端口 8001 已被占用：

```bash
# backend/.env
BACKEND_PORT=8002  # 使用其他端口

# frontend/.env
VITE_API_URL=http://localhost:8002  # 更新前端配置
```

### Demo Parser 配置

```bash
# backend/.env
DEMO_PARSER_URL=http://your-demo-parser-url:7777
BACKEND_PUBLIC_BASE_URL=http://your-backend-url:8001
```

### CloudFront 配置（可选）

如果配置了 CloudFront CDN：

```bash
# backend/.env
CLOUDFRONT_DOMAIN=ddvqfzcmwxmpj.cloudfront.net
AWS_REGION=us-west-2
S3_BUCKET_NAME=useit.storage
```

## 日志查看

### 前端日志

打开浏览器开发者工具（F12），查看 Console 标签页。

### 后端日志

后端服务会在终端输出详细日志：

```
[INFO] Starting analysis for app_id=xxx...
[INFO] Analysis started successfully: {...}
[WARN] Analysis error for app_id=xxx: ...
[ERROR] get_analyze_trace failed: ...
```

## 获取帮助

如果问题仍未解决：

1. 收集错误信息：
   - 浏览器控制台日志
   - 后端服务日志
   - 网络请求详情（开发者工具 Network 标签页）

2. 检查配置：
   - 前端 `.env` 文件
   - 后端 `.env` 文件
   - 服务端口和 URL

3. 验证服务状态：
   - 后端 API 服务
   - Demo Parser 服务
   - Supabase 连接

## 总结

大多数问题都与配置和服务状态有关。按照以上步骤检查：

1. ✅ 确认所有服务正在运行
2. ✅ 验证配置文件正确
3. ✅ 检查网络连接
4. ✅ 查看详细的错误日志

**记住**：即使 Demo Parser 失败，你仍然可以创建一个基础的 workflow 并手动编辑！


