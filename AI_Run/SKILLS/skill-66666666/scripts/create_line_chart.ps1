# Create Line Chart Script
# This script creates a line chart in Excel

param(
    [Parameter(Mandatory=$true)]
    [string]$DataRange,  # e.g., "A1:B12"

    [Parameter(Mandatory=$false)]
    [string]$ChartTitle = "Trend Analysis",

    [Parameter(Mandatory=$false)]
    [int]$ChartLeft = 200,

    [Parameter(Mandatory=$false)]
    [int]$ChartTop = 50,

    [Parameter(Mandatory=$false)]
    [int]$ChartWidth = 450,

    [Parameter(Mandatory=$false)]
    [int]$ChartHeight = 300,

    [Parameter(Mandatory=$false)]
    [bool]$ShowMarkers = $true
)

try {
    Write-Host "Creating line chart with data range: $DataRange"

    # Get Excel application
    try {
        $excel = [System.Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
        Write-Host "Connected to existing Excel instance."
    } catch {
        $excel = New-Object -ComObject Excel.Application
        $excel.Visible = $true
        Write-Host "Created new Excel instance."
    }

    $workbook = $excel.ActiveWorkbook
    if ($null -eq $workbook) {
        Write-Host "Error: No active workbook found."
        exit 1
    }

    $sheet = $workbook.ActiveSheet
    Write-Host "Using sheet: $($sheet.Name)"

    # Parse data range
    $dataRange = $sheet.Range($DataRange)
    Write-Host "Data range: $($dataRange.Address)"

    # Create chart
    $chartObj = $sheet.ChartObjects().Add($ChartLeft, $ChartTop, $ChartWidth, $ChartHeight)
    $chart = $chartObj.Chart

    # Set data source
    $chart.SetSourceData($dataRange)

    # Set chart type
    if ($ShowMarkers) {
        $chart.ChartType = 65  # xlLineMarkers
    } else {
        $chart.ChartType = 4   # xlLine
    }

    # Set title
    $chart.HasTitle = $true
    $chart.ChartTitle.Text = $ChartTitle

    Write-Host "Line chart created successfully!"
    Write-Host "  Title: $ChartTitle"
    Write-Host "  Position: ($ChartLeft, $ChartTop)"
    Write-Host "  Size: ${ChartWidth}x${ChartHeight}"
    Write-Host "  Markers: $ShowMarkers"

} catch {
    Write-Host "Error creating line chart: $_"
    exit 1
}
