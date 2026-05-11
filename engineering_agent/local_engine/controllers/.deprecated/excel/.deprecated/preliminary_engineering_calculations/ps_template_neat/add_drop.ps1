# ==========================================
# 变量定义区 (请替换 ___)
# ==========================================
$i = ___                  # 跌水所在的行号 (变量 i)
$dropValue = ___          # 跌水值 (例如 2.2 或 0.5)
# ==========================================

# 1. [控制] 在行 i 的 A 列写入标识和颜色 (橙色 = 49407)
$sheet.Range("A$i").Value2 = "跌水$dropValue"
$sheet.Range("A$i").Interior.Color = 49407

# 2. 在 i+1 行插入新行
$sheet.Rows.Item($i + 1).Insert()

# 定义新插入行的行号
$newRow = $i + 1

# 3. 在新行 (i+1) 写入 [桩号] 和 [渠底] 列公式
# [桩号] (B列): =上一行桩号(B) + 3
$sheet.Range("B$newRow").Formula = "=B$i+3"
# [渠底] (D列): =上一行渠底(D) - 跌水值
$sheet.Range("D$newRow").Formula = "=D$i-$dropValue"

# 4. 复制公式区域
# [地面] (C列): 复制公式
$sheet.Range("C$i").Copy()
$sheet.Range("C$newRow").PasteSpecial(-4123) # xlPasteFormulas

# [差值] (E列) 和 [比降] (F列): 复制公式
$sheet.Range("E$i" + ":F$i").Copy()
$sheet.Range("E$newRow" + ":F$newRow").PasteSpecial(-4123)

$nextRow = $i + 2

# 5. [渠底] (D列) 下一行写入计算公式
# 逻辑：当前行渠底 - (下一行桩号 - 当前行桩号) * 当前行比降
# 对应关系：渠底->D, 桩号->B, 比降->F
$formulaString = "=ROUND(D$newRow-(B$nextRow-B$newRow)*F$newRow,2)"
$sheet.Range("D$nextRow").Formula = $formulaString

# 6. 清除剪贴板状态
$sheet.Application.CutCopyMode = 0