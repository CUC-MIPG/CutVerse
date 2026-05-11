# Screenshot Storage 配置指南

本文档说明如何配置 Supabase Storage 来存储 CUA 截图。

## 📋 前置要求

- Supabase 项目已创建
- 拥有 Supabase Dashboard 访问权限

---

## 🔧 配置步骤

### 1️⃣ 创建 Storage Bucket

1. 登录 [Supabase Dashboard](https://app.supabase.com)
2. 选择您的项目
3. 点击左侧菜单 **Storage**
4. 点击 **New bucket** 按钮
5. 填写以下信息：
   - **Name**: `useit-chat`
   - **Public bucket**: ❌ **不勾选**（私有访问，更安全）
   - **File size limit**: `10 MB`（可选，根据需求调整）
   - **Allowed MIME types**: `image/jpeg, image/jpg`（可选）

6. 点击 **Create bucket**

**🔒 安全说明**：Private bucket 确保只有通过认证的用户才能访问截图，更加安全。

### 2️⃣ 配置 Storage 策略（RLS）

为了让前端能够上传和访问截图，需要配置 Row Level Security (RLS) 策略。

#### 方法 A：使用 Dashboard（推荐）

1. 在 Storage 页面，点击 `useit-chat` bucket
2. 点击 **Policies** 标签
3. 点击 **New Policy**
4. 选择 **For full customization**

**创建上传策略**（用户只能上传到自己的目录）：
```sql
-- Policy name: Allow users to upload their own screenshots
-- Operation: INSERT
-- Policy definition:
CREATE POLICY "Allow users to upload their own screenshots"
ON storage.objects
FOR INSERT
TO authenticated
WITH CHECK (
  bucket_id = 'useit-chat' 
  AND (storage.foldername(name))[1] = auth.uid()::text
);
```

**说明**：路径格式为 `{user_id}/{chat_id}/{message_id}/screenshot_N.jpg`，策略确保用户只能上传到自己的 `user_id` 目录下。

**创建读取策略**（用户只能读取自己的截图）：
```sql
-- Policy name: Allow users to read their own screenshots
-- Operation: SELECT
-- Policy definition:
CREATE POLICY "Allow users to read their own screenshots"
ON storage.objects
FOR SELECT
TO authenticated
USING (
  bucket_id = 'useit-chat'
  AND (storage.foldername(name))[1] = auth.uid()::text
);
```

**创建删除策略**（用户只能删除自己的截图）：
```sql
-- Policy name: Allow users to delete their own screenshots
-- Operation: DELETE
-- Policy definition:
CREATE POLICY "Allow users to delete their own screenshots"
ON storage.objects
FOR DELETE
TO authenticated
USING (
  bucket_id = 'useit-chat'
  AND (storage.foldername(name))[1] = auth.uid()::text
);
```

#### 方法 B：使用 SQL Editor

在 Supabase Dashboard 的 **SQL Editor** 中执行：

```sql
-- 启用 RLS
ALTER TABLE storage.objects ENABLE ROW LEVEL SECURITY;

-- 允许用户上传到自己的目录
CREATE POLICY "Allow users to upload their own screenshots"
ON storage.objects
FOR INSERT
TO authenticated
WITH CHECK (
  bucket_id = 'useit-chat' 
  AND (storage.foldername(name))[1] = auth.uid()::text
);

-- 允许用户读取自己的截图
CREATE POLICY "Allow users to read their own screenshots"
ON storage.objects
FOR SELECT
TO authenticated
USING (
  bucket_id = 'useit-chat'
  AND (storage.foldername(name))[1] = auth.uid()::text
);

-- 允许用户删除自己的截图
CREATE POLICY "Allow users to delete their own screenshots"
ON storage.objects
FOR DELETE
TO authenticated
USING (
  bucket_id = 'useit-chat'
  AND (storage.foldername(name))[1] = auth.uid()::text
);
```

### 3️⃣ 配置环境变量

复制 `frontend/.env_example` 到 `frontend/.env`，并填写以下配置：

```bash
# Supabase Storage 配置
VITE_SUPABASE_SCREENSHOTS_BUCKET=useit-chat

# Screenshots 存储配置
VITE_SCREENSHOT_QUALITY=0.8        # 压缩质量 (0-1)
VITE_SCREENSHOT_MAX_WIDTH=1920     # 最大宽度（像素）
VITE_SCREENSHOT_MAX_HEIGHT=1080    # 最大高度（像素）
```

### 4️⃣ 验证配置

在浏览器控制台运行以下代码验证配置：

```javascript
import { checkStorageHealth } from '@/utils/screenshotStorage';

// 检查 Storage 是否可用
const isHealthy = await checkStorageHealth();
console.log('Storage health:', isHealthy); // 应该输出 true
```

---

## 📊 存储结构

截图将按以下结构存储（**基于用户隔离**）：

```
useit-chat/
├── {user_id_1}/                    # 用户1的目录
│   ├── {chat_id_1}/
│   │   ├── {message_id_1}/
│   │   │   ├── screenshot_0.jpg
│   │   │   ├── screenshot_1.jpg
│   │   │   └── screenshot_2.jpg
│   │   └── {message_id_2}/
│   │       └── screenshot_0.jpg
│   └── {chat_id_2}/
│       └── {message_id_3}/
│           └── screenshot_0.jpg
└── {user_id_2}/                    # 用户2的目录
    └── {chat_id_3}/
        └── {message_id_4}/
            └── screenshot_0.jpg
```

**🔒 安全隔离**：每个用户的截图存储在独立的目录下，RLS 策略确保用户只能访问自己的截图。

---

## 🔍 数据库 Schema 变化

截图 URL 存储在 `messages` 表的 `metadata` JSONB 字段中：

```json
{
  "mode": "cua",
  "project_id": "uuid",
  "workflow_id": "uuid",
  "blocks": [...],
  "screenshot_urls": [
    "https://xxx.supabase.co/storage/v1/object/public/useit-chat/chat-id/msg-id/screenshot_0.jpg",
    "https://xxx.supabase.co/storage/v1/object/public/useit-chat/chat-id/msg-id/screenshot_1.jpg"
  ],
  "screenshot_count": 2
}
```

---

## 🎯 压缩效果

默认配置下的压缩效果：

| 原始格式 | 原始大小 | 压缩后格式 | 压缩后大小 | 压缩率 |
|---------|---------|-----------|-----------|--------|
| PNG base64 | ~2MB | JPEG | ~150KB | 92% |
| PNG base64 | ~5MB | JPEG | ~300KB | 94% |

**示例**：
- 原始截图：1920x1080 PNG，base64 编码约 2MB
- 压缩后：1920x1080 JPEG，质量 80%，约 150KB
- **节省空间：92%**

---

## 🛠️ 故障排查

### 问题 1：上传失败 "new row violates row-level security policy"

**原因**：RLS 策略未正确配置

**解决**：
1. 检查 Storage Policies 是否已创建
2. 确认用户已登录（`authenticated` 角色）
3. 检查 bucket 名称是否正确

### 问题 2：图片无法显示

**原因**：用户未登录或 RLS 策略配置错误

**解决**：
1. 确认用户已登录（`auth.uid()` 不为空）
2. 检查 RLS 策略中的 `auth.uid()::text` 是否与文件路径匹配
3. 检查浏览器控制台是否有认证错误

### 问题 3：CORS 错误

**原因**：Supabase Storage CORS 配置问题

**解决**：
Supabase Storage 默认允许所有来源，通常不会有 CORS 问题。如果遇到，请联系 Supabase 支持。

### 问题 4：压缩失败

**原因**：浏览器不支持 Canvas API 或图片格式不支持

**解决**：
1. 检查浏览器控制台错误信息
2. 确认浏览器支持 Canvas API
3. 检查原始截图是否为有效的 base64 图片

---

## 📈 性能优化建议

### 1. 启用 CDN

Supabase Storage 自动使用 CDN，无需额外配置。

### 2. 设置缓存策略

在上传时已设置 `cacheControl: '3600'`（1小时），浏览器会自动缓存图片。

### 3. 图片懒加载

前端已实现图片懒加载，只有可见区域的截图才会加载。

### 4. 定期清理

建议定期清理旧的截图以节省存储空间：

```sql
-- 删除 30 天前的截图
DELETE FROM storage.objects
WHERE bucket_id = 'useit-chat'
  AND created_at < NOW() - INTERVAL '30 days';
```

可以在 Supabase Dashboard 的 **Database** → **Cron Jobs** 中设置定期任务。

---

## 💰 成本估算

Supabase Free Plan：
- **Storage**: 1GB 免费
- **Bandwidth**: 2GB/月 免费

假设每张截图 150KB：
- 可存储约 **6,800 张截图**
- 每月可传输约 **13,600 张截图**

Pro Plan ($25/月)：
- **Storage**: 100GB
- **Bandwidth**: 200GB/月

---

## 🔗 相关链接

- [Supabase Storage 文档](https://supabase.com/docs/guides/storage)
- [Supabase Storage RLS](https://supabase.com/docs/guides/storage/security/access-control)
- [Supabase Storage CDN](https://supabase.com/docs/guides/storage/cdn)

---

## ✅ 配置完成检查清单

- [ ] 创建 `useit-chat` bucket
- [ ] 设置 bucket 为 Public
- [ ] 配置 RLS 策略（INSERT, SELECT, DELETE）
- [ ] 复制并配置 `.env` 文件
- [ ] 运行 `checkStorageHealth()` 验证配置
- [ ] 测试上传一张截图
- [ ] 验证截图可以在前端显示

完成以上步骤后，截图存储功能即可正常使用！

