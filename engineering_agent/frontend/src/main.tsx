/**
 * 应用主入口
 * 
 * 根据运行环境自动选择加载 Desktop 或 Web 版本：
 * - Electron 环境 → Desktop App（完整功能）
 * - Web 浏览器 → Web App（远程控制）
 */

import React from 'react';
import ReactDOM from 'react-dom/client';
import { platform } from './platform';

// 复用原 Next 项目的全局样式（Tailwind + 变量 + 拖拽区域等）
import '../app/globals.css';

// 初始化 i18n
import './i18n/config';

// Force light mode and English on startup (other options coming soon)
document.documentElement.classList.remove('dark');
localStorage.setItem('app-appearance', 'light');
localStorage.setItem('app-language', 'en');

// 根据平台动态加载对应的 App
async function bootstrap() {
  console.log(`[Main] 平台检测: ${platform.name}`);
  console.log(`[Main] isElectron: ${platform.isElectron}, isWeb: ${platform.isWeb}`);

  let App: React.ComponentType;

  if (platform.isElectron) {
    // Desktop 版本 - 完整功能
    console.log('[Main] 加载 Desktop App...');
    const { DesktopApp } = await import('./desktop');
    App = DesktopApp;

    // 开发环境：加载 Local Engine 测试工具
    if (import.meta.env.DEV) {
      import('./utils/testLocalEngine');
    }
  } else {
    // Web 版本 - 远程控制
    console.log('[Main] 加载 Web App...');
    const { WebApp } = await import('./web');
    App = WebApp;
  }

  // 渲染应用
  ReactDOM.createRoot(document.getElementById('root')!).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>
  );
}

bootstrap().catch((error) => {
  console.error('[Main] 启动失败:', error);
  // 显示错误页面
  document.getElementById('root')!.innerHTML = `
    <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; font-family: sans-serif;">
      <h1 style="color: #e53e3e;">启动失败</h1>
      <p style="color: #718096;">${error.message}</p>
    </div>
  `;
});
