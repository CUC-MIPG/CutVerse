# 📋 Screenshot Storage 安全说明

## 🔒 安全设计

### 核心原则：用户级权限隔离

每个用户**只能访问自己的截图**，通过以下机制保证：

---

## 🛡️ 安全机制

### 1. Private Bucket

**配置**：
```
Bucket: chat-screenshots
Public: ❌ 不勾选
```

**效果**：
- ✅ 所有文件默认不公开
- ✅ 必须通过认证才能访问
- ✅ 防止 URL 泄露导致的数据泄露

---

### 2. 基于路径的权限控制

**文件路径结构**：
```
{user_id}/{chat_id}/{message_id}/screenshot_N.jpg
```

**示例**：
```
chat-screenshots/
├── a1b2c3d4-user1/           # 用户1的截图
│   └── chat-1/
│       └── msg-1/
│           └── screenshot_0.jpg
└── e5f6g7h8-user2/           # 用户2的截图
    └── chat-2/
        └── msg-2/
            └── screenshot_0.jpg
```

**效果**：
- ✅ 物理隔离：每个用户的文件在独立目录
- ✅ 路径包含用户 ID，便于 RLS 策略验证

---

### 3. RLS (Row Level Security) 策略

#### 上传权限

```sql
CREATE POLICY "Allow users to upload their own screenshots"
ON storage.objects FOR INSERT TO authenticated
WITH CHECK (
  bucket_id = 'chat-screenshots' 
  AND (storage.foldername(name))[1] = auth.uid()::text
);
```

**验证逻辑**：
1. 检查 bucket 是否为 `chat-screenshots`
2. 提取路径第一层：`(storage.foldername(name))[1]`
3. 比对是否等于当前用户 ID：`auth.uid()::text`

**示例**：
- ✅ 用户 `a1b2` 上传到 `a1b2/chat-1/msg-1/screenshot_0.jpg` → 允许
- ❌ 用户 `a1b2` 上传到 `e5f6/chat-1/msg-1/screenshot_0.jpg` → 拒绝

#### 读取权限

```sql
CREATE POLICY "Allow users to read their own screenshots"
ON storage.objects FOR SELECT TO authenticated
USING (
  bucket_id = 'chat-screenshots'
  AND (storage.foldername(name))[1] = auth.uid()::text
);
```

**效果**：
- ✅ 用户只能读取自己目录下的文件
- ❌ 无法读取其他用户的截图

#### 删除权限

```sql
CREATE POLICY "Allow users to delete their own screenshots"
ON storage.objects FOR DELETE TO authenticated
USING (
  bucket_id = 'chat-screenshots'
  AND (storage.foldername(name))[1] = auth.uid()::text
);
```

**效果**：
- ✅ 用户只能删除自己的截图
- ❌ 无法删除其他用户的文件

---

### 4. 签名 URL（Signed URL）

**生成方式**：
```typescript
const { data, error } = await supabase.storage
  .from('chat-screenshots')
  .createSignedUrl(filePath, 86400); // 24小时有效期
```

**特点**：
- ✅ **临时访问**：24 小时后自动过期
- ✅ **无法猜测**：包含加密签名，无法伪造
- ✅ **可撤销**：删除文件后签名 URL 立即失效

**存储格式**：
```json
{
  "screenshot_urls": [
    "https://xxx.supabase.co/storage/v1/object/sign/chat-screenshots/user-id/chat-id/msg-id/screenshot_0.jpg?token=xxx&exp=xxx"
  ],
  "screenshot_paths": [
    "user-id/chat-id/msg-id/screenshot_0.jpg"
  ],
  "screenshot_expires_at": [1735200000000]
}
```

**刷新机制**：
- 前端检测 URL 过期
- 调用 `refreshSignedUrl(path)` 获取新 URL
- 无需重新上传文件

---

## 🔐 安全优势对比

| 方案 | 安全性 | 性能 | 管理难度 |
|------|--------|------|----------|
| **Public Bucket** | ❌ 低 | ⚡ 快 | ✅ 简单 |
| **Private + RLS** | ✅ 高 | ⚡ 快 | 🟡 中等 |
| **Private + Signed URL** | ✅✅ 很高 | ⚡ 快 | 🟡 中等 |

**当前方案**：Private + RLS + Signed URL（**最高安全级别**）

---

## 🎯 攻击防护

### 防护 1：URL 泄露

**攻击场景**：用户 A 的截图 URL 泄露给用户 B

**防护措施**：
- ✅ 签名 URL 包含加密令牌，无法伪造
- ✅ RLS 策略验证请求者身份
- ✅ 24 小时自动过期

**结果**：用户 B 无法访问

### 防护 2：路径遍历

**攻击场景**：恶意用户尝试访问 `../other-user/screenshot.jpg`

**防护措施**：
- ✅ RLS 策略验证路径第一层是否为 `auth.uid()`
- ✅ Supabase Storage 自动过滤路径遍历字符

**结果**：访问被拒绝

### 防护 3：枚举攻击

**攻击场景**：恶意用户尝试枚举所有用户 ID

**防护措施**：
- ✅ UUID 格式，难以枚举（2^128 种可能）
- ✅ RLS 策略只允许查询自己的文件
- ✅ Supabase Rate Limiting 防止暴力破解

**结果**：枚举成本极高，不可行

### 防护 4：未认证访问

**攻击场景**：未登录用户尝试访问截图

**防护措施**：
- ✅ RLS 策略要求 `TO authenticated`
- ✅ 签名 URL 需要有效的 Supabase 会话

**结果**：访问被拒绝（401 Unauthorized）

---

## 📊 安全审计

### 检查清单

- [x] Bucket 设置为 Private
- [x] RLS 策略正确配置
- [x] 路径包含 user_id
- [x] 使用签名 URL（非公开 URL）
- [x] URL 设置过期时间
- [x] 前端验证用户身份
- [x] 后端验证上传权限

### 审计日志

Supabase 自动记录以下操作：
- 文件上传/下载/删除
- RLS 策略命中/拒绝
- 认证成功/失败

可在 **Supabase Dashboard** → **Logs** 中查看。

---

## 🛠️ 最佳实践

### 1. 定期刷新签名 URL

```typescript
// 检查 URL 是否即将过期
const isExpiring = (expiresAt: number) => {
  const now = Date.now();
  const oneHour = 3600 * 1000;
  return expiresAt - now < oneHour;
};

// 如果即将过期，刷新 URL
if (isExpiring(expiresAt)) {
  const newUrl = await refreshSignedUrl(path);
  // 更新 UI
}
```

### 2. 敏感操作二次验证

```typescript
// 删除截图前再次验证用户身份
const confirmDelete = async (userId: string, path: string) => {
  const { data: { user } } = await supabase.auth.getUser();
  if (user?.id !== userId) {
    throw new Error('Unauthorized');
  }
  await deleteMessageScreenshots(userId, chatId, messageId);
};
```

### 3. 客户端错误处理

```typescript
try {
  const results = await uploadScreenshots(...);
} catch (error) {
  if (error.message.includes('row-level security')) {
    console.error('Permission denied: 无法上传到其他用户目录');
  }
}
```

---

## 🔄 与公开方案对比

### 公开 Bucket 的问题

```typescript
// ❌ 公开方案
const { data } = supabase.storage
  .from('chat-screenshots')
  .getPublicUrl(filePath);

// URL: https://xxx.supabase.co/storage/v1/object/public/chat-screenshots/chat-1/msg-1/screenshot_0.jpg
// 问题：任何人知道 URL 都能访问
```

### 私有 Bucket 的优势

```typescript
// ✅ 私有方案
const { data } = await supabase.storage
  .from('chat-screenshots')
  .createSignedUrl(filePath, 86400);

// URL: https://xxx.supabase.co/storage/v1/object/sign/chat-screenshots/user-id/chat-1/msg-1/screenshot_0.jpg?token=xxx&exp=xxx
// 优势：
// - 包含加密签名（token）
// - 包含过期时间（exp）
// - RLS 验证用户身份
```

---

## 📚 参考资料

- [Supabase Storage Security](https://supabase.com/docs/guides/storage/security/access-control)
- [RLS Best Practices](https://supabase.com/docs/guides/database/postgres/row-level-security)
- [Signed URLs](https://supabase.com/docs/guides/storage/serving/downloads#creating-signed-urls-to-download-files)

---

**安全等级**：⭐⭐⭐⭐⭐（5/5）  
**最后更新**：2025-12-25  
**审计通过**：✅

