# Word COM Code Generation

Generate PowerShell code based on the operation intent to automate Word document operations.

## Document Path
{file_path}

## Operation Intent
{operation_intent}

## Requirements

Generate complete PowerShell script with the following requirements:

1. **Use Word.Application COM object**
2. **Include complete workflow**: Open document → Perform operations → Save → Close
3. **Error handling**: Use try-catch-finally blocks
4. **English only**: All code, variables, comments, and strings must be in English (NO Chinese characters)
5. **Correct file path**: Ensure the document path is properly escaped

## PowerShell Word COM API Reference

### Document Operations

```powershell
# Initialize Word Application
$word = New-Object -ComObject Word.Application
$word.Visible = $false  # Run in background

# Open document
$doc = $word.Documents.Open("C:\path\to\document.docx")

# Save and close
$doc.Save()
$doc.Close()
$word.Quit()

# Clean up COM object
[System.Runtime.Interopservices.Marshal]::ReleaseComObject($word) | Out-Null
```

### Paragraph Operations

```powershell
# Access paragraphs
$para = $doc.Paragraphs(1)  # First paragraph (1-indexed)

# Format paragraph text
$para.Range.Font.Name = "Arial"
$para.Range.Font.Size = 14
$para.Range.Font.Bold = $true
$para.Range.Font.Color = 255  # Red (RGB: 255,0,0)
$para.Range.Font.Italic = $true
$para.Range.Font.Underline = 1  # wdUnderlineSingle

# Alignment
$para.Alignment = 1  # 0=Left, 1=Center, 2=Right, 3=Justify

# Get paragraph style
$styleName = $para.Style.NameLocal

# Iterate through all paragraphs
foreach ($para in $doc.Paragraphs) {
    # Your operations here
}
```

### Find and Replace

```powershell
# Find and replace
$findText = "old text"
$replaceText = "new text"

# Parameters: FindText, MatchCase, MatchWholeWord, MatchWildcards, MatchSoundsLike,
#             MatchAllWordForms, Forward, Wrap, Format, ReplaceWith, Replace
$doc.Content.Find.Execute(
    $findText,           # FindText
    $false,              # MatchCase
    $true,               # MatchWholeWord
    $false,              # MatchWildcards
    $false,              # MatchSoundsLike
    $false,              # MatchAllWordForms
    $true,               # Forward
    1,                   # Wrap (wdFindContinue)
    $false,              # Format
    $replaceText,        # ReplaceWith
    2                    # Replace (wdReplaceAll=2)
)
```

### Header and Footer

```powershell
# Set header for first section
$section = $doc.Sections(1)
$section.Headers(1).Range.Text = "My Header"  # 1=wdHeaderFooterPrimary

# Set footer
$section.Footers(1).Range.Text = "Page "

# Add page number field to footer
$section.Footers(1).Range.Fields.Add(
    $section.Footers(1).Range,
    33  # wdFieldPage
)

# Apply to all sections
foreach ($section in $doc.Sections) {
    $section.Headers(1).Range.Text = "Header Text"
}
```

### Table Operations

```powershell
# Access table
$table = $doc.Tables(1)  # First table (1-indexed)

# Get table dimensions
$rowCount = $table.Rows.Count
$colCount = $table.Columns.Count

# Access cell
$cell = $table.Cell(1, 1)  # Row 1, Column 1
$cell.Range.Text = "New Value"

# Format table
$table.Borders.Enable = $true
$table.Rows(1).Shading.BackgroundPatternColor = 0xD3D3D3  # Light gray

# Insert table
$range = $doc.Range(0, 0)  # At start of document
$newTable = $doc.Tables.Add($range, 3, 4)  # 3 rows, 4 columns
```

### Content Operations

```powershell
# Add paragraph at end
$doc.Content.InsertAfter("`nNew paragraph text")

# Insert text at start
$doc.Range(0, 0).InsertBefore("Text at start")

# Delete paragraph
$doc.Paragraphs(5).Range.Delete()
```

### Page Setup

```powershell
# Change orientation
$section = $doc.Sections(1)
$section.PageSetup.Orientation = 1  # 0=Portrait, 1=Landscape

# Insert page break after paragraph
$doc.Paragraphs(10).Range.InsertBreak(7)  # wdPageBreak = 7
```

## Code Template

```powershell
# Word Automation Script
# Generated for: {operation_intent}

# Initialize Word Application
$word = New-Object -ComObject Word.Application
$word.Visible = $false

try {
    # Open document
    $documentPath = "{file_path}"
    $doc = $word.Documents.Open($documentPath)

    # ===========================================
    # OPERATIONS START
    # ===========================================

    # TODO: Implement operations based on operation_intent
    # - Use $doc.Paragraphs() for paragraph operations
    # - Use $doc.Tables() for table operations
    # - Use $doc.Sections() for header/footer/page setup
    # - Use $doc.Content.Find.Execute() for find/replace

    # Example:
    # foreach ($para in $doc.Paragraphs) {
    #     if ($para.Style.NameLocal -eq "Heading 1") {
    #         $para.Range.Font.Bold = $true
    #     }
    # }

    # ===========================================
    # OPERATIONS END
    # ===========================================

    # Save and close document
    $doc.Save()
    $doc.Close()

    Write-Output "Operation completed successfully"

} catch {
    Write-Error "Error occurred: $_"
    exit 1
} finally {
    # Clean up
    if ($word -ne $null) {
        $word.Quit()
        [System.Runtime.Interopservices.Marshal]::ReleaseComObject($word) | Out-Null
    }
}
```

## Important Notes

1. **Path escaping**: Use double backslashes or raw strings for Windows paths
2. **1-indexed**: Word COM uses 1-based indexing (first paragraph is index 1, not 0)
3. **COM cleanup**: Always release COM objects in finally block to prevent memory leaks
4. **Error handling**: Wrap all operations in try-catch blocks
5. **Visibility**: Set `$word.Visible = $false` to run in background
6. **English only**: All code must use English for variables, comments, and strings

## Color Reference

Common RGB colors for `Font.Color`:
- Red: `255` (RGB: 255,0,0)
- Green: `65280` (RGB: 0,255,0)
- Blue: `16711680` (RGB: 0,0,255)
- Black: `0` (RGB: 0,0,0)
- White: `16777215` (RGB: 255,255,255)

Formula: `R + (G * 256) + (B * 256 * 256)`

Now generate the complete PowerShell script based on the operation intent. Output ONLY the code, no additional explanations.
