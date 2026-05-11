---
name: excel-charting
description: Create and format Excel charts (column, line, pie) using PowerShell COM automation. Includes ready-to-use scripts for common chart types and a reference file with advanced formatting patterns.
context: powershell
---

# Excel Charting Skill

When the user asks you to create or format charts in Excel, use this skill.

## How to Use This Skill

1. **Simple charts** → Use the executable scripts below via `execute_script` (recommended)
2. **Custom / advanced charts** → Read `scripts/chart_examples.py` via `read_file` for PowerShell patterns, then use `execute_code`
3. **Unknown chart type** → Check the Chart Type Reference table below

## Executable Scripts

All scripts connect to the running Excel instance automatically. Paths are relative to this skill's base directory.

### `scripts/create_column_chart.ps1`

Creates a clustered column chart. Best for comparing categories side by side.

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `DataRange` | string | Yes | - | Cell range including headers, e.g. `"A1:C6"` |
| `ChartTitle` | string | No | `"Sales Chart"` | Title displayed above the chart |
| `ChartLeft` | int | No | `200` | Left position in points |
| `ChartTop` | int | No | `50` | Top position in points |
| `ChartWidth` | int | No | `450` | Width in points |
| `ChartHeight` | int | No | `300` | Height in points |

**Example**:
```json
{
  "Action": "execute_script",
  "Title": "Create column chart",
  "ScriptPath": "scripts/create_column_chart.ps1",
  "Parameters": {
    "DataRange": "A1:C6",
    "ChartTitle": "Monthly Sales",
    "ChartLeft": 200,
    "ChartTop": 50
  }
}
```

### `scripts/create_line_chart.ps1`

Creates a line chart, optionally with data point markers. Best for showing trends over time.

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `DataRange` | string | Yes | - | Cell range including headers, e.g. `"A1:B12"` |
| `ChartTitle` | string | No | `"Trend Analysis"` | Title displayed above the chart |
| `ChartLeft` | int | No | `200` | Left position in points |
| `ChartTop` | int | No | `50` | Top position in points |
| `ChartWidth` | int | No | `450` | Width in points |
| `ChartHeight` | int | No | `300` | Height in points |
| `ShowMarkers` | bool | No | `true` | Show circular markers on data points |

**Example**:
```json
{
  "Action": "execute_script",
  "Title": "Create line chart",
  "ScriptPath": "scripts/create_line_chart.ps1",
  "Parameters": {
    "DataRange": "A1:B12",
    "ChartTitle": "Revenue Trend",
    "ShowMarkers": true
  }
}
```

### `scripts/create_pie_chart.ps1`

Creates a pie chart with configurable data labels. Best for showing proportions.

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `DataRange` | string | Yes | - | Cell range including headers, e.g. `"A1:B6"` |
| `ChartTitle` | string | No | `"Distribution"` | Title displayed above the chart |
| `ChartLeft` | int | No | `200` | Left position in points |
| `ChartTop` | int | No | `50` | Top position in points |
| `ChartWidth` | int | No | `400` | Width in points |
| `ChartHeight` | int | No | `300` | Height in points |
| `ShowPercentage` | bool | No | `true` | Show percentage on each slice |
| `ShowCategoryName` | bool | No | `false` | Show category name on each slice |

**Example**:
```json
{
  "Action": "execute_script",
  "Title": "Create pie chart",
  "ScriptPath": "scripts/create_pie_chart.ps1",
  "Parameters": {
    "DataRange": "A1:B5",
    "ChartTitle": "Market Share",
    "ShowPercentage": true,
    "ShowCategoryName": true
  }
}
```

## Reference Files

For advanced customization (trendlines, series formatting, axis labels, legend, colors, etc.), read the reference file:

- **`scripts/chart_examples.py`** — PowerShell code snippets for column, line, pie charts and common formatting utilities. Read this via `read_file` when you need patterns beyond what the scripts provide.

## Chart Type Reference

| Type | Constant | Best For |
|------|----------|----------|
| Clustered Column | `51` (`xlColumnClustered`) | Comparing categories |
| Line | `4` (`xlLine`) | Trends over time |
| Line with Markers | `65` (`xlLineMarkers`) | Trends with data points |
| Pie | `5` (`xlPie`) | Showing proportions |
| Bar | `57` (`xlBarClustered`) | Horizontal comparison |
| Area | `1` (`xlArea`) | Cumulative totals |
| Scatter | `65` (`xlXYScatter`) | Correlation analysis |

## Important Notes

1. All scripts connect to the running Excel instance via `[Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")`
2. `DataRange` must include column headers in the first row (e.g. `"A1:C6"` where row 1 has headers)
3. Position and size are in **points** (1 inch = 72 points)
4. Prefer `execute_script` over `execute_code` for standard chart creation — the scripts are tested and handle errors
