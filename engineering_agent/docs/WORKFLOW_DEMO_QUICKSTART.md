# Workflow Demo Creation - 快速开始指南

## 5分钟快速测试

按照以下步骤快速验证 "Create Agent from a Demonstration" 功能：

### 步骤 1: 验证配置 (1分钟)

```bash
# 在项目根目录运行
python scripts/check_demo_config.py
```

如果看到 ❌，请按照提示修复配置。

### 步骤 2: 启动服务 (1分钟)

**终端 1 - 启动后端：**
```bash
cd backend
python -m uvicorn app.main:app --reload --port 8001
```

等待看到：
```
INFO:     Uvicorn running on http://127.0.0.1:8001
```

**终端 2 - 启动前端：**
```bash
cd frontend
npm run dev
```

等待看到：
```
VITE v... ready in ...ms
Local: http://localhost:5173/
```

### 步骤 3: 测试正常流程 (2分钟)

1. **打开浏览器**
   - 访问 `http://localhost:5173`
   - 登录你的账号

2. **创建 Workflow**
   - 进入 Workflow 页面
   - 点击 "Create Workflow" 或选择一个空的 workflow
   - 选择 "From Demonstration"

3. **填写描述**
   - 输入任务描述，例如：
     ```
     Draw a rectangle in AutoCAD and change its color to red
     ```
   - 点击 "Next"

4. **录制（可选）**
   - 点击 "Record" 开始录制
   - 执行你想要录制的操作
   - 点击 "Stop" 停止录制
   - 或者直接点击 "Skip" 跳过录制

5. **分析和创建**
   - 如果录制了视频，会自动上传和分析
   - 等待分析完成（或失败）
   - 点击 "Create Agent" 或 "Create Workflow Anyway"

6. **验证结果**
   - ✅ Workflow 应该被创建（不再是空的）
   - ✅ 至少应该有一个 Start 节点
   - ✅ 如果分析成功，应该有更多节点
   - ✅ 可以编辑和保存 workflow

### 步骤 4: 测试错误恢复 (1分钟)

**模拟 Demo Parser 不可用的情况：**

1. 跟随上述步骤 1-4
2. 如果分析失败（显示红色错误消息）：
   - ✅ 应该看到友好的错误提示
   - ✅ 应该看到 "Create Workflow Anyway" 按钮（橙色）
   - ✅ 点击后应该创建一个包含描述的基础 workflow

这验证了降级策略正常工作！

## 常见问题快速解决

### 问题：连接被拒绝 (Connection Refused)

**症状：**
```
POST http://localhost:8001/... net::ERR_CONNECTION_REFUSED
```

**解决方案：**
1. 检查后端是否运行：访问 `http://localhost:8001/docs`
2. 检查端口配置：
   ```bash
   # frontend/.env
   VITE_API_URL=http://localhost:8001  # 应该匹配后端端口
   ```
3. 重启前端开发服务器（修改 .env 后必须重启）

### 问题：Workflow 是空的

**症状：**
点击 "Create Agent" 后，workflow 没有任何节点。

**解决方案：**
1. 打开浏览器开发者工具（F12）
2. 查看 Console 标签页的错误信息
3. 查看 Network 标签页检查 API 请求
4. 常见原因和解决方法：
   - **保存失败**：检查 Supabase 配置
   - **权限问题**：确认用户已登录且有权限
   - **Trace 格式问题**：已修复，应该不再出现

### 问题：Demo Parser 错误

**症状：**
```
Demo Parser Error: 500 Server Error
```

**解决方案：**
**这是正常的！** Demo Parser 是外部服务，可能不可用。

改进后的系统会：
1. 显示清晰的错误提示
2. 提供 "Create Workflow Anyway" 按钮
3. 创建一个基础的 workflow 供你编辑

**你仍然可以完成工作！**

## 查看日志

### 前端日志

1. 打开浏览器开发者工具（F12）
2. 切换到 Console 标签页
3. 寻找以下日志：
   ```
   Analysis is done, fetching trace...
   Trace response: {...}
   Converting trace to graph...
   Generated graph: {...}
   Graph created, saving...
   ```

### 后端日志

查看运行后端服务的终端窗口，寻找：
```
[INFO] Starting analysis for app_id=...
[INFO] Analysis started successfully: {...}
[WARN] Analysis error for app_id=...: ...
[ERROR] get_analyze_trace failed: ...
```

## 成功的标志

你知道功能正常工作当：

1. ✅ 配置检查脚本没有错误
2. ✅ 后端服务成功启动
3. ✅ 前端可以连接到后端
4. ✅ Workflow 创建后不是空的
5. ✅ 即使分析失败也能创建基础 workflow
6. ✅ 可以保存和编辑创建的 workflow
7. ✅ 浏览器控制台有详细的日志

## 下一步

- 📖 阅读完整的[故障排查指南](WORKFLOW_DEMO_TROUBLESHOOTING.md)
- 🔧 了解[功能改进详情](WORKFLOW_DEMO_IMPROVEMENTS.md)
- 🎯 开始使用 Workflow Editor 构建你的自动化流程！

## 需要帮助？

如果按照上述步骤仍有问题：

1. 运行配置检查：`python scripts/check_demo_config.py`
2. 收集日志：
   - 浏览器 Console 日志
   - 后端终端输出
   - Network 请求详情
3. 参考故障排查指南
4. 检查改进文档了解已知问题和解决方案

**记住**：现在系统更加健壮，即使某些服务失败，你仍然可以创建和编辑 workflow！


