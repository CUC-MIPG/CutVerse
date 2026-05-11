/**
 * Vite 配置 - Web 版本
 * 
 * 用于构建独立的 Web 应用（不包含 Electron）
 * 
 * 使用方式：
 *   npm run build:web
 *   npm run dev:web
 */

import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';

export default defineConfig({
  base: './',
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
  },
  server: {
    host: '0.0.0.0', // Web 版本允许外部访问
    port: 3001,      // 使用不同端口，避免与 Electron dev 冲突
    strictPort: true,
  },
  build: {
    outDir: 'dist/web',  // 输出到不同目录
    emptyOutDir: true,
    target: 'esnext',
    // Web 版本的优化
    rollupOptions: {
      output: {
        manualChunks: {
          vendor: ['react', 'react-dom', 'react-router-dom'],
        },
      },
    },
  },
  optimizeDeps: {
    esbuildOptions: {
      target: 'esnext',
    },
  },
  // Web 环境变量 - 使用 Vite 的环境变量方式
  envPrefix: 'VITE_',
});
