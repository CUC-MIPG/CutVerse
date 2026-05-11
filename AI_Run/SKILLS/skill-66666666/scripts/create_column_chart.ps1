# Create Column Chart Script
# This script creates a clustered column chart in Excel

param(
    [Parameter(Mandatory=$true)]
    [string]$DataRange,  # e.g., "A1:C6"

    [Parameter(Mandatory=$false)]
    [string]$ChartTitle = "Sales Chart",

    [Parameter(Mandatory=$false)]
    [int]$ChartLeft = 200,

    [Parameter(Mandatory=$false)]
    [int]$ChartTop = 50,

    [Parameter(Mandatory=$false)]
    [int]$ChartWidth = 450,

    [Parameter(Mandatory=$false)]
    [int]$ChartHeight = 300
)

try {
    Write-Host "Creating column chart with data range: $DataRange"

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

    # Set chart type (51 = xlColumnClustered)
    $chart.ChartType = 51

    # Set title
    $chart.HasTitle = $true
    $chart.ChartTitle.Text = $ChartTitle

    Write-Host "Column chart created successfully!"
    Write-Host "  Title: $ChartTitle"
    Write-Host "  Position: ($ChartLeft, $ChartTop)"
    Write-Host "  Size: ${ChartWidth}x${ChartHeight}"

} catch {
    Write-Host "Error creating column chart: $_"
    exit 1
}
