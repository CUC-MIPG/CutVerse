"""
Excel Chart Examples - PowerShell COM Automation Reference

This file contains PowerShell code snippets for creating various chart types
in Excel via COM automation. These are meant to be read by AI as reference
material when generating charting code.

NOTE: This is a reference file, not directly executable Python code.
The PowerShell snippets below are stored as Python strings for organization.
"""

# ==================== Column Chart ====================

COLUMN_CHART = """
# Create a clustered column chart
$excel = [Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
$wb = $excel.ActiveWorkbook
$ws = $wb.ActiveSheet

# Define data range (e.g., A1:C6 with headers)
$dataRange = $ws.Range("A1:C6")

# Add chart object
$chartObj = $ws.ChartObjects().Add(200, 50, 450, 300)
$chart = $chartObj.Chart

# Configure chart
$chart.SetSourceData($dataRange)
$chart.ChartType = 51  # xlColumnClustered

# Add title
$chart.HasTitle = $true
$chart.ChartTitle.Text = "Monthly Sales Comparison"
$chart.ChartTitle.Font.Size = 14
$chart.ChartTitle.Font.Bold = $true

# Format axes
$chart.Axes(1).HasTitle = $true  # Category axis
$chart.Axes(1).AxisTitle.Text = "Month"
$chart.Axes(2).HasTitle = $true  # Value axis
$chart.Axes(2).AxisTitle.Text = "Revenue ($)"

# Add data labels
$chart.ApplyDataLabels()

# Format series colors
$chart.SeriesCollection(1).Format.Fill.ForeColor.RGB = 0x4472C4  # Blue
$chart.SeriesCollection(2).Format.Fill.ForeColor.RGB = 0xED7D31  # Orange
"""

# ==================== Line Chart ====================

LINE_CHART = """
# Create a line chart with markers
$excel = [Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
$wb = $excel.ActiveWorkbook
$ws = $wb.ActiveSheet

$dataRange = $ws.Range("A1:B12")

$chartObj = $ws.ChartObjects().Add(200, 50, 500, 300)
$chart = $chartObj.Chart

$chart.SetSourceData($dataRange)
$chart.ChartType = 65  # xlLineMarkers

# Title
$chart.HasTitle = $true
$chart.ChartTitle.Text = "Trend Analysis"

# Format the line
$series = $chart.SeriesCollection(1)
$series.Format.Line.Weight = 2.5
$series.Format.Line.ForeColor.RGB = 0x4472C4
$series.MarkerStyle = 8  # xlMarkerStyleCircle
$series.MarkerSize = 6

# Add trendline
$trendline = $series.Trendlines().Add()
$trendline.Type = -4132  # xlLinear
$trendline.DisplayEquation = $true
$trendline.DisplayRSquared = $true

# Format gridlines
$chart.Axes(2).HasMajorGridlines = $true
$chart.Axes(2).MajorGridlines.Format.Line.ForeColor.RGB = 0xD9D9D9
"""

# ==================== Pie Chart ====================

PIE_CHART = """
# Create a pie chart with percentage labels
$excel = [Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
$wb = $excel.ActiveWorkbook
$ws = $wb.ActiveSheet

$dataRange = $ws.Range("A1:B5")

$chartObj = $ws.ChartObjects().Add(200, 50, 400, 350)
$chart = $chartObj.Chart

$chart.SetSourceData($dataRange)
$chart.ChartType = 5  # xlPie

# Title
$chart.HasTitle = $true
$chart.ChartTitle.Text = "Market Share"

# Show percentage labels
$series = $chart.SeriesCollection(1)
$series.HasDataLabels = $true
$labels = $series.DataLabels()
$labels.ShowPercentage = $true
$labels.ShowValue = $false
$labels.ShowCategoryName = $true
$labels.Separator = ": "
$labels.Font.Size = 10

# Add legend
$chart.HasLegend = $true
$chart.Legend.Position = -4107  # xlLegendPositionBottom

# Explode the first slice
$series.Points(1).Explosion = 15
"""

# ==================== Chart Formatting Utilities ====================

FORMATTING_UTILS = """
# Common formatting operations for any chart type

# --- Set chart style ---
$chart.ChartStyle = 201  # Modern style

# --- Set chart area formatting ---
$chart.ChartArea.Format.Fill.ForeColor.RGB = 0xFFFFFF
$chart.ChartArea.Border.LineStyle = 1  # xlContinuous
$chart.ChartArea.Border.Color = 0xD9D9D9

# --- Set plot area formatting ---
$chart.PlotArea.Format.Fill.ForeColor.RGB = 0xF2F2F2

# --- Legend formatting ---
$chart.HasLegend = $true
$chart.Legend.Position = -4107  # xlLegendPositionBottom
$chart.Legend.Font.Size = 10

# --- Number format for value axis ---
$chart.Axes(2).TickLabels.NumberFormat = "#,##0"

# --- Remove chart border ---
$chart.ChartArea.Border.LineStyle = -4142  # xlLineStyleNone

# --- Move chart to a new sheet ---
# $chart.Location(1, "Chart1")  # xlLocationAsNewSheet

# --- Delete a chart ---
# $ws.ChartObjects("Chart 1").Delete()
"""
