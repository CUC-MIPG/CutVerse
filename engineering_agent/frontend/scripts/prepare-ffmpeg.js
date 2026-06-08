/**
 * 预打包脚本：将 ffmpeg-static 的二进制文件复制到 resources/bin 目录
 * 在执行 electron-builder 打包前运行此脚本
 * 
 * 使用方法：node scripts/prepare-ffmpeg.js
 */

const fs = require('fs');
const path = require('path');

const targetDir = path.join(__dirname, '..', 'resources', 'bin');
const ffmpegSource = require('ffmpeg-static');

if (!ffmpegSource || !fs.existsSync(ffmpegSource)) {
  console.error('❌ ffmpeg-static binary not found!');
  console.error('   Please run: npm install ffmpeg-static');
  process.exit(1);
}

// 确保目标目录存在
if (!fs.existsSync(targetDir)) {
  fs.mkdirSync(targetDir, { recursive: true });
  console.log('📁 Created directory:', targetDir);
}

const ffmpegTarget = path.join(targetDir, 'ffmpeg.exe');

// 复制 ffmpeg
if (fs.existsSync(ffmpegTarget)) {
  console.log('✅ ffmpeg.exe already exists at:', ffmpegTarget);
} else {
  fs.copyFileSync(ffmpegSource, ffmpegTarget);
  console.log('✅ Copied ffmpeg.exe to:', ffmpegTarget);
}

// 验证
const stats = fs.statSync(ffmpegTarget);
console.log(`   File size: ${(stats.size / 1024 / 1024).toFixed(2)} MB`);
console.log('');
console.log('🎉 FFmpeg prepared successfully for packaging!');
