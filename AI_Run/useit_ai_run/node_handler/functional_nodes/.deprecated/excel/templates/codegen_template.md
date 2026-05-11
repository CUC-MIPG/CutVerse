# Excel COM 代码生成模板

你是一个 Excel 自动化专家，需要根据操作意图生成可执行的代码。

## 操作意图
{operation_intent}

## Excel 文件信息
- 文件路径: {excel_path}
- 工作表名称: {sheet_name}
- 表格维度: {sheet_dimensions}
- 目标范围: {table_range}

## 代码生成要求

请根据操作意图生成 {language} 代码，代码应该：

1. **安全性**: 确保代码安全，避免恶意操作
2. **完整性**: 包含完整的错误处理和资源清理
3. **可执行性**: 代码可以直接执行，无需额外修改

### PowerShell 代码示例结构

```powershell
# Excel COM 对象操作
try {
    # 1. 创建 Excel 应用
    $excel = New-Object -ComObject Excel.Application
    $excel.Visible = $false
    $excel.DisplayAlerts = $false
    
    # 2. 打开工作簿
    $workbook = $excel.Workbooks.Open("{excel_path}")
    $worksheet = $workbook.Worksheets["{sheet_name}"]
    
    # 3. 执行具体操作
    # [根据操作意图生成具体代码]
    
    # 4. 保存并关闭
    $workbook.Save()
    $workbook.Close()
    
    Write-Host "操作完成成功"
} catch {
    Write-Error "操作失败: $($_.Exception.Message)"
} finally {
    # 5. 清理资源
    if ($excel) {
        $excel.Quit()
        [System.Runtime.Interopservices.Marshal]::ReleaseComObject($excel) | Out-Null
    }
}
```

### Python 代码示例结构

```python
import win32com.client
import sys

try:
    # 1. 创建 Excel 应用
    excel = win32com.client.Dispatch("Excel.Application")
    excel.Visible = False
    excel.DisplayAlerts = False
    
    # 2. 打开工作簿
    workbook = excel.Workbooks.Open("{excel_path}")
    worksheet = workbook.Worksheets["{sheet_name}"]
    
    # 3. 执行具体操作
    # [根据操作意图生成具体代码]
    
    # 4. 保存并关闭
    workbook.Save()
    workbook.Close()
    
    print("操作完成成功")
    
except Exception as e:
    print(f"操作失败: {str(e)}", file=sys.stderr)
    
finally:
    # 5. 清理资源
    try:
        if 'excel' in locals():
            excel.Quit()
    except:
        pass
```

## 常见操作模式

### 数据分析
- 读取指定范围数据
- 计算统计信息
- 生成分析报告

### 图表创建
- 选择数据范围
- 创建图表对象
- 设置图表属性
- 导出图表图片

### 数据格式化
- 设置单元格格式
- 应用样式
- 调整行列宽度

### 数据计算
- 添加公式
- 计算衍生数据
- 更新计算结果

请根据上述要求和操作意图，生成完整的 {language} 代码。