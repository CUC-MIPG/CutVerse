# Engineering Constraints Reference

Detailed domain knowledge for preliminary hydraulic engineering calculations (水利工程初步设计试算).

## Table of Contents

1. [Domain Background](#domain-background)
2. [Column Semantics](#column-semantics)
3. [Layout Detection](#layout-detection)
4. [Decision Tree with Worked Examples](#decision-tree-with-worked-examples)
5. [Edge Cases](#edge-cases)
6. [Debugging Common Failures](#debugging-common-failures)

---

## Domain Background

This skill handles **canal design preliminary calculations** (渠道设计试算). The Excel spreadsheet models a canal route with:

- **Station numbers** (桩号): distance markers along the canal, typically in meters
- **Ground elevation** (地面): natural ground level at each station
- **Channel bottom elevation** (渠底): designed bottom of the canal
- **Difference** (差值): the gap between ground and channel bottom — represents excavation depth
- **Slope** (比降): gradient of the canal between control points (e.g., 1/200 = 0.005)
- **Control points** (控制): special markers where the canal design changes (slope change or vertical drop)

The goal is to design a canal where the difference value stays within **-0.5 ≤ e ≤ 2.0** meters at every station. Values outside this range indicate either:
- **e > 2.0**: Excessive excavation — the canal cuts too deep into the ground
- **e < -0.5**: The canal rises above ground level — physically impossible without embankment

Two correction mechanisms are available:
- **change_rate** (修改比降): Change the canal gradient to slow down or speed up elevation change → `scripts/change_rate.ps1`
- **add_drop** (添加跌水): Insert a vertical drop structure to abruptly lower the channel bottom → `scripts/add_drop.ps1`

---

## Column Semantics

### Layout A — Standard (图2格式)

| Column | Header | Chinese | Description |
|--------|--------|---------|-------------|
| A | 控制 | Control | Control point markers: "接消力池" (stilling basin), "跌水2.2", "跌水0.5" |
| C | 桩号 | Station | Distance along the canal (meters) |
| D-F | 地面/地面线/比降显示 | Ground/Display | Ground elevation and slope display formula |
| G | 渠底 | Channel bottom | Designed channel bottom elevation |
| H | 渠底(copy) | Channel bottom copy | Copy of G column value |
| I | (varies) | Extra column | Additional calculation column |
| J | 差値 | Difference | **TARGET**: must satisfy -0.5 ≤ e ≤ 2.0 |
| K | 比降 | Slope | **CONTROL**: numeric slope value (e.g., 0.005) |

### Layout B — Neat (图1格式)

| Column | Header | Chinese | Description |
|--------|--------|---------|-------------|
| A | 控制 | Control | Control point markers |
| B | 桩号 | Station | Distance along the canal |
| C | 地面 | Ground | Ground elevation |
| D | 渠底 | Channel bottom | Designed channel bottom elevation |
| E | 差値 | Difference | **TARGET**: must satisfy -0.5 ≤ e ≤ 2.0 |
| F | 比降 | Slope | **CONTROL**: numeric slope value |

### Key Column Identification

Layout is auto-detected by `scripts/scroll_to_top.py` in Step 0. The `Layout` parameter (`"A"`, `"B"`, or `"custom"`) is passed to `add_drop.ps1` and `change_rate.ps1`.

- **Layout A**: Scripts use hardcoded column letters internally. Just pass `Layout="A"`.
- **Layout B / custom**: Scripts accept column letter parameters (`controlCol`, `stationCol`, `channelBottomCol`, `slopeCol`). Read these from the `column_map` returned by `scroll_to_top.py`. Layout B defaults (A/B/D/F) work if no column params are passed.

---

## Layout Detection

`scroll_to_top.py` detects layout by checking the column position of "渠底" in the header row:
- 渠底 at column G → **Layout A** (standard, hardcoded columns in scripts)
- 渠底 at column D → **Layout B** (neat, default non-A column params)
- 渠底 at any other column → **custom** (column letters must be read from `column_map` and passed explicitly)

For `custom` layout, the `column_map` from `scroll_to_top.py` / `find_invalid_row.py` provides the actual column letters for 控制, 桩号, 渠底, 比降. These must be passed as `controlCol`, `stationCol`, `channelBottomCol`, `slopeCol` parameters to the PS1 scripts.

---

## Decision Tree with Worked Examples

### Example 1: e > 2.0 → change_rate

**Scanner output:**
```json
{"status": "found", "invalid_row": 9, "e_value": 2.43, "current_slope": 0.007}
```

**Snapshot around row 9 (Layout A):**
```
Row  | A(控制) | C(桩号) | G(渠底) | J(差値) | K(比降)
-----|---------|---------|---------|---------|--------
5    |         | 150     | 98.50   | 0.85    | 0.007
6    |         | 180     | 98.29   | 1.21    | 0.007
7    |         | 210     | 98.08   | 1.56    | 0.007
8    |         | 240     | 97.87   | 1.92    | 0.007
9    |         | 270     | 97.66   | 2.43    | 0.007  ← INVALID
```

**Decision:**
- e=2.43 > 2.0 → use `change_rate.ps1`
- targetRow = 6 (3 rows upstream, e=1.21 is comfortable)
- newSlope = 0.005 (next step down from 0.007)
- endRow = 33 (next control marker is at row 34)

```
Action: execute_script
ScriptPath: scripts/change_rate.ps1
Parameters: {"targetRow": 6, "endRow": 33, "newSlope": 0.005, "Layout": "A"}
```

### Example 2: e < -0.5, prev_row_e ≤ -0.2 → add_drop 2.2

**Scanner output:**
```json
{"status": "found", "invalid_row": 14, "e_value": -0.99, "prev_row_e": -0.39, "current_slope": 0.002}
```

**Decision:**
- e=-0.99 < -0.5, prev_row_e=-0.39 ≤ -0.2 → add_drop with 2.2
- i = 13 (invalid_row - 1)

```
Action: execute_script
ScriptPath: scripts/add_drop.ps1
Parameters: {"i": 13, "dropValue": 2.2, "Layout": "A"}
```

### Example 3: e < -0.5, prev_row_e > -0.2 → add_drop 0.5

**Scanner output:**
```json
{"status": "found", "invalid_row": 20, "e_value": -0.62, "prev_row_e": 0.10, "current_slope": 0.001}
```

**Decision:**
- e=-0.62 < -0.5, prev_row_e=0.10 > -0.2 → use small drop 0.5
- i = 19 (invalid_row - 1)

```
Action: execute_script
ScriptPath: scripts/add_drop.ps1
Parameters: {"i": 19, "dropValue": 0.5, "Layout": "B"}
```

### Example 4: e < -0.5 but prev_row_e > 1.5 → use change_rate instead

**Scanner output:**
```json
{"status": "found", "invalid_row": 25, "e_value": -0.55, "prev_row_e": 1.68, "current_slope": 0.005}
```

**Decision:**
- e=-0.55 < -0.5, but prev_row_e=1.68 > 1.5
- Adding any drop would push previous row's e above 2.0 → do NOT add drop
- Use change_rate upstream instead (increase slope steepness to bring values down)

```
Action: execute_script
ScriptPath: scripts/change_rate.ps1
Parameters: {"targetRow": 22, "endRow": 30, "newSlope": 0.007, "Layout": "A"}
```

---

## Edge Cases

### Adjacent Control Points (Spacing Rule)
New control points must be **at least 2 rows away** from any existing control marker in column A ("接消力池", "跌水2.2", "跌水0.5").

When the target row violates this spacing:
- For `change_rate`: shift targetRow further upstream (add 1-2 rows)
- For `add_drop`: shift i further upstream (subtract 1-2 from target)

### Rows Near End of Data
When the invalid row is near the end of the data:
- For `change_rate`: set endRow to the last data row (where 桩号 column has a value)
- For `add_drop`: proceed normally, but verify the next row exists for formula insertion

### Slope Already at Minimum (0.001)
If the current slope is already 0.001 and e > 2.0:
- Cannot reduce slope further
- Consider using `add_drop` at the point where e transitions from acceptable to excessive
- Or report that manual intervention may be needed

### Exception Redirect: e < -0.5 with prev_row_e > 1.5
When e < -0.5 but prev_row_e > 1.5, the add_drop exception redirects to change_rate upstream. In this case:
- Use change_rate with a **larger** slope (not smaller!) to bring down the high e values upstream
- This makes the canal drop faster, reducing accumulated e from 1.5+ to a moderate range before the sharp ground transition
- If current slope is already at maximum (0.007), **deadlock fallback**: allow add_drop with dropValue = 0.5

### Deadlock Resolution Priority
When multiple rules conflict, follow this priority:
1. Try change_rate with appropriate slope direction (smaller for e > 2.0, larger for exception redirect)
2. If change_rate impossible (slope at boundary), use add_drop with dropValue = 0.5 as fallback
3. Only report manual intervention if BOTH operations are truly impossible

### Drop Would Overshoot
If adding a drop would cause the adjacent row's e value to exceed 2.0:
- Use the smaller drop value (0.5 instead of 2.2)
- If even 0.5 would overshoot, use `change_rate` upstream instead
- Check: if prev_row_e > -0.2, default to dropValue = 0.5

### Multiple Consecutive Invalid Rows
The iterative process handles one invalid row per cycle. After each correction:
1. The spreadsheet recalculates automatically
2. `find_invalid_row.py` re-scans and finds the next invalid row
3. The next correction is applied
4. Repeat until `status="complete"` (all rows valid)

---

## Debugging Common Failures

### "Script execution failed"
- Check the `execution.error` field in the step response
- Verify that Excel is open and not in edit mode (press Escape in Excel first)
- Verify parameters are correct types (int for rows, float for slope/drop)

### "Color not applied"
- Interior.Color values: red = 255, orange = 49407
- Handled automatically by scripts — if missing, check that the script executed successfully

### "Slope fill not working downstream"
- Verify endRow > targetRow
- Check that no merged cells exist in the slope column range
- The script uses Copy + PasteSpecial(-4163) for values-only paste

### "Next row formula incorrect after drop insertion"
- After inserting a row at i+1, the next row becomes i+2
- The script handles this automatically with the `$nextRow = $i + 2` logic
- If formulas look wrong, check that the Layout parameter matches the actual spreadsheet

### "find_invalid_row.py reports wrong column"
- This can happen if a header cell contains a target keyword as a substring (e.g., a notes column containing "比降")
- The scripts use first-match-wins: the leftmost column matching a keyword is used
- Ensure header row doesn't have ambiguous text in non-data columns
