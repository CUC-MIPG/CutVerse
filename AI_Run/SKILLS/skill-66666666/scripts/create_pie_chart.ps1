# Create Pie Chart Script
# This script creates a pie chart in Excel with optional data labels

param(
    [Parameter(Mandatory=$true)]
    [string]$DataRange,  # e.g., "A1:B6"

    [Parameter(Mandatory=$false)]
    [string]$ChartTitle = "Distribution",

    [Parameter(Mandatory=$false)]
    [int]$ChartLeft = 200,

    [Parameter(Mandatory=$false)]
    [int]$ChartTop = 50,

    [Parameter(Mandatory=$false)]
    [int]$ChartWidth = 400,

    [Parameter(Mandatory=$false)]
    [int]$ChartHeight = 300,

    [Parameter(Mandatory=$false)]
    [bool]$ShowPercentage = $true,

    [Parameter(Mandatory=$false)]
    [bool]$ShowCategoryName = $false
)

try {
    Write-Host "Creating pie chart with data range: $DataRange"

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

    # Set chart type (5 = xlPie)
    $chart.ChartType = 5

    # Set title
    $chart.HasTitle = $true
    $chart.ChartTitle.Text = $ChartTitle

    # Configure data labels
    $series = $chart.SeriesCollection(1)
    $series.HasDataLabels = $true
    $dataLabels = $series.DataLabels()

    if ($ShowPercentage) {
        $dataLabels.ShowPercentage = $true
        Write-Host "  Data labels: Showing percentages"
    }

    if ($ShowCategoryName) {
        $dataLabels.ShowCategoryName = $true
        Write-Host "  Data labels: Showing category names"
    }

    Write-Host "Pie chart created successfully!"
    Write-Host "  Title: $ChartTitle"
    Write-Host "  Position: ($ChartLeft, $ChartTop)"
    Write-Host "  Size: ${ChartWidth}x${ChartHeight}"

} catch {
    Write-Host "Error creating pie chart: $_"
    exit 1
}
