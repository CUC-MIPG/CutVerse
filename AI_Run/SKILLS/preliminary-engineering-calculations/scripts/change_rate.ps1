# ==========================================
# change_rate.ps1 - Modify Slope (修改比降)
# ==========================================
# Sets a new control point ("接消力池") at $targetRow with a reduced slope value,
# then fills that slope downstream through $endRow.
#
# Column references:
#   Layout "A" (standard): hardcoded 控制=A, 比降=K, 比降显示=F
#   Layout != "A" (neat / custom): uses $controlCol, $slopeCol params
# ==========================================

param(
    [int]$targetRow,           # 控制点行号
    [int]$endRow,              # 最後应用比降的行号
    [double]$newSlope,         # 新的比降値 (e.g. 0.007, 0.005, 0.002, 0.001)
    [string]$Layout = "A",    # 布局: "A" (standard) 或其他
    [string]$controlCol = "A", # 控制列 (non-A layout)
    [string]$slopeCol = "F"    # 比降列 (non-A layout)
)

$excel = [Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
$sheet = $excel.ActiveSheet

if ($Layout -ne "A") {
    # --- Non-A layout (neat / custom): single 比降 column ---
    # 1. Set control marker and color (red = 255)
    $sheet.Range("${controlCol}$targetRow").Value2 = "接消力池"
    $sheet.Range("${controlCol}$targetRow").Interior.Color = 255
    # 2. Set slope and fill downstream
    $sheet.Range("${slopeCol}$targetRow").Value2 = $newSlope
    $sheet.Range("${slopeCol}$targetRow").Copy()
    $sheet.Range("${slopeCol}${targetRow}:${slopeCol}${endRow}").PasteSpecial(-4163)
} else {
    # --- Layout A (standard): separate 比降 value (K) and display (F) columns ---
    # 1. Set control marker and color (red = 255)
    $sheet.Range("A$targetRow").Value2 = "接消力池"
    $sheet.Range("A$targetRow").Interior.Color = 255
    # 2. Write new slope value to 比降 column (K)
    $sheet.Range("K$targetRow").Value2 = $newSlope
    # Write display formula to 比降显示 column (F): ="1/"&ROUND(1/K{row},0)
    $sheet.Range("F$targetRow").Formula = '="1/"&ROUND(1/K' + $targetRow + ',0)'
    # Fill slope value downstream (K column, paste values only)
    $sheet.Range("K$targetRow").Copy()
    $sheet.Range("K${targetRow}:K${endRow}").PasteSpecial(-4163)
}

# Clear clipboard
$sheet.Application.CutCopyMode = 0

Write-Output "OK: change_rate at row $targetRow, slope=$newSlope, endRow=$endRow, layout=$Layout"
