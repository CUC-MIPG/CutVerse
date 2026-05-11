/**
 * 统一的运行时配置读取：
 * - Vite: 使用 import.meta.env.VITE_*
 * - （兼容）如果未来又在 Node/SSR 场景使用，也允许从 process.env 读取
 */
type AnyEnv = Record<string, any>;

function getProcessEnv(): AnyEnv | undefined {
  // eslint-disable-next-line no-undef
  if (typeof process !== 'undefined' && (process as any).env) {
    // eslint-disable-next-line no-undef
    return (process as any).env as AnyEnv;
  }
  return undefined;
}

function getViteEnv(): AnyEnv {
  // import.meta 在 TS 里是标准的（Vite 提供具体字段）
  return import.meta.env as AnyEnv;
}

function readEnv(key: string): string | undefined {
  const viteEnv = getViteEnv();
  const v = viteEnv?.[key];
  if (typeof v === 'string' && v.trim()) return v;

  const p = getProcessEnv();
  const pv = p?.[key];
  if (typeof pv === 'string' && pv.trim()) return pv;

  return undefined;
}

export const API_URL = readEnv('VITE_API_URL') || 'http://localhost:8001';
export const LOCAL_ENGINE_URL = readEnv('VITE_LOCAL_ENGINE_URL') || 'http://localhost:8324';

/**
 * 获取 API URL（函数形式，方便动态获取）
 */
export function getApiUrl(): string {
  return API_URL;
}

/**
 * 获取 Local Engine URL（函数形式）
 */
export function getLocalEngineUrl(): string {
  return LOCAL_ENGINE_URL;
}
