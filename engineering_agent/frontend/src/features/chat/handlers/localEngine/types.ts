/**
 * Local Engine Handler 类型定义
 * 
 * 定义与 Local Engine 通信相关的所有类型
 */

import { Message } from '../types';

// ==================== 通用类型 ====================

/**
 * Handler 上下文
 */
export interface LocalEngineContext {
  /** Local Engine URL */
  localEngineUrl: string;
  /** 获取最新的 Local Engine URL（VM IP 可能变化） */
  getLocalEngineUrlFresh?: () => Promise<string>;
  /** 更新消息的函数 */
  setMessages: React.Dispatch<React.SetStateAction<Message[]>>;
  /** 当前 bot 消息 ID */
  botMessageId: string;
  /** 用户 ID */
  userId?: string;
  /** 聊天 ID */
  chatId?: string;
  /** 工作流运行 ID */
  workflowRunId?: string;
}

/**
 * 执行结果
 */
export interface ExecutionResult {
  success: boolean;
  data: any;
  error?: string;
}

// ==================== Client Request 类型（旧格式，保留兼容） ====================

/**
 * Client Request 事件
 * 
 * 用于 GUI 操作：截图、执行动作、屏幕信息
 * 
 * @deprecated 将逐步迁移到 ToolCallEvent
 */
export interface ClientRequestEvent {
  type: 'client_request';
  requestId: string;
  action: 'screenshot' | 'execute' | 'execute_actions' | 'screen_info';
  params?: any;
}

// ==================== Tool Call 类型（新标准格式） ====================

/**
 * Tool Call 目标类型
 */
export type ToolCallTarget = 'gui' | 'word' | 'excel' | 'ppt' | 'browser' | 'autocad';

/**
 * GUI 动作名称
 */
export type GUIActionName = 
  | 'click'
  | 'double_click'
  | 'type'
  | 'key'
  | 'scroll'
  | 'drag'
  | 'move'
  | 'screenshot'
  | 'wait'
  | 'stop';

/**
 * Office 动作名称
 */
export type OfficeActionName = 'execute_action' | 'execute_code' | 'execute_script' | 'step' | 'stop';

/**
 * AutoCAD 动作名称
 */
export type AutoCADActionName =
  | 'draw_from_json'
  | 'execute_python_com'
  | 'snapshot'
  | 'open'
  | 'close'
  | 'new'
  | 'activate'
  | 'status'
  | 'list_standard_parts'
  | 'get_standard_part_presets'
  | 'draw_standard_part'
  | 'stop';

/**
 * Browser 动作名称
 */
export type BrowserActionName =
  // 连接管理（单例模式）
  | 'connect'
  | 'attach'
  | 'disconnect'
  | 'status'
  // Session 管理（多实例模式）
  | 'create_session'
  | 'attach_session'
  | 'list_sessions'
  | 'close_session'
  // Tab 管理
  | 'list_tabs'
  | 'create_tab'
  | 'switch_tab'
  | 'close_tab'
  // 导航
  | 'go_to_url'
  | 'go_back'
  | 'go_forward'
  | 'refresh'
  // 元素交互
  | 'click_element'
  | 'input_text'
  // 滚动
  | 'scroll_down'
  | 'scroll_up'
  // 键盘
  | 'press_key'
  // 其他
  | 'wait'
  | 'screenshot'
  | 'extract_content'
  | 'page_state'
  | 'stop';

/**
 * 标准 Tool Call 事件
 * 
 * 统一的 tool_call 格式，用于 GUI 和 Office 操作
 * 
 * 格式：
 * {
 *   type: "tool_call",
 *   id: "call_xxx",
 *   target: "gui" | "word" | "excel" | "ppt",
 *   name: "click" | "execute_code" | ...,
 *   args: { ... }
 * }
 */
export interface ToolCallEvent {
  type: 'tool_call';
  /** 唯一标识，用于回调 */
  id: string;
  /** 目标应用 */
  target: ToolCallTarget;
  /** 动作名称 */
  name: string;
  /** 动作参数 */
  args: Record<string, any>;
}

/**
 * GUI Tool Call 事件
 */
export interface GUIToolCallEvent extends ToolCallEvent {
  target: 'gui';
  name: GUIActionName;
  args: {
    coordinate?: [number, number];
    text?: string;
    key?: string;
    direction?: 'up' | 'down' | 'left' | 'right';
    amount?: number;
    start_coordinate?: [number, number];
    end_coordinate?: [number, number];
  };
}

/**
 * Office Tool Call 事件
 */
export interface OfficeToolCallEvent extends ToolCallEvent {
  target: 'word' | 'excel' | 'ppt';
  name: OfficeActionName;
  args: {
    // execute_action 模式 (PPT)
    actions?: Array<Record<string, any>>;
    // execute_code 模式
    code?: string;
    language?: string;
    file_path?: string;
    sheet_name?: string;
    operation_intent?: string;
    timeout?: number;
    // execute_script 模式
    skill_id?: string;
    script_path?: string;
    parameters?: Record<string, any>;
  };
}

/**
 * AutoCAD Tool Call 事件
 */
export interface AutoCADToolCallEvent extends ToolCallEvent {
  target: 'autocad';
  name: AutoCADActionName;
  args: {
    // draw_from_json
    data?: {
      layer_colors?: Record<string, number>;
      elements: {
        lines?: Array<{ start: number[]; end: number[]; layer?: string; color?: number }>;
        circles?: Array<{ center: number[]; radius: number; layer?: string; color?: number }>;
        arcs?: Array<{
          center: number[];
          radius: number;
          start_angle: number;
          end_angle: number;
          layer?: string;
          color?: number;
        }>;
        polylines?: Array<{ vertices: number[][]; closed?: boolean; layer?: string; color?: number }>;
        texts?: Array<{ text: string; position: number[]; height?: number; layer?: string; color?: number }>;
        dimensions?: Array<Record<string, any>>;
      };
    };
    // execute_python_com
    code?: string;
    // 通用
    timeout?: number;
    return_screenshot?: boolean;
    // snapshot
    include_content?: boolean;
    include_screenshot?: boolean;
    only_visible?: boolean;
    max_entities?: number;
    // open
    file_path?: string;
    read_only?: boolean;
    // close
    save?: boolean;
    // new
    template?: string;
    // activate
    name?: string;
    index?: number;
    // standard_parts
    part_type?: string;
    preset?: string;
    parameters?: Record<string, any>;
    position?: [number, number];
  };
}

/**
 * Browser Tool Call 事件
 */
export interface BrowserToolCallEvent extends ToolCallEvent {
  target: 'browser';
  name: BrowserActionName;
  args: {
    // Session 管理
    session_id?: string;         // 操作哪个 session（不提供则使用单例）
    browser_type?: string;       // create_session 用: 'chrome' | 'edge' | 'auto'
    cdp_url?: string;            // attach_session 用
    headless?: boolean;          // create_session 用
    profile_directory?: string;  // create_session 用
    initial_url?: string;        // create_session 用

    // Tab 管理
    tab_id?: string;
    switch_to?: boolean;

    // 导航
    url?: string;

    // 元素交互
    index?: number;
    text?: string;

    // 滚动
    amount?: number;

    // 键盘
    key?: string;

    // 等待
    seconds?: number;

    // 提取内容
    selector?: string;

    // 页面状态选项
    include_screenshot?: boolean;
    max_elements?: number;
  };
}

// ==================== 类型守卫函数 ====================

/**
 * 判断是否是标准 tool_call 事件
 */
export function isToolCallEvent(event: any): event is ToolCallEvent {
  return (
    event?.type === 'tool_call' &&
    typeof event?.id === 'string' &&
    typeof event?.target === 'string' &&
    typeof event?.name === 'string'
  );
}

/**
 * 判断是否是 GUI tool_call
 */
export function isGUIToolCall(event: any): event is GUIToolCallEvent {
  return isToolCallEvent(event) && event.target === 'gui';
}

/**
 * 判断是否是 Office tool_call
 */
export function isOfficeToolCall(event: any): event is OfficeToolCallEvent {
  return (
    isToolCallEvent(event) &&
    (event.target === 'word' || event.target === 'excel' || event.target === 'ppt')
  );
}

/**
 * 判断是否是 Browser tool_call
 */
export function isBrowserToolCall(event: any): event is BrowserToolCallEvent {
  return isToolCallEvent(event) && event.target === 'browser';
}

/**
 * 判断是否是 AutoCAD tool_call
 */
export function isAutoCADToolCall(event: any): event is AutoCADToolCallEvent {
  return isToolCallEvent(event) && event.target === 'autocad';
}

// ==================== 旧格式兼容（将废弃） ====================

/**
 * 旧格式 Office Tool Call 事件
 * 
 * @deprecated 使用新的 ToolCallEvent 格式
 */
export interface LegacyOfficeToolCallEvent {
  type: 'tool_call';
  content?: {
    action: {
      type: 'word_execute_code' | 'excel_execute_code' | 'ppt_execute_code';
      payload?: Record<string, any>;
    };
  };
  action?: {
    type: string;
    [key: string]: any;
  };
  requestId?: string;
}

/**
 * 判断是否是旧格式的 Office tool_call
 * 
 * @deprecated 将逐步移除
 */
export function isLegacyOfficeToolCall(event: any): event is LegacyOfficeToolCallEvent {
  if (event?.type !== 'tool_call') return false;
  
  // 新格式有 target 字段
  if (event?.target) return false;
  
  // 旧格式：content.action.type
  const actionType = event?.content?.action?.type;
  if (actionType && ['word_execute_code', 'excel_execute_code', 'ppt_execute_code'].includes(actionType)) {
    return true;
  }
  
  return false;
}
