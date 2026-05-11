# Screenshot Storage 快速开始 🚀

5 分钟完成 Supabase Storage 配置！

---

## ⚡ 快速配置（3 步）

### 1️⃣ 创建 Storage Bucket

登录 [Supabase Dashboard](https://app.supabase.com) → Storage → New bucket

```
Name: useit-chat
❌ Public bucket (不勾选，保持私有)
```

**🔒 重要**：不勾选 Public，确保只有认证用户可以访问自己的截图。

### 2️⃣ 配置 RLS 策略

在 SQL Editor 中执行：

```sql
-- 允许用户上传到自己的目录
CREATE POLICY "Allow users to upload their own screenshots"
ON storage.objects FOR INSERT TO authenticated
WITH CHECK (
  bucket_id = 'useit-chat' 
  AND (storage.foldername(name))[1] = auth.uid()::text
);

-- 允许用户读取自己的截图
CREATE POLICY "Allow users to read their own screenshots"
ON storage.objects FOR SELECT TO authenticated
USING (
  bucket_id = 'useit-chat'
  AND (storage.foldername(name))[1] = auth.uid()::text
);

-- 允许用户删除自己的截图
CREATE POLICY "Allow users to delete their own screenshots"
ON storage.objects FOR DELETE TO authenticated
USING (
  bucket_id = 'useit-chat'
  AND (storage.foldername(name))[1] = auth.uid()::text
);
```

**🔒 安全说明**：路径格式为 `{user_id}/{chat_id}/{message_id}/screenshot_N.jpg`，RLS 策略确保用户只能访问自己的截图。

### 3️⃣ 配置环境变量

复制 `.env_example` 到 `.env`：

```bash
cp .env_example .env
```

确认以下配置（通常不需要修改）：

```bash
VITE_SUPABASE_SCREENSHOTS_BUCKET=useit-chat
VITE_SCREENSHOT_QUALITY=0.8
VITE_SCREENSHOT_MAX_WIDTH=1920
VITE_SCREENSHOT_MAX_HEIGHT=1080
```

---

## ✅ 验证配置

重启前端服务：

```bash
npm run dev
```

触发一个 CUA 任务，检查浏览器控制台：

```
✅ [Screenshot] Compressing screenshot 0...
✅ [Screenshot] Compressed 0: 145KB (92% reduction)
✅ [Screenshot] Uploading chat-id/msg-id/screenshot_0.jpg...
✅ [Screenshot] Upload success: https://...
```

检查 Supabase Storage：应该看到上传的文件！

---

## 🎯 完成！

现在截图会自动：
- ✅ 压缩到 1920x1080 JPEG（节省 90%+ 空间）
- ✅ 上传到 Supabase Storage
- ✅ 保存 URL 到数据库
- ✅ 支持历史消息查看

---

## 📚 更多文档

- **详细配置**：[SCREENSHOT_STORAGE_SETUP.md](./SCREENSHOT_STORAGE_SETUP.md)
- **技术实现**：[SCREENSHOT_STORAGE_IMPLEMENTATION.md](./SCREENSHOT_STORAGE_IMPLEMENTATION.md)
- **更新日志**：[SCREENSHOT_STORAGE_CHANGELOG.md](../SCREENSHOT_STORAGE_CHANGELOG.md)

---

## 🐛 遇到问题？

### 上传失败

```
Error: new row violates row-level security policy
```

**解决**：检查 RLS 策略是否正确配置（步骤 2）

### 图片无法显示

**解决**：
1. 确认用户已登录
2. 检查 RLS 策略是否正确配置
3. 签名 URL 可能已过期，刷新页面重新加载

### 其他问题

查看 [故障排查指南](./SCREENSHOT_STORAGE_SETUP.md#故障排查)

