# Excel COM Code Generation

Generate executable {language} code for Excel COM operations.

**Input:**
- File: {excel_path}
- Sheet: {sheet_name} ({sheet_dimensions})
- Table range: {table_range}
- Intent: {operation_intent}

## ⚠️ CRITICAL RULES

1. **English only**: Variables, comments, logs (cell values can be Chinese)
2. **PS 5.1 compatible**: No `??` or `?.` operators - use `if-else`
3. **Variable syntax**: MUST use `${var}` when followed by colon or in strings
   - ❌ WRONG: `"Error in row $r: message"` (Parser error!)
   - ✅ CORRECT: `"Error in row ${r}: message"`
4. **Null handling**: Always check `if ($null -ne $value)`
5. **Error handling**: Use try-catch for operations that may fail
6. **Check data types**: Cells may contain formulas, numbers, or text - check actual values
7. **Respect table range**: If table_range is specified, ONLY operate within that range - do not modify data outside it

## Code Template

```powershell
$excel = $null; $workbook = $null; $attachedToExisting = $false

try {
    # Setup Excel
    try {
        $excel = [System.Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
        $attachedToExisting = $true
    } catch {
        $excel = New-Object -ComObject Excel.Application
        $excel.Visible = $true
    }

    # Find or open workbook
    $targetPath = "{excel_path}"
    foreach ($wb in $excel.Workbooks) {
        if ($wb.FullName -eq $targetPath) { $workbook = $wb; break }
    }
    if (-not $workbook) { $workbook = $excel.Workbooks.Open($targetPath) }

    # Get worksheet
    $sheet = $workbook.Worksheets.Item("{sheet_name}")

    # === YOUR OPERATIONS HERE ===
    # Insert generated code based on operation intent

    # Save (DO NOT close)
    $workbook.Save()
    Write-Host "Done"
} catch {
    Write-Error $_
    throw
} finally {
    if ($Error.Count -gt 0 -and -not $attachedToExisting) {
        if ($workbook) { try { $workbook.Close($false) } catch {} }
        if ($excel) { try { $excel.Quit() } catch {} }
    }
    [System.GC]::Collect()
}
```

## Data Type Handling

**Check cell value type before processing:**
```powershell
$val = $sheet.Cells.Item($r, $c).Value2
if ($null -ne $val) {
    if ($val -is [double]) { # Numeric
        $numValue = [int]$val
    } elseif ($val -is [string]) { # Text
        # Process text or parse format like "K0+000"
    }
}
```

**Convert text format to number (if needed):**
```powershell
# Parse "K0+000" format: =VALUE(SUBSTITUTE(LEFT(C4,FIND("+",C4)-1),"K",""))*1000+VALUE(MID(C4,FIND("+",C4)+1,10))
# Or if already numeric: =C4
```

## Common Operations

| Operation | Code |
|-----------|------|
| Set value | `$sheet.Cells.Item($r, $c).Value2 = "text"` |
| Set formula | `$sheet.Cells.Item($r, $c).Formula = "=C4"` |
| Font color | `$sheet.Cells.Item($r, $c).Font.Color = 255` (Red) |
| Background | `$sheet.Cells.Item($r, $c).Interior.Color = 65535` (Yellow) |
| Loop rows | `for ($i=2; $i -le $sheet.UsedRange.Rows.Count; $i++) {...}` |
| Insert column | `$sheet.Columns.Item(5).Insert()` |
| Delete column | `$sheet.Columns.Item(5).Delete()` |
| Insert row | `$sheet.Rows.Item(5).Insert()` |

## Error Handling

**Correct error messages (MUST use `${var}` when followed by colon):**
```powershell
try {
    # Your operations
} catch {
    # ✅ CORRECT: Use ${r} before colon
    Write-Error "Error processing row ${r}: $($_.Exception.Message)"
    Write-Warning "Failed at cell ${r},${c}: $($_.Exception.Message)"
}
```

{range_examples}

## Charts

**Excel constants (define before use):**
```powershell
$xlCategory=1; $xlValue=2  # Axis types
$xlColumnClustered=51; $xlLine=4; $xlPie=5; $xlXYScatterSmooth=72
$xlLegendPositionBottom=-4107; $xlLegendPositionRight=-4152
```

**Basic:**
```powershell
$c = $sheet.Shapes.AddChart2().Chart
$c.ChartType = 51
$c.SetSourceData($sheet.Range("A1:B10"))
$c.HasTitle = $true; $c.ChartTitle.Text = "Title"
$c.Parent.Top = 100; $c.Parent.Left = 400
$c.Parent.Width = 500; $c.Parent.Height = 300
```

**Multiple series (XY Scatter):**
```powershell
# Clear default series (MUST use loop, NOT .Delete() directly)
while ($c.SeriesCollection().Count -gt 0) { $c.SeriesCollection(1).Delete() }
# Add each series
$s1 = $c.SeriesCollection().NewSeries()
$s1.Name = "Series1"
$s1.XValues = $sheet.Range("A2:A10")
$s1.Values = $sheet.Range("B2:B10")
```

**Axes & Legend:**
```powershell
$c.Axes(1).HasTitle=$true; $c.Axes(1).AxisTitle.Text="X"  # X-axis
$c.Axes(2).HasTitle=$true; $c.Axes(2).AxisTitle.Text="Y"  # Y-axis
$c.HasLegend=$true; $c.Legend.Position=-4107  # Bottom
```

## Colors (BGR format)
Red=255, Blue=16711680, Green=65280, Yellow=65535, Black=0, White=16777215

## Quick Tips
- Use `Value2` (faster than `Value`)
- Column index: A=1, B=2, C=3...
- Get last row: `$sheet.UsedRange.Rows.Count`
- Always null-check: `if ($null -ne $value)`
- **String interpolation**: Use `${var}` when followed by `:` or other special chars
  - Write-Error "Row ${r}: error" ✅
  - Write-Host "Processing ${r}/${total}" ✅

---

Generate complete {language} code. Wrap in ```{language}``` block. No explanatory text.
