# Frontend Web 部署指南

## 环境信息

| 项目 | 值 |
|------|-----|
| 域名 | `useit.im` (HTTPS) |
| Web 服务器 | Nginx |
| 静态文件目录 | `/home/ec2-user/useit-studio-internal/frontend/dist/web` |
| Nginx 配置 | `/etc/nginx/conf.d/useit-web.conf` |
| SSL 证书 | Let's Encrypt (`/etc/letsencrypt/live/useit.im/`) |
| 后端 API 代理 | `/backend/` → `http://127.0.0.1:8325/` |
| Node.js | v20.x |
| 包管理器 | npm |

## 快速部署（一键命令）

```bash
cd /home/ec2-user/useit-studio-internal/frontend && npm run build:web && sudo nginx -t && sudo systemctl reload nginx
```

## 分步操作

### 1. 拉取最新代码（如需要）

```bash
cd /home/ec2-user/useit-studio-internal
git pull origin main
```

### 2. 安装依赖（如 package.json 有变更）

```bash
cd /home/ec2-user/useit-studio-internal/frontend
npm install
```

### 3. 构建 Web 版本

```bash
cd /home/ec2-user/useit-studio-internal/frontend
npm run build:web
```

该命令会：
- 使用 `vite.config.web.ts` 配置进行构建
- 自动读取 `.env.production` 中的环境变量
- 输出静态文件到 `dist/web/` 目录

### 4. 验证 Nginx 配置 & 重新加载

```bash
sudo nginx -t                    # 测试配置是否正确
sudo systemctl reload nginx      # 重新加载（不中断服务）
```

## 环境变量说明

生产环境变量文件：`frontend/.env.production`

```
VITE_API_URL=/backend                          # 后端 API 地址（由 Nginx 代理）
VITE_SUPABASE_URL=https://xxx.supabase.co      # Supabase 地址
VITE_SUPABASE_ANON_KEY=xxx                     # Supabase 匿名密钥
VITE_SUPABASE_SCREENSHOTS_BUCKET=useit-chat    # 截图存储桶
VITE_SCREENSHOT_QUALITY=0.8                    # 截图压缩质量
VITE_SCREENSHOT_MAX_WIDTH=1920                 # 截图最大宽度
VITE_SCREENSHOT_MAX_HEIGHT=1080                # 截图最大高度
```

> **注意**：修改 `.env.production` 后需要重新执行 `npm run build:web`，因为环境变量是在构建时注入的。

## 常用排查命令

```bash
# 查看 Nginx 状态
sudo systemctl status nginx

# 查看 Nginx 错误日志
sudo tail -f /var/log/nginx/error.log

# 查看 Nginx 访问日志
sudo tail -f /var/log/nginx/access.log

# 检查构建产物是否存在
ls -la /home/ec2-user/useit-studio-internal/frontend/dist/web/

# 检查 SSL 证书到期时间
sudo certbot certificates

# 续期 SSL 证书
sudo certbot renew
```

## Nginx 配置要点

配置文件位于 `/etc/nginx/conf.d/useit-web.conf`，关键部分：

- HTTP (80) 自动跳转 HTTPS (443)
- 静态资源 `/assets/` 设置 1 年强缓存
- SPA 路由回退到 `index.html`
- `/backend/` 反向代理到后端 API，支持 WebSocket 和 SSE 长连接
