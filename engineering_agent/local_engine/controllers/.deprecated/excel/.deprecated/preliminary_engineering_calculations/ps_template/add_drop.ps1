# ==========================================
# 变量定义区 (请替换 ___)
# ==========================================
$i = ___                  # 跌水所在的行号 (变量 i)
$dropValue = ___          # 跌水值 (例如 2.2 或 0.5)
# ==========================================

# 1. 在行 i 的 控制 列写入标识和颜色 (橙色 = 49407)
$sheet.Range("A$i").Value2 = "跌水$dropValue"
$sheet.Range("A$i").Interior.Color = 49407

# 2. 在 i+1 行插入新行
# 注意：Excel COM 中 Rows(n).Insert() 会在第 n 行前插入，原第 n 行变为 n+1
$sheet.Rows.Item($i + 1).Insert()

# 定义新插入行的行号
$newRow = $i + 1

# 3. 在新行 (i+1) 写入 桩号 列和 渠底 列公式
# 桩号列: =桩号列(i)+3
$sheet.Range("C$newRow").Formula = "=C$i+3"
# 渠底列: =渠底列(i)-跌水值
$sheet.Range("G$newRow").Formula = "=G$i-$dropValue"

# --- 复制公式区域 (D-F, J-K 以及 I 列) ---
# 复制 地面，地面线等其他列公式
$sheet.Range("D$i" + ":F$i").Copy()
$sheet.Range("D$newRow" + ":F$newRow").PasteSpecial(-4123) # xlPasteFormulas

# 复制 差值和比降 列公式
$sheet.Range("J$i" + ":K$i").Copy()
$sheet.Range("J$newRow" + ":K$newRow").PasteSpecial(-4123)


# [新增] 复制 I 列公式
$sheet.Range("I$i").Copy()
$sheet.Range("I$newRow").PasteSpecial(-4123)

$nextRow = $i + 2

# [渠底列] 写入复杂公式
$formulaString = "=ROUND(G$newRow-(C$nextRow-C$newRow)*K$newRow,2)"
$sheet.Range("G$nextRow").Formula = $formulaString

# [H列] 需求：H列值用G列的值填充 (复制值而不是公式)
# -----------------------------------------------------------
# 实现代码：直接将 G 列的计算结果赋值给 H 列
$sheet.Range("H$newRow").Value2 = $sheet.Range("G$newRow").Value2
# -----------------------------------------------------------


# 5. 清除剪贴板状态
$sheet.Application.CutCopyMode = 0