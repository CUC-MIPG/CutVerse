/**
 * Web 端响应式断点配置
 * 
 * 与 Tailwind 默认断点保持一致，便于 CSS 和 JS 逻辑统一
 * 
 * @example
 * ```tsx
 * import { BREAKPOINTS, PLATFORM_SPECS } from '../constants/breakpoints';
 * 
 * // 在 JS 中使用
 * if (window.innerWidth < BREAKPOINTS.md) {
 *   // 移动端逻辑
 * }
 * 
 * // 获取平台规范
 * const specs = PLATFORM_SPECS.mobile;
 * ```
 */

/**
 * 响应式断点（像素值）
 * 
 * - sm: 640px  - 大屏手机
 * - md: 768px  - 平板（移动端/桌面端分界线）
 * - lg: 1024px - 笔记本
 * - xl: 1280px - 桌面显示器
 * - 2xl: 1536px - 大屏显示器
 */
export const BREAKPOINTS = {
  sm: 640,
  md: 768,
  lg: 1024,
  xl: 1280,
  '2xl': 1536,
} as const;

export type BreakpointKey = keyof typeof BREAKPOINTS;

/**
 * 平台类型
 */
export type PlatformType = 'mobile' | 'tablet' | 'desktop';

/**
 * 各平台 UI 设计规范
 * 
 * 遵循 Apple HIG 和 Material Design 指南：
 * - 移动端触摸目标最小 44px (Apple) / 48dp (Material)
 * - 桌面端可以更紧凑
 */
export const PLATFORM_SPECS = {
  mobile: {
    /** Header 高度 */
    headerHeight: 48,
    /** 工具栏高度 */
    toolbarHeight: 44,
    /** 最小触摸目标尺寸 */
    minTouchTarget: 44,
    /** 内容区内边距 */
    contentPadding: 16,
    /** 基础字号 */
    baseFontSize: 15,
    /** 小号字体 */
    smallFontSize: 13,
    /** 图标尺寸 */
    iconSize: 20,
    /** 小图标尺寸 */
    iconSizeSm: 16,
  },
  tablet: {
    headerHeight: 44,
    toolbarHeight: 40,
    minTouchTarget: 40,
    contentPadding: 20,
    baseFontSize: 14,
    smallFontSize: 12,
    iconSize: 18,
    iconSizeSm: 14,
  },
  desktop: {
    headerHeight: 32,
    toolbarHeight: 32,
    minTouchTarget: 28,
    contentPadding: 24,
    baseFontSize: 13,
    smallFontSize: 11,
    iconSize: 16,
    iconSizeSm: 14,
  },
} as const;

export type PlatformSpecs = typeof PLATFORM_SPECS;
export type PlatformSpecsValue = PlatformSpecs[PlatformType];

/**
 * 根据屏幕宽度获取平台类型
 */
export function getPlatformType(width: number): PlatformType {
  if (width < BREAKPOINTS.md) return 'mobile';
  if (width < BREAKPOINTS.lg) return 'tablet';
  return 'desktop';
}

/**
 * 根据平台类型获取设计规范
 */
export function getPlatformSpecs(platform: PlatformType): PlatformSpecsValue {
  return PLATFORM_SPECS[platform];
}
