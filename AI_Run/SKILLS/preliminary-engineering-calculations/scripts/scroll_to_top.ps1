$excel = [System.Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
$excel.ActiveWindow.ScrollRow = 1
$excel.ActiveWindow.ScrollColumn = 1
Write-Output "OK: Scrolled to top-left"
