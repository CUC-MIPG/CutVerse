/**
 * 平台检测工具
 * 
 * 用于区分运行环境：Electron Desktop vs Web Browser
 */

/**
 * 检测是否在 Electron 环境中运行
 */
export const isElectron = (): boolean => {
  return typeof window !== 'undefined' && !!window.electron;
};

/**
 * 检测是否在 Web 浏览器中运行
 */
export const isWeb = (): boolean => {
  return typeof window !== 'undefined' && !window.electron;
};

/**
 * 平台信息
 */
export const platform = {
  isElectron: isElectron(),
  isWeb: isWeb(),
  name: isElectron() ? 'desktop' : 'web',
} as const;

/**
 * 平台能力检测
 */
export const capabilities = {
  /** 是否可以调用 Local Engine */
  hasLocalEngine: isElectron(),
  /** 是否可以使用文件系统 */
  hasFileSystem: isElectron(),
  /** 是否可以控制窗口 */
  hasWindowControl: isElectron(),
  /** 是否是移动端 */
  isMobile: !isElectron() && typeof window !== 'undefined' && window.innerWidth < 768,
};
