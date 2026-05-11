# ==========================================
# 变量定义区 (请替换 ___)
# ==========================================
$targetRow = ___          # 目标行号 (即变量 i)
$endRow    = ___          # 生效截止行号 (下一个控制点前一行或数据末尾)
$newSlope  = ___          # 新的比降值 (例如 0.005)
# ==========================================

# 1. 设置 控制 列标识和颜色 (红色 = 255)
$sheet.Range("A$targetRow").Value2 = "接消力池"
$sheet.Range("A$targetRow").Interior.Color = 255

# 2. 在 比降 列写入新的比降值
$sheet.Range("K$targetRow").Value2 = $newSlope

# 3. 在 比降 列写入显示公式: ="1/"&ROUND(1/Ki,0)
# 注意：PowerShell 中字符串拼接需准确
$sheet.Range("F$targetRow").Formula = '="1/"&ROUND(1/K' + $targetRow + ',0)'

# 4. 将 比降 列数值向下填充到指定范围
# 这里的逻辑是将新设定的比降值(Value)赋给下游
$sheet.Range("K$targetRow").Copy()
$sheet.Range("K$targetRow" + ":K" + $endRow).PasteSpecial(-4163) # xlPasteValues (只粘贴数值)

# 清除剪贴板状态
$sheet.Application.CutCopyMode = 0