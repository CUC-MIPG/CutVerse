/**
 * 共享组件
 * Desktop 和 Web 都可以使用
 */

// 基础 UI 组件
export { AlertDialog } from '../../components/AlertDialog';
export { DropdownMenu } from '../../components/DropdownMenu';
export { CircuitBackground } from '../../components/CircuitBackground';
export { AuthLayout } from '../../components/AuthLayout';

// Chat 组件 - 核心共享
export { ChatMessage } from '../../features/chat/components/ChatMessage';
export { ChatInput } from '../../features/chat/components/ChatInput';
export { LoadingSpinner, SuccessIcon, ErrorIcon } from '../../features/chat/components/StatusIcons';
