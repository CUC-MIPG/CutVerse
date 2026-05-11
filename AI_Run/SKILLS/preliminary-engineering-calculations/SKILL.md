---
name: preliminary-engineering-calculations
description: >
  Use this skill when the user wants to perform preliminary engineering calculations
  (工程初步设计试算/水利工程试算) on Excel spreadsheets. Triggers when the user mentions:
  adjusting slope values, 比降调整, 跌水設置, 渠道試算, convergence of hydraulic
  parameters, or iteratively modifying Excel until difference values fall within a target
  range. Also triggers for keywords like 差値, 接消力池, J column adjustment, or any
  reference to making excavation depth values converge within bounds.
---

# Preliminary Engineering Calculations

## Goal

Iteratively adjust hydraulic engineering Excel until all 差値 satisfy **-0.5 ≤ e ≤ 2.0**.

Two correction operations:

| Operation | Script | When to Use |
|-----------|--------|-------------|
| `change_rate` | `scripts/change_rate.ps1` | e > 2.0 (value accumulating too fast → reduce slope) |
| `add_drop` | `scripts/add_drop.ps1` | e < -0.5 (value dropping too fast → insert vertical drop) |

---

## Execution Flow (follow strictly in order)

All steps use `execute_script`. The AI **never** generates raw PowerShell — it only decides **which script** to call and **what parameters** to pass.

### Step 0: Scroll to Top & Detect Layout

```
Action: execute_script
ScriptPath: scripts/scroll_to_top.py
Language: Python
```

Parse the JSON output:
- If `status="ok"` → **save `layout`** (`"A"`, `"B"`, or `"custom"`) and **`column_map`** for all subsequent steps
- If `status="error"` → report and stop

Example output:
```json
{
  "status": "ok",
  "layout": "A",
  "column_map": {
    "渠底": {"col_num": 7, "col_letter": "G"},
    "比降": {"col_num": 11, "col_letter": "K"},
    "差値": {"col_num": 10, "col_letter": "J"},
    "桩号": {"col_num": 3, "col_letter": "C"}
  },
  "header_row": 1,
  "headers": [null, "桩号m", null, "地面线", "地面", "比降显示", "渠底", null, null, "差値", "比降"]
}
```

### Step 1: Scan for Invalid Row

```
Action: execute_script
ScriptPath: scripts/find_invalid_row.py
Language: Python
```

Parse the JSON output:
- If `status="complete"` → **stop** (all rows valid, task done)
- If `status="error"` → report and stop
- If `status="found"` → proceed to Step 2 with the returned data

Example output:
```json
{
  "status": "found",
  "invalid_row": 25,
  "e_value": -0.99,
  "prev_row_e": -0.39,
  "current_slope": 0.005,
  "column_map": { ... },
  "header_row": 1,
  "total_data_rows": 150,
  "scrolled_to": 20
}
```

### Step 2: Fix (AI Decision → execute_script)

Based on the JSON from Step 1 and the Snapshot around the invalid row, decide which script to call.

**If e > 2.0 → `change_rate.ps1`**

Layout A:
```
Parameters: { "targetRow": <int>, "endRow": <int>, "newSlope": <float>, "Layout": "A" }
```

Layout != A (B / custom): add column letters from `column_map`:
```
Parameters: { "targetRow": <int>, "endRow": <int>, "newSlope": <float>, "Layout": "<B|custom>", "controlCol": "<col_letter>", "slopeCol": "<col_letter>" }
```

Parameter selection:
- `targetRow`: 2–6 rows **upstream** of the invalid row (must be ≥ 2 rows from existing control markers)
- `endRow`: downstream boundary (next control marker in 控制 column, or last data row)
- `newSlope`: one of {0.007, 0.005, 0.002, 0.001}
  - **When e > 2.0**: must be **smaller** than current slope (slow down accumulation)
  - **When redirected from add_drop exception (e < −0.5, prev_row_e > 1.5)**: must be **larger** than current slope (bring down high e values faster). Choose next larger value from the whitelist.
- `Layout`: from Step 0 output
- `controlCol`, `slopeCol`: from `column_map` (only needed when Layout != "A")

**If e < -0.5 → `add_drop.ps1`**

Layout A:
```
Parameters: { "i": <int>, "dropValue": <float>, "Layout": "A" }
```

Layout != A (B / custom): add column letters from `column_map`:
```
Parameters: { "i": <int>, "dropValue": <float>, "Layout": "<B|custom>", "controlCol": "<col_letter>", "stationCol": "<col_letter>", "channelBottomCol": "<col_letter>", "slopeCol": "<col_letter>" }
```

Parameter selection:
- `i`: invalid_row − 1 (the row where the drop marker is placed)
- `dropValue`: based on `prev_row_e` from Step 1 JSON:
  - prev_row_e ≤ −0.2 → **2.2** (standard drop)
  - prev_row_e > −0.2 → **0.5** (small drop, prevents overshooting)
  - **Exception**: prev_row_e > 1.5 → do **NOT** add drop → use `change_rate.ps1` upstream with a **larger** slope instead (see change_rate parameter rules above)
  - **Deadlock fallback**: if the exception redirects to change_rate but current slope is already at maximum (0.007) and cannot increase further, allow `add_drop` with dropValue = **0.5** as last resort
- `Layout`: from Step 0 output
- `controlCol`, `stationCol`, `channelBottomCol`, `slopeCol`: from `column_map` (only needed when Layout != "A")

### Step 3: Verify & Loop

Re-run the scanner (same as Step 1):

```
Action: execute_script
ScriptPath: scripts/find_invalid_row.py
Language: Python
```

- If `status="found"` → loop back to **Step 2**
- If `status="complete"` → **stop** (all rows valid, task done)

---

## Script Reference

### `scripts/scroll_to_top.py`

Scrolls to row 1 and detects layout from header row.

| Output field | Description |
|---|---|
| `layout` | `"A"`, `"B"`, or `"custom"` |
| `column_map` | Header → column position mapping |
| `headers` | Raw header texts |

### `scripts/find_invalid_row.py`

Scans entire 差値 column, returns first row where e < −0.5 or e > 2.0. Scrolls so the invalid row is at visible position 6 (for Snapshot context).

| Output field | Description |
|---|---|
| `invalid_row` | Excel row number of first invalid row |
| `e_value` | The invalid 差値 value |
| `prev_row_e` | Previous row's 差値 (for drop size decision) |
| `current_slope` | Slope value at the invalid row |
| `column_map` | Header → column position mapping |
| `total_data_rows` | Total number of data rows |

### `scripts/add_drop.ps1`

Inserts a vertical drop at row `i` and creates a new row below with formulas.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `i` | int | — | Row where drop marker is placed (typically invalid_row − 1) |
| `dropValue` | float | 2.2 | Drop height: **2.2** or **0.5** |
| `Layout` | string | "A" | `"A"`, `"B"`, or `"custom"` |
| `controlCol` | string | "A" | 控制 column letter (non-A only) |
| `stationCol` | string | "B" | 桩号 column letter (non-A only) |
| `channelBottomCol` | string | "D" | 渠底 column letter (non-A only) |
| `slopeCol` | string | "F" | 比降 column letter (non-A only) |

Effects:
- Layout A: column-by-column copy of specific formulas (D-F, I, J-K)
- Layout != A: **whole-row copy** (PasteSpecial formulas) + overwrite station, channel bottom, and next-row formula. Automatically handles all columns including 差値, 地面, etc.
- Writes "跌水{dropValue}" to control column with orange background
- Inserts new row at i+1
- Recalculates next row's channel bottom formula

### `scripts/change_rate.ps1`

Sets a new control point with reduced slope, fills slope downstream.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `targetRow` | int | — | Row for new control point (2–6 rows upstream of invalid row) |
| `endRow` | int | — | Last row to apply new slope (next control point − 1, or data end) |
| `newSlope` | float | — | One of: **0.007**, **0.005**, **0.002**, **0.001** |
| `Layout` | string | "A" | `"A"`, `"B"`, or `"custom"` |
| `controlCol` | string | "A" | 控制 column letter (non-A only) |
| `slopeCol` | string | "F" | 比降 column letter (non-A only) |

Effects:
- Writes "接消力池" to control column with red background
- Sets slope value in 比降 column at targetRow
- Fills slope downstream from targetRow to endRow
- Layout A only: also writes display formula to 比降显示 column (F)

---

## Column Mapping

Layout is auto-detected by `scroll_to_top.py`. The `Layout` parameter controls column mapping inside `add_drop.ps1` and `change_rate.ps1`.

- **Layout A**: Hardcoded column letters inside scripts. Only pass `Layout="A"`.
- **Layout B / custom**: Column letters are **dynamic** — read from `column_map` and passed as explicit parameters (`controlCol`, `stationCol`, `channelBottomCol`, `slopeCol`).

### Layout A — Standard

| Column | Header | Role |
|--------|--------|------|
| A | 控制 | Control point markers |
| C | 桩号 | Station numbers |
| D–F | 地面/比降显示 | Ground elevation + slope display |
| G | 渠底 | Channel bottom elevation |
| H | 渠底(copy) | Copy of G column |
| J | 差値 | **TARGET** (must be −0.5 ~ 2.0) |
| K | 比降 | **CONTROL** (numeric slope) |

### Layout B — Neat (default non-A mapping)

Default column letters: 控制=A, 桩号=B, 渠底=D, 比降=F. These are the defaults in the script params, so passing just `Layout="B"` also works if the spreadsheet matches this standard neat layout.

### Custom Layout

When `scroll_to_top.py` returns `layout="custom"`, use the `column_map` from its output to extract column letters for each required key (控制, 桩号, 渠底, 比降) and pass them explicitly to the PS1 scripts.

---

## Decision Logic Detail

### change_rate (e > 2.0)

Value accumulating too fast — reduce slope to slow it down.

How to choose parameters:
1. **targetRow**: Look at Snapshot, find a row 2–6 rows upstream of invalid_row where e is still comfortably below 2.0. Must be ≥ 2 rows from any existing control marker.
2. **newSlope**: Choose from {0.007, 0.005, 0.002, 0.001}:
   - **Normal (e > 2.0)**: pick the next **smaller** value than `current_slope`
   - **Exception redirect (e < −0.5, prev_row_e > 1.5)**: pick the next **larger** value than `current_slope` — a steeper slope makes the canal bottom drop faster, reducing the high e values upstream so they don't cascade into a sharp negative swing
3. **endRow**: Scan the 控制 column downstream of targetRow. Find the next row with a control marker (接消力池, 跌水). Set endRow = that row − 1. If no downstream marker, use the last data row.

### add_drop (e < −0.5)

Value dropping too fast — insert a vertical drop to reset elevation.

How to choose parameters:
1. **i**: invalid_row − 1
2. **dropValue**: Check `prev_row_e` from scanner JSON:
   - prev_row_e ≤ −0.2 → **2.2** (standard)
   - prev_row_e > −0.2 → **0.5** (small, prevents overshooting to > 2.0)
   - **Exception**: prev_row_e > 1.5 → do NOT add drop → use `change_rate` upstream with a **larger** slope instead (increase slope to bring down accumulated e values before they cascade)
   - **Deadlock fallback**: if the exception redirects to change_rate but current slope is already at maximum (0.007), allow `add_drop` with dropValue = **0.5** as last resort
3. **Layout**: from Step 0

---

## Constraint Rules

1. **Slope whitelist**: only {0.007, 0.005, 0.002, 0.001}
2. **Drop whitelist**: only {2.2, 0.5}
3. **Minimum spacing**: new control points must be ≥ 2 rows from existing markers in 控制 column
4. **Color coding**: 接消力池 = red (255), 跌水 = orange (49407) — handled by scripts automatically
5. **Slope already at minimum (0.001)**: If e > 2.0, cannot reduce further. Consider add_drop at the transition point or report that manual intervention is needed.
6. **Slope already at maximum (0.007)**: If an exception redirect from add_drop requires change_rate with a larger slope but current slope is already 0.007, use add_drop with dropValue = 0.5 as deadlock fallback.
7. **Never give up prematurely**: Always exhaust all options (including deadlock fallback) before reporting manual intervention. The iterative loop should continue as long as any valid action exists.

---

## References

- **Detailed engineering constraints** (use `read_file`): `references/engineering-constraints.md` — domain background, worked examples, edge cases, debugging guidance
