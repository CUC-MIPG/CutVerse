/**
 * 远程任务 API 客户端
 * 
 * Web 端专用服务，用于与 Backend 的远程任务 API 交互
 */

import { getApiUrl } from '../../config/runtimeEnv';

export interface RemoteTaskSubmitRequest {
  message: string;
  user_id: string;
}

export interface RemoteTaskSubmitResponse {
  task_id?: string;
  status: string;
  message: string;
  pc_state?: string;
  queued?: boolean;
}

export interface TaskResult {
  status: 'pending' | 'completed';
  result?: {
    success: boolean;
    result?: string;
    error?: string;
    screenshot?: string;
  };
}

export interface PCStatus {
  state: string;
  current_task_id: string | null;
  current_task_source: 'local' | 'remote' | null;
  current_task_message: string | null;
  is_busy: boolean;
  is_available_for_remote: boolean;
}

class RemoteTaskApi {
  private baseUrl: string;

  constructor() {
    this.baseUrl = getApiUrl();
  }

  /**
   * 提交远程任务
   */
  async submitTask(request: RemoteTaskSubmitRequest): Promise<RemoteTaskSubmitResponse> {
    const response = await fetch(`${this.baseUrl}/api/v1/remote/task`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(request),
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    return response.json();
  }

  /**
   * 查询任务结果
   */
  async getTaskResult(taskId: string): Promise<TaskResult> {
    const response = await fetch(`${this.baseUrl}/api/v1/remote/result/${taskId}`);

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    return response.json();
  }

  /**
   * 查询 PC 状态
   */
  async getPCStatus(userId: string): Promise<PCStatus> {
    const response = await fetch(`${this.baseUrl}/api/v1/remote/pc-status/${userId}`);

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    return response.json();
  }

  /**
   * 查询用户任务统计
   */
  async getUserStatus(userId: string): Promise<{
    pending_count: number;
    running_count: number;
    total_count: number;
  }> {
    const response = await fetch(`${this.baseUrl}/api/v1/remote/status/${userId}`);

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    return response.json();
  }
}

// 导出单例
export const remoteTaskApi = new RemoteTaskApi();
