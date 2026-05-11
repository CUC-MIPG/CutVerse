# Windows Session 0 隔离问题

## 问题描述

在 VM 中部署 `computer_server` 服务后，截图和鼠标操作失败，报错：

```
pywintypes.error: (1459, 'GetCursorPos', 'This operation requires an interactive window station.')
OSError: screen grab failed
```

**症状**：
- 双击 exe 手动运行：✅ 正常
- 作为计划任务/服务自动启动：❌ 失败

## 问题原因

### Windows Session 隔离机制

从 Windows Vista 开始，Windows 引入了 **Session 0 隔离** 安全特性：

| Session | 运行环境 | 桌面访问 | 典型用户 |
|---------|---------|---------|---------|
| Session 0 | 非交互式 | ❌ 无法访问 | SYSTEM、服务账户 |
| Session 1+ | 交互式 | ✅ 可以访问 | 登录的用户 |

当程序以 **SYSTEM 账户** 或作为 **Windows 服务** 运行时，它会在 Session 0 中执行，导致：
- 无法截图（`ImageGrab.grab()` 失败）
- 无法获取鼠标位置（`GetCursorPos()` 失败）
- 无法操作键盘/鼠标

### 我们的问题

`serviceDeployer.ts` 中注册计划任务时使用了 SYSTEM 账户：

```powershell
# 旧配置（错误）
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
```

这导致 `computer_server` 在 Session 0 中运行。

## 解决方案

### 方案对比

| 服务 | 需要桌面访问 | 推荐配置 |
|------|------------|---------|
| `computer_server` | ✅ 是（截图、鼠标、键盘） | 以登录用户身份运行 |
| `local_engine` | ❌ 否（只是 API 网关） | SYSTEM 账户即可 |

### 修复方案

修改 `computer_server` 的计划任务配置：

```powershell
# 新配置（正确）
$trigger = New-ScheduledTaskTrigger -AtLogon           # 用户登录时启动
$principal = New-ScheduledTaskPrincipal -UserId 'useit' -LogonType Interactive -RunLevel Highest
```

关键变化：
- **触发器**：`AtStartup` → `AtLogon`（用户登录时启动，而不是系统启动时）
- **运行账户**：`SYSTEM` → `useit`（以登录用户身份运行）
- **登录类型**：`ServiceAccount` → `Interactive`（交互式会话）

## 代码修改

### `frontend/electron/services/serviceDeployer.ts`

```typescript
private async registerServiceInVm(...) {
  // computer_server 需要访问桌面，必须以登录用户身份运行
  const needsInteractiveSession = serviceKey === 'computer_server';

  await this.runInVm(vmName, username, password, `
    if ($needsInteractive) {
      # computer_server: 以登录用户身份运行
      $trigger = New-ScheduledTaskTrigger -AtLogon
      $principal = New-ScheduledTaskPrincipal -UserId '${username}' -LogonType Interactive -RunLevel Highest
    } else {
      # local_engine: SYSTEM 账户即可
      $trigger = New-ScheduledTaskTrigger -AtStartup
      $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
    }
    ...
  `);
}
```

## 手动修复已部署的 VM

如果 VM 已经部署了旧配置，可以手动修复：

### 方法 1：PowerShell 远程修复

```powershell
$secPassword = ConvertTo-SecureString '12345678' -AsPlainText -Force
$cred = New-Object System.Management.Automation.PSCredential ('useit', $secPassword)

Invoke-Command -VMName 'UseIt-Dev-VM-1' -Credential $cred -ScriptBlock {
    # 停止旧进程
    Stop-Process -Name 'computer_server' -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 2
    
    # 删除旧任务
    Unregister-ScheduledTask -TaskName 'UseItComputerServer' -Confirm:$false -ErrorAction SilentlyContinue
    
    # 创建新任务（以 useit 用户身份运行）
    $action = New-ScheduledTaskAction -Execute 'C:\UseIt\services\computer_server\computer_server.exe' -WorkingDirectory 'C:\UseIt\services\computer_server'
    $trigger = New-ScheduledTaskTrigger -AtLogon
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
    $principal = New-ScheduledTaskPrincipal -UserId 'useit' -LogonType Interactive -RunLevel Highest
    
    Register-ScheduledTask -TaskName 'UseItComputerServer' -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force | Out-Null
    
    # 启动任务
    Start-ScheduledTask -TaskName 'UseItComputerServer'
}
```

### 方法 2：在 VM 中手动操作

1. 打开 **任务计划程序** (`taskschd.msc`)
2. 找到 `UseItComputerServer` 任务
3. 右键 → **属性**
4. **常规** 选项卡：
   - 更改用户为 `useit`
5. **触发器** 选项卡：
   - 删除 "启动时" 触发器
   - 添加 "登录时" 触发器
6. 保存并手动运行任务

## 验证修复

### 检查进程 Session ID

```powershell
# 在 VM 中运行
$proc = Get-Process -Name 'computer_server'
Write-Host "Session ID: $($proc.SessionId)"

# Session 0 = 非交互式（错误）
# Session 1+ = 交互式（正确）
```

### 测试脚本

```bash
python test_mini_server.py <VM_IP> 8080
```

修复后应该看到：
- ✅ Screenshot: 成功
- ✅ Get Cursor Position: 成功
- ✅ Screen Size: 正确的分辨率（如 1920x1080，而不是 1024x768）

## 注意事项

1. **用户必须登录**：由于使用 `AtLogon` 触发器，`computer_server` 只有在用户登录后才会启动。如果 VM 重启后没有用户登录，服务不会自动运行。

2. **自动登录**：建议配置 VM 自动登录，确保服务能自动启动：
   ```powershell
   # 在 VM 中配置自动登录
   $RegPath = "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon"
   Set-ItemProperty -Path $RegPath -Name "AutoAdminLogon" -Value "1"
   Set-ItemProperty -Path $RegPath -Name "DefaultUserName" -Value "useit"
   Set-ItemProperty -Path $RegPath -Name "DefaultPassword" -Value "12345678"
   ```

3. **重新部署**：修改 `serviceDeployer.ts` 后，新部署的 VM 会自动使用正确配置。已部署的 VM 需要重新部署或手动修复。

## 相关文件

- `frontend/electron/services/serviceDeployer.ts` - 服务部署逻辑
- `local_engine/mini_computer_server/server.py` - Mini Computer Server 实现
- `local_engine/check_vm_task.ps1` - VM 任务检查脚本
- `local_engine/test_mini_server.py` - 测试脚本




