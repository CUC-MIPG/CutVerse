# 01_Agent_Desktop - API 接口规范

**版本**: v1。0
**基准 URL**: `http://localhost:port/api/v1` (具体端口由安装时配置决定，默认 8000)

本接口服务运行在 **Host（宿主机）** 侧（如果是管理 VM 的部分）或 **Container/VM（容器内部）** 侧（如果是执行命令的部分）。

## 1. 基础设施管理 (Host Side)
### 1.0 初始化安装 Container/VM (Provisioning)
*   **Endpoint**: `POST /vm/create`
*   **描述**: 从零创建一个新的虚拟环境，指定根据用户指定的下载路径、以及参数，实现下载，安装，配置全过程。默认用户名是AgentUser，密码是MySecretPassword!
*   **Request**:
    ```json
    {
      "source_image": "C:\\Images\\win10_lite.iso", // 或预制包路径
      "config": {
        "cpu_cores": 2,
        "memory_mb": 4096,
        "disk_size_gb": 40
      },
      "agent_user_password": "MySecretPassword!" // 设置内置账户密码
    }
    ```
*   **Response**:
    ```json
    {
      "job_id": "install_job_888",
      "status": "installing",
      "estimated_time_seconds": 600
    }
    ```

### 1.1 初始化进度查询 (WebSocket)
*   **Endpoint**: `WS /vm/notifications`
*   **描述**: 客户端连接此 WebSocket 获取异步任务（如安装、快照）的实时进度。
*   **Server Message Example**:
    ```json
    {
      "type": "job_progress",
      "job_id": "install_job_888",
      "progress": 45, // 0-100
      "status_text": "正在下载基础镜像 (1.2GB / 3.0GB)...",
      "step": "downloading", // "extracting", "configuring", "finished", "failed"
      "error_message": null
    }
    ```

### 1.2 获取环境状态
*   **Endpoint**: `GET /vm/status`
*   **描述**: 检查虚拟机/容器是否正在运行，以及资源占用情况。
*   **Response**:
    ```json
    {
      "status": "running", // "stopped", "starting", "error"
      "cpu_usage": 15.5,
      "memory_usage_mb": 2048,
      "ip_address": "192.168.10.2",
      "rdp_port": 3389
    }
    ```

### 1.3 启动/停止环境
*   **Endpoint**: `POST /vm/power`
*   **Request**:
    ```json
    {
      "action": "start" // "stop", "restart"
    }
    ```
*   **Response**:
    ```json
    {
      "job_id": "job_12345",
      "status": "accepted"
    }
    ```

### 1.4 快照管理
*   **Endpoint**: `POST /vm/snapshot`
*   **Request**:
    ```json
    {
      "action": "create", // "restore", "delete"
      "name": "snapshot_before_task"
    }
    ```



## 2. 远程命令执行 (Container Side)

### 2.1 执行 PowerShell 命令
*   **Endpoint**: `POST /exec/powershell`
*   **描述**: 在容器内执行 PowerShell 脚本，并等待返回结果（同步）。
*   **Request**:
    ```json
    {
      "command": "Get-Service | Where-Object {$_.Status -eq 'Running'}",
      "timeout_seconds": 30
    }
    ```
*   **Response**:
    ```json
    {
      "exit_code": 0,
      "stdout": "Status   Name               DisplayName\n------   ----               -----------\nRunning  Spooler            Print Spooler...",
      "stderr": ""
    }
    ```

### 2.2 异步执行 EXE
*   **Endpoint**: `POST /exec/process`
*   **描述**: 启动一个后台进程（如 Python 脚本或 GUI 程序），立即返回 PID。
*   **Request**:
    ```json
    {
      "path": "C:\\Apps\\MyTool.exe",
      "arguments": ["--config", "config.json"],
      "working_dir": "C:\\Apps",
      "hide_window": true
    }
    ```
*   **Response**:
    ```json
    {
      "pid": 4567,
      "status": "started"
    }
    ```

## 3. 服务运维 (Service Ops)

### 3.1 安装软件/服务
*   **Endpoint**: `POST /ops/install`
*   **描述**: 指示下载并安装软件。
*   **Request**:
    ```json
    {
      "name": "python_3.10",
      "type": "exe", // "msi", "zip", "pip"
      "source_url": "http://host.internal/downloads/python-3.10.exe",
      "install_args": "/quiet PrependPath=1",
      "register_service": false // 是否注册为 Windows 服务
    }
    ```

### 3.2 远程更新文件
*   **Endpoint**: `POST /ops/update-file`
*   **描述**: 强制替换正在运行的 exe (需先杀进程)。
*   **Request**:
    ```json
    {
      "target_path": "C:\\Agent\\worker.exe",
      "download_url": "http://host.internal/updates/worker_v2.exe",
      "restart_service_name": "AgentWorker" // 更新后重启的服务名
    }
    ```

## 4. 文件传输 (File Transfer)
**说明**: 提供文件在宿主机与容器/VM之间的传输能力。

### 4.1 单文件上传 (Host -> VM)
*   **Endpoint**: `POST /fs/upload`
*   **Content-Type**: `multipart/form-data`
*   **Form Data**:
    *   `file`: (Binary) 来自 Host 的文件流。
    *   `vm_destination_path`: `C:\Workspace\Input\data.xlsx` (VM 内部的绝对路径)。

### 4.2 批量上传 (Host -> VM)
*   **Endpoint**: `POST /fs/batch-upload`
*   **Content-Type**: `multipart/form-data`
*   **Description**: 上传多个文件。支持保持相对路径结构。
*   **Form Data**:
    *   `files[]`: (Binary List) 来自 Host 的多文件流数组。
    *   `relative_paths[]`: (String List) 每个文件相对于根目录的路径 (例如 `["src/main.py", "assets/logo.png"]`)。
    *   `vm_destination_root`: `C:\Workspace\ProjectA\` (VM 内部的目标根目录)。
    *   `overwrite`: true

### 4.3 单文件下载 (VM -> Host)
*   **Endpoint**: `GET /fs/download`
*   **Description**: 获取 VM 内部指定文件的二进制流。
*   **Query Params**:
    *   `vm_source_path`: `C:\Workspace\Output\result.dwg` (VM 内部的绝对路径)。
    *   `host_destination_path`: `C:\Workspace\Output\result.dwg` (Host 内部的目标路径)。

### 4.4 批量下载 (VM -> Host)
*   **Endpoint**: `POST /fs/batch-download`
*   **Description**: 下载 VM 内的多个文件或文件夹。服务端打包为流返回。
*   **Request Body**:
    ```json
    {
      "vm_source_paths": ["C:\\Workspace\\Output\\A.dwg", "C:\\Workspace\\Output\\Logs\\"], // VM 内部路径列表
      "host_destination_path": "C:\Workspace\Output",  // (Host 内部的目标根目录)
      "preserve_structure": true
    }
    ```
*   **Response**: Binary Stream (Application/Octet-Stream)

## 5. RDP 连接信息

### 5.1 获取 RDP 凭证
*   **Endpoint**: `GET /rdp/config`
*   **Response**:
    ```json
    {
      "host": "127.0.0.1",
      "port": 33891, // 映射后的端口
      "username": "AgentUser",
      "password": "SecurePassword123!",
      "security_layer": "rdp" // "nla", "rdp"
    }
    ```
