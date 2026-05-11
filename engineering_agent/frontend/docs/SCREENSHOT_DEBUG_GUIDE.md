# 🐛 Screenshot Storage 调试指南

## 📊 日志说明

现在系统已经添加了详细的调试日志，帮助您定位问题。

---

## 🔍 **完整的日志流程**

### 1️⃣ **任务完成阶段**

```
[Chat] 🔍 Starting to save assistant message...
[Chat] effectiveChatId: uuid-xxx
[Chat] effectiveUserId: uuid-yyy
[Chat] botMessageId: timestamp-xxx
```

**检查点**：
- ✅ 三个 ID 都应该存在
- ❌ 如果缺少任何一个，说明前置流程有问题

### 2️⃣ **截图收集阶段**

```
[Chat] 📸 Current message found: true
[Chat] 📸 Screenshots count: 3
[Chat] 📸 First screenshot preview: data:image/png;base64,iVBORw0KG...
```

**检查点**：
- ✅ `Current message found: true` - 消息找到
- ✅ `Screenshots count > 0` - 有截图
- ✅ `preview` 以 `data:image/` 开头 - base64 格式正确
- ❌ `Screenshots count: 0` - **没有截图！这是最常见的问题**

### 3️⃣ **开始上传阶段**

```
[Chat] ⬆️ Starting to upload 3 screenshots...
[Chat] Upload params: {
  userId: "uuid-yyy",
  chatId: "uuid-xxx",
  messageId: "timestamp-xxx",
  screenshotCount: 3
}
```

**检查点**：
- ✅ 参数齐全
- ❌ 如果没有这行日志，说明 `screenshots.length === 0`

### 4️⃣ **批量上传开始**

```
[Screenshot] 🚀 === Starting batch upload ===
[Screenshot] 📊 Batch info: {
  totalScreenshots: 3,
  userId: "uuid-yyy",
  chatId: "uuid-xxx",
  messageId: "timestamp-xxx",
  bucket: "useit-chat",
  quality: 0.8,
  maxWidth: 1920,
  maxHeight: 1080
}
```

**检查点**：
- ✅ bucket 名称正确（`useit-chat`）
- ✅ 压缩参数正确

### 5️⃣ **单个截图处理**

```
[Screenshot] 📤 Processing screenshot 1/3...
[Screenshot] 🔍 Starting upload for screenshot 0...
[Screenshot] 📊 Input params: {
  userId: "uuid-yyy",
  chatId: "uuid-xxx",
  messageId: "timestamp-xxx",
  index: 0,
  base64Length: 2145678,
  base64Preview: "data:image/png;base64,iVBORw0KG..."
}
```

### 6️⃣ **压缩阶段**

```
[Compressor] 🗜️ Starting compression...
[Compressor] ✅ Image loaded: { originalWidth: 1920, originalHeight: 1080 }
[Compressor] ℹ️ No resize needed
[Compressor] ✅ Image drawn to canvas
[Compressor] ✅ Blob created: { size: 153421, type: "image/jpeg" }
[Screenshot] ✅ Compressed 0: 150KB (92% reduction)
```

**检查点**：
- ✅ 图片成功加载和压缩
- ❌ 如果卡在 "waiting for load"，说明 base64 格式有问题

### 7️⃣ **上传到 Supabase**

```
[Screenshot] 📂 File path: uuid-yyy/uuid-xxx/timestamp-xxx/screenshot_0.jpg
[Screenshot] 🪣 Bucket: useit-chat
[Screenshot] ⬆️ Uploading to bucket useit-chat...
[Screenshot] ✅ Upload successful, data: { path: "..." }
```

**可能的错误**：
- ❌ `403 Forbidden` - RLS 策略问题
- ❌ `404 Not Found` - Bucket 不存在
- ❌ `401 Unauthorized` - 用户未登录

### 8️⃣ **生成签名 URL**

```
[Screenshot] 🔐 Creating signed URL (expires in 86400s)...
[Screenshot] ✅ Upload complete! Signed URL: https://xxx.supabase.co/storage/v1/object/sign/...
[Screenshot] ✅ Expires at: 2025-12-26T12:00:00.000Z
```

### 9️⃣ **批量完成**

```
[Screenshot] 🎉 === Batch upload complete ===
[Screenshot] 📊 Results: 3/3 screenshots uploaded
[Screenshot] 📋 Upload results: [
  { path: "uuid-yyy/uuid-xxx/timestamp-xxx/screenshot_0.jpg", size: 150, url: "https://..." },
  { path: "uuid-yyy/uuid-xxx/timestamp-xxx/screenshot_1.jpg", size: 145, url: "https://..." },
  { path: "uuid-yyy/uuid-xxx/timestamp-xxx/screenshot_2.jpg", size: 148, url: "https://..." }
]
```

### 🔟 **保存到数据库**

```
[Chat] ✅ Successfully uploaded 3 screenshots
[Chat] 📋 Screenshot URLs saved to metadata: ["https://...", "https://...", "https://..."]
[Chat] 💾 Saving message to database...
[Chat] 💾 Metadata: {
  "mode": "cua",
  "screenshot_urls": [...],
  "screenshot_paths": [...],
  "screenshot_count": 3
}
[Chat] ✅ Message saved to database successfully
```

---

## 🚨 **常见问题诊断**

### 问题 1：没有看到任何上传日志

**日志表现**：
```
[Chat] 🔍 Starting to save assistant message...
[Chat] ℹ️ No screenshots to upload
```

**原因**：`screenshots.length === 0`

**解决方法**：
1. 检查是否是 CUA 任务（需要有截图）
2. 检查 `cua_step_start` 事件是否正常接收
3. 查看 `workflowHandler.ts` 中的截图收集逻辑

---

### 问题 2：上传失败 403 Forbidden

**日志表现**：
```
[Screenshot] ❌ Upload error: { message: "new row violates row-level security policy" }
```

**原因**：RLS 策略配置错误或路径不匹配

**解决方法**：
1. 检查 RLS 策略是否正确创建
2. 验证路径格式：`{user_id}/{chat_id}/{message_id}/screenshot_N.jpg`
3. 确认用户已登录（`auth.uid()` 存在）

**验证 SQL**：
```sql
-- 在 SQL Editor 中执行
SELECT * FROM storage.objects 
WHERE bucket_id = 'useit-chat'
LIMIT 10;

-- 查看策略
SELECT * FROM pg_policies 
WHERE tablename = 'objects';
```

---

### 问题 3：上传失败 404 Not Found

**日志表现**：
```
[Screenshot] ❌ Upload error: { message: "Bucket not found" }
```

**原因**：Bucket 名称错误或不存在

**解决方法**：
1. 检查 Supabase Storage 中是否存在 `useit-chat` bucket
2. 检查环境变量 `VITE_SUPABASE_SCREENSHOTS_BUCKET`
3. 确认代码中的 bucket 名称正确

---

### 问题 4：签名 URL 失败

**日志表现**：
```
[Screenshot] ⚠️ Failed to create signed URL
[Screenshot] ⚠️ Falling back to path-only response
```

**原因**：文件上传成功但无法生成签名 URL

**影响**：文件已上传，但前端可能无法显示

**解决方法**：
1. 检查 Supabase 服务状态
2. 确认 bucket 配置正确
3. 暂时可以忽略（不影响核心功能）

---

### 问题 5：压缩失败

**日志表现**：
```
[Compressor] 🖼️ Image source set, waiting for load...
[Compressor] ❌ Failed to load image
```

**原因**：base64 格式错误

**解决方法**：
1. 检查 base64 是否完整
2. 确认格式以 `data:image/` 开头
3. 验证 base64 数据是否损坏

---

## 🔍 **手动调试命令**

### 1. 检查 Supabase 连接

打开浏览器控制台执行：

```javascript
import { supabase } from '@/lib/supabase';

// 检查认证状态
const { data: { user } } = await supabase.auth.getUser();
console.log('Current user:', user);

// 检查 Storage 访问
const { data, error } = await supabase.storage.listBuckets();
console.log('Buckets:', data, error);
```

### 2. 测试上传权限

```javascript
// 创建一个测试 Blob
const testBlob = new Blob(['test'], { type: 'text/plain' });

// 尝试上传
const { data, error } = await supabase.storage
  .from('useit-chat')
  .upload(`${user.id}/test/test.txt`, testBlob);

console.log('Test upload:', data, error);
```

### 3. 查看当前消息

```javascript
// 在 useChat.ts 的适当位置添加
console.log('All messages:', messages);
console.log('Current message:', messages.find(m => m.id === botMessageId));
```

---

## 📋 **完整的日志示例（成功案例）**

```
[Chat] 🔍 Starting to save assistant message...
[Chat] effectiveChatId: 550e8400-e29b-41d4-a716-446655440000
[Chat] effectiveUserId: 123e4567-e89b-12d3-a456-426614174000
[Chat] botMessageId: 1735123456789
[Chat] 📸 Current message found: true
[Chat] 📸 Screenshots count: 2
[Chat] 📸 First screenshot preview: data:image/png;base64,iVBORw0KG...
[Chat] ⬆️ Starting to upload 2 screenshots...
[Chat] Upload params: { userId: "123e4567-e89b-12d3-a456-426614174000", ... }

[Screenshot] 🚀 === Starting batch upload ===
[Screenshot] 📊 Batch info: { totalScreenshots: 2, ... }
[Screenshot] 📤 Processing screenshot 1/2...
[Screenshot] 🔍 Starting upload for screenshot 0...
[Compressor] 🗜️ Starting compression...
[Compressor] ✅ Image loaded: { originalWidth: 1920, originalHeight: 1080 }
[Compressor] ✅ Blob created: { size: 153421, type: "image/jpeg" }
[Screenshot] ✅ Compressed 0: 150KB (92% reduction)
[Screenshot] 📂 File path: 123e4567.../550e8400.../1735123456789/screenshot_0.jpg
[Screenshot] ⬆️ Uploading to bucket useit-chat...
[Screenshot] ✅ Upload successful
[Screenshot] 🔐 Creating signed URL...
[Screenshot] ✅ Upload complete! Signed URL: https://...
[Screenshot] ✅ Screenshot 0 uploaded successfully

[Screenshot] 📤 Processing screenshot 2/2...
[Screenshot] 🔍 Starting upload for screenshot 1...
[Compressor] 🗜️ Starting compression...
[Compressor] ✅ Image loaded: { originalWidth: 1920, originalHeight: 1080 }
[Compressor] ✅ Blob created: { size: 148123, type: "image/jpeg" }
[Screenshot] ✅ Compressed 1: 145KB (93% reduction)
[Screenshot] 📂 File path: 123e4567.../550e8400.../1735123456789/screenshot_1.jpg
[Screenshot] ⬆️ Uploading to bucket useit-chat...
[Screenshot] ✅ Upload successful
[Screenshot] 🔐 Creating signed URL...
[Screenshot] ✅ Upload complete! Signed URL: https://...
[Screenshot] ✅ Screenshot 1 uploaded successfully

[Screenshot] 🎉 === Batch upload complete ===
[Screenshot] 📊 Results: 2/2 screenshots uploaded
[Screenshot] 📋 Upload results: [...]

[Chat] ✅ Successfully uploaded 2 screenshots
[Chat] 📋 Screenshot URLs saved to metadata
[Chat] 💾 Saving message to database...
[Chat] ✅ Message saved to database successfully
```

---

## 🎯 **下一步**

1. **重启前端**：`npm run dev`
2. **触发 CUA 任务**
3. **打开浏览器控制台**（F12）
4. **观察日志**：按照上面的流程对照
5. **截图并分享**：如果有错误，把完整的日志发给我

---

**日志图例**：
- 🔍 检查/查询
- 📸 截图相关
- ⬆️ 上传操作
- 🗜️ 压缩操作
- 📂 文件路径
- 🪣 Storage bucket
- 🔐 签名 URL
- ✅ 成功
- ❌ 失败
- ⚠️ 警告
- ℹ️ 信息
- 💾 数据库操作
- 🎉 完成

