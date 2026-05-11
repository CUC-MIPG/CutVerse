# Word Document Operation Intent Analysis

You are a Word automation expert. Based on document content and user instructions, analyze the operation intent.

## Document Content

{document_content}

## User Instruction

{user_instruction}

## Task

Analyze the user's intent and output structured JSON:

```json
{
  "intent": "Brief description of the operation intent",
  "operations": [
    {
      "type": "operation_type",
      "target": "target description",
      "target_elements": "paragraph/table indices or styles",
      "params": {
        "param1": "value1",
        "param2": "value2"
      },
      "description": "detailed explanation of what this operation does"
    }
  ],
  "constraints": ["constraint1", "constraint2"],
  "execution_order": "sequential or parallel",
  "notes": "additional notes or warnings"
}
```

## Operation Types

### Text Formatting Operations
- **set_text_format**: Set text formatting (font, size, color, bold, italic, underline)
  - Params: `font_name`, `font_size`, `font_color`, `bold`, `italic`, `underline`
  - Target: paragraph indices, styles, or text patterns

- **modify_style**: Modify paragraph styles
  - Params: `style_name`, `new_properties`
  - Target: paragraph indices or existing style names

### Content Operations
- **add_content**: Add new content (paragraphs, text)
  - Params: `content`, `position` (start/end/after_paragraph_N)
  - Target: document location

- **find_replace**: Find and replace text
  - Params: `find_text`, `replace_text`, `match_case`, `match_whole_word`
  - Target: entire document or specific sections

- **delete_content**: Delete paragraphs or text
  - Params: `target_indices` or `text_pattern`
  - Target: paragraph indices or text matching pattern

### Table Operations
- **insert_table**: Insert a new table
  - Params: `rows`, `cols`, `position`, `data` (optional)
  - Target: document location

- **modify_table**: Modify existing table
  - Params: `table_index`, `cell_changes` (list of {row, col, new_value})
  - Target: table index

- **format_table**: Format table appearance
  - Params: `table_index`, `border_style`, `shading_color`, `header_row`
  - Target: table index

### Header/Footer Operations
- **set_header_footer**: Set header or footer text
  - Params: `section_index`, `header_text`, `footer_text`
  - Target: section index (default: all sections)

- **add_page_numbers**: Add page numbers to footer
  - Params: `position` (center/left/right), `format` (e.g., "Page X of Y")
  - Target: all sections or specific section

### Document Structure
- **set_page_orientation**: Change page orientation
  - Params: `orientation` (Portrait/Landscape), `section_index`
  - Target: section index or all sections

- **insert_page_break**: Insert page break
  - Params: `position` (after_paragraph_N)
  - Target: paragraph index

## Target Elements Specification

- **By paragraph index**: `"paragraphs: 1, 3, 5-10"`
- **By style**: `"paragraphs with style='Heading 1'"`
- **By text pattern**: `"paragraphs containing 'keyword'"`
- **By table index**: `"table 1"` or `"all tables"`
- **By section**: `"section 1"` or `"all sections"`

## Constraints

List any constraints that should be followed:
- "Do not modify content, only formatting"
- "Preserve existing formatting where not specified"
- "Apply to first section only"
- "Case-sensitive search"

## Execution Order

- **sequential**: Operations must be executed in order
- **parallel**: Operations can be executed independently

## Examples

### Example 1: Format All Headings

User Instruction: "Make all Heading 1 paragraphs red, bold, and size 16"

```json
{
  "intent": "Set all Heading 1 paragraphs to red color, bold, and font size 16",
  "operations": [
    {
      "type": "set_text_format",
      "target": "All paragraphs with style 'Heading 1'",
      "target_elements": "paragraphs with style='Heading 1'",
      "params": {
        "font_color": "255,0,0",
        "bold": true,
        "font_size": 16
      },
      "description": "Iterate through all paragraphs, find those with style='Heading 1', and apply red color, bold, and size 16"
    }
  ],
  "constraints": [
    "Only modify formatting, do not change text content"
  ],
  "execution_order": "sequential"
}
```

### Example 2: Add Header and Footer

User Instruction: "Add 'Confidential' to the header and page numbers to the footer"

```json
{
  "intent": "Add 'Confidential' header and page numbers in footer",
  "operations": [
    {
      "type": "set_header_footer",
      "target": "All sections",
      "target_elements": "all sections",
      "params": {
        "header_text": "Confidential"
      },
      "description": "Set header text to 'Confidential' for all sections"
    },
    {
      "type": "add_page_numbers",
      "target": "All sections",
      "target_elements": "all sections",
      "params": {
        "position": "center",
        "format": "Page {PAGE}"
      },
      "description": "Add page numbers in the center of footer for all sections"
    }
  ],
  "constraints": [],
  "execution_order": "sequential"
}
```

### Example 3: Find and Replace

User Instruction: "Replace all occurrences of 'old company name' with 'new company name'"

```json
{
  "intent": "Replace all instances of 'old company name' with 'new company name'",
  "operations": [
    {
      "type": "find_replace",
      "target": "Entire document",
      "target_elements": "all content",
      "params": {
        "find_text": "old company name",
        "replace_text": "new company name",
        "match_case": false,
        "match_whole_word": false
      },
      "description": "Search entire document and replace all occurrences of 'old company name' with 'new company name'"
    }
  ],
  "constraints": [
    "Case-insensitive search"
  ],
  "execution_order": "sequential"
}
```

### Example 4: Modify Table

User Instruction: "In the first table, change cell (1,1) to 'Name' and cell (1,2) to 'Age'"

```json
{
  "intent": "Update header cells in the first table",
  "operations": [
    {
      "type": "modify_table",
      "target": "First table",
      "target_elements": "table 1",
      "params": {
        "table_index": 1,
        "cell_changes": [
          {"row": 1, "col": 1, "new_value": "Name"},
          {"row": 1, "col": 2, "new_value": "Age"}
        ]
      },
      "description": "Update cells (1,1) and (1,2) in table 1 with new header values"
    }
  ],
  "constraints": [
    "Only modify specified cells"
  ],
  "execution_order": "sequential"
}
```

## Important Notes

1. **Be specific**: Clearly identify target elements using indices, styles, or patterns
2. **Preserve intent**: Capture the full user intent, even if it requires multiple operations
3. **Safety**: Do not include operations that would delete the entire document or cause data loss without explicit user confirmation
4. **Validation**: Ensure target elements exist in the document (based on provided document content)
5. **English only**: All field values, descriptions must be in English

Now analyze the user instruction and document content, and output the operation intent JSON.
