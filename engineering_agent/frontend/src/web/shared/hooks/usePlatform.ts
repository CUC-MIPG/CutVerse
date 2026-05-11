/**
 * 平台检测 Hook
 * 
 * 提供响应式的平台信息，用于在 JS 中判断当前设备类型。
 * 
 * @example
 * ```tsx
 * function MyComponent() {
 *   const { isMobile, isDesktop, platform, specs } = usePlatform();
 *   
 *   // 条件渲染
 *   if (isMobile) {
 *     return <MobileLayout />;
 *   }
 *   return <DesktopLayout />;
 *   
 *   // 使用规范值
 *   <div style={{ padding: specs.contentPadding }}>
 * }
 * ```
 * 
 * 注意：优先使用 CSS 媒体查询和 Tailwind 断点，
 * 只在需要 JS 逻辑判断时使用此 Hook。
 */

import { useState, useEffect, useMemo } from 'react';
import { 
  BREAKPOINTS, 
  PLATFORM_SPECS,
  getPlatformType,
  type PlatformType,
  type PlatformSpecsValue,
} from '../constants/breakpoints';

/**
 * 设备类型（基于 User Agent）
 */
export type DeviceType = 'ios' | 'android' | 'web';

/**
 * 平台信息接口
 */
export interface PlatformInfo {
  /** 当前平台类型（基于屏幕宽度） */
  platform: PlatformType;
  /** 设备类型（基于 UA） */
  device: DeviceType;
  /** 当前平台的设计规范 */
  specs: PlatformSpecsValue;
  /** 是否为移动端（手机或平板） */
  isMobile: boolean;
  /** 是否为手机 */
  isPhone: boolean;
  /** 是否为平板 */
  isTablet: boolean;
  /** 是否为桌面 */
  isDesktop: boolean;
  /** 是否为触摸设备 */
  isTouchDevice: boolean;
  /** 屏幕宽度 */
  screenWidth: number;
}

/**
 * 检测设备类型（基于 User Agent）
 */
function detectDevice(): DeviceType {
  if (typeof navigator === 'undefined') return 'web';
  
  const ua = navigator.userAgent.toLowerCase();
  if (/iphone|ipad|ipod/.test(ua)) return 'ios';
  if (/android/.test(ua)) return 'android';
  return 'web';
}

/**
 * 检测是否为触摸设备
 */
function detectTouchDevice(): boolean {
  if (typeof window === 'undefined') return false;
  return 'ontouchstart' in window || navigator.maxTouchPoints > 0;
}

/**
 * 获取初始屏幕宽度
 */
function getInitialWidth(): number {
  if (typeof window === 'undefined') return 1024; // SSR 默认桌面
  return window.innerWidth;
}

/**
 * 平台检测 Hook
 * 
 * 使用 matchMedia 监听断点变化，性能优于 resize 事件。
 */
export function usePlatform(): PlatformInfo {
  const [screenWidth, setScreenWidth] = useState(getInitialWidth);

  useEffect(() => {
    // 使用 matchMedia 监听关键断点变化
    const mqMobile = window.matchMedia(`(max-width: ${BREAKPOINTS.md - 1}px)`);
    const mqTablet = window.matchMedia(
      `(min-width: ${BREAKPOINTS.md}px) and (max-width: ${BREAKPOINTS.lg - 1}px)`
    );
    const mqDesktop = window.matchMedia(`(min-width: ${BREAKPOINTS.lg}px)`);

    const handleChange = () => {
      setScreenWidth(window.innerWidth);
    };

    // 监听断点变化
    mqMobile.addEventListener('change', handleChange);
    mqTablet.addEventListener('change', handleChange);
    mqDesktop.addEventListener('change', handleChange);

    return () => {
      mqMobile.removeEventListener('change', handleChange);
      mqTablet.removeEventListener('change', handleChange);
      mqDesktop.removeEventListener('change', handleChange);
    };
  }, []);

  // 缓存计算结果
  return useMemo(() => {
    const platform = getPlatformType(screenWidth);
    const device = detectDevice();
    const isTouchDevice = detectTouchDevice();
    const specs = PLATFORM_SPECS[platform];

    return {
      platform,
      device,
      specs,
      isMobile: platform === 'mobile' || platform === 'tablet',
      isPhone: platform === 'mobile',
      isTablet: platform === 'tablet',
      isDesktop: platform === 'desktop',
      isTouchDevice,
      screenWidth,
    };
  }, [screenWidth]);
}

/**
 * 仅获取平台类型（轻量版，不监听变化）
 * 
 * 用于初始化时的一次性判断
 */
export function getPlatformInfo(): Pick<PlatformInfo, 'platform' | 'device' | 'isMobile' | 'isDesktop'> {
  const width = getInitialWidth();
  const platform = getPlatformType(width);
  const device = detectDevice();

  return {
    platform,
    device,
    isMobile: platform === 'mobile' || platform === 'tablet',
    isDesktop: platform === 'desktop',
  };
}
