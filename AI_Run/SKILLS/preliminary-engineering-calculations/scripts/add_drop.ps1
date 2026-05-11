# ==========================================
# add_drop.ps1 - Add Drop (添加跌水)
# ==========================================
# Inserts a vertical drop at row $i, then creates a new row below with
# adjusted formulas for station number, channel bottom elevation, and
# copies relevant column formulas.
#
# Column references:
#   Layout "A" (standard): hardcoded 控制=A, 桩号=C, 地面=D-F, 渠底=G, H=渠底copy, I=extra, 差値=J, 比降=K
#   Layout != "A" (neat / custom): uses $controlCol, $stationCol, $channelBottomCol, $slopeCol params + whole-row copy
# ==========================================

param(
    [int]$i,                           # 跌水标记行号
    [double]$dropValue = 2.2,          # 跌水值 (2.2 或 0.5)
    [string]$Layout = "A",             # 布局: "A" (standard) 或其他
    [string]$controlCol = "A",         # 控制列 (non-A layout)
    [string]$stationCol = "B",         # 桩号列 (non-A layout)
    [string]$channelBottomCol = "D",   # 渠底列 (non-A layout)
    [string]$slopeCol = "F"            # 比降列 (non-A layout)
)

$excel = [Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
$sheet = $excel.ActiveSheet

if ($Layout -ne "A") {
    # --- Non-A layout (neat / custom): whole-row copy + targeted overwrites ---

    # 1. Set drop marker and color (orange = 49407)
    $sheet.Range("${controlCol}$i").Value2 = "跌水$dropValue"
    $sheet.Range("${controlCol}$i").Interior.Color = 49407

    # 2. Insert new row below row $i
    $sheet.Rows.Item($i + 1).Insert()
    $newRow = $i + 1

    # 3. Whole-row copy row i → newRow (formulas: -4123 = xlPasteFormulas)
    $sheet.Rows.Item($i).Copy()
    $sheet.Rows.Item($newRow).PasteSpecial(-4123)

    # 4. Overwrite station: =<stationCol>{i}+3
    $sheet.Range("${stationCol}$newRow").Formula = "=${stationCol}$i+3"

    # 5. Overwrite channel bottom: =<channelBottomCol>{i}-dropValue
    $sheet.Range("${channelBottomCol}$newRow").Formula = "=${channelBottomCol}$i-$dropValue"

    # 6. Fix next row channel bottom formula
    $nextRow = $i + 2
    $formulaString = "=ROUND(${channelBottomCol}$newRow-(${stationCol}$nextRow-${stationCol}$newRow)*${slopeCol}$newRow,2)"
    $sheet.Range("${channelBottomCol}$nextRow").Formula = $formulaString
} else {
    # --- Layout A (standard) ---

    # 1. Set drop marker and color (orange = 49407)
    $sheet.Range("A$i").Value2 = "跌水$dropValue"
    $sheet.Range("A$i").Interior.Color = 49407

    # 2. Insert new row below row $i
    $sheet.Rows.Item($i + 1).Insert()
    $newRow = $i + 1

    # 桩号(C): =C{i}+3
    $sheet.Range("C$newRow").Formula = "=C$i+3"
    # 渠底(G): =G{i}-dropValue
    $sheet.Range("G$newRow").Formula = "=G$i-$dropValue"
    # 地面(D-F): copy formulas
    $sheet.Range("D$i" + ":F$i").Copy()
    $sheet.Range("D$newRow" + ":F$newRow").PasteSpecial(-4123)
    # 差値(J) and 比降(K): copy formulas
    $sheet.Range("J$i" + ":K$i").Copy()
    $sheet.Range("J$newRow" + ":K$newRow").PasteSpecial(-4123)
    # I column: copy formula
    $sheet.Range("I$i").Copy()
    $sheet.Range("I$newRow").PasteSpecial(-4123)
    # Next row channel bottom recalculation
    $nextRow = $i + 2
    $formulaString = "=ROUND(G$newRow-(C$nextRow-C$newRow)*K$newRow,2)"
    $sheet.Range("G$nextRow").Formula = $formulaString
    # Copy G column value to H column (渠底 value sync)
    $sheet.Range("H$newRow").Value2 = $sheet.Range("G$newRow").Value2
}

# Clear clipboard
$sheet.Application.CutCopyMode = 0

Write-Output "OK: add_drop at row $i, drop=$dropValue, layout=$Layout"
