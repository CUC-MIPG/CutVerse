# ==========================================
# 变量定义区 (请替换 ___)
# ==========================================
$targetRow = ___          # 目标行号 (即变量 i)
$endRow    = ___          # 生效截止行号 (下一个控制点前一行或数据末尾)
$newSlope  = ___          # 新的比降值 (例如 0.005)
# ==========================================

# 1. 设置 [控制] (A列) 标识和颜色 (红色 = 255)
$sheet.Range("A$targetRow").Value2 = "接消力池"
$sheet.Range("A$targetRow").Interior.Color = 255

# 2. 在 [比降] (F列) 写入新的比降值
# 原 K 列操作改为 F 列，直接存入数值以供计算
$sheet.Range("F$targetRow").Value2 = $newSlope

# (已删除原步骤 3：显示公式 "1/...", 因为 F 列现在承载数值功能，且无额外列可用)

# 3. 将 [比降] (F列) 数值向下填充到指定范围
$sheet.Range("F$targetRow").Copy()
$sheet.Range("F$targetRow" + ":F" + $endRow).PasteSpecial(-4163) # xlPasteValues (只粘贴数值)

# 4. 清除剪贴板状态
$sheet.Application.CutCopyMode = 0