"""
Excel Header Mapper Module

Automatically detects Chinese column headers in Excel files and generates
customized templates with correct column mappings for the iterative pipeline.
"""

import openpyxl
from pathlib import Path
import json
import re
from difflib import SequenceMatcher


class ExcelHeaderMapper:
    """
    Automatically detect and map Chinese column headers to letter columns.
    Generates customized prompt and PowerShell templates based on detected columns.
    """

    # Define keyword lists for fuzzy matching
    COLUMN_KEYWORDS = {
        "控制": ["控制", "控制点", "类型", "control"],
        "差值": ["差值", "开挖", "挖深", "开挖深度", "difference"],
        "比降": ["比降", "坡度", "gradient", "slope"],
        "桩号": ["桩号", "距离", "station", "里程"],
        "地面": ["地面", "高程", "elevation", "地面线"],
        "渠底": ["渠底", "底高程", "channel bottom"]
    }

    # Default column mapping (fallback)
    DEFAULT_MAPPING = {
        "控制": "A",
        "差值": "J",
        "比降": "K",
        "桩号": "C",
        "地面": "G",
        "渠底": "D"  # 图1格式中的渠底列
    }

    # Template type identification patterns
    # 图1格式（简洁）：控制, 桩号(m), 地面(m), 渠底(m), 差值(m), 比降
    NEAT_HEADER_PATTERNS = [
        ["控制", "桩号", "地面", "渠底", "差值", "比降"],
        ["控制", "桩号(m)", "地面(m)", "渠底", "差值(m)", "比降"]
    ]

    # 图2格式（详细）：桩号, 地面线, 地面, 比降, 渠底, 渠底, I列, 差值, 比降
    STANDARD_HEADER_PATTERNS = [
        ["桩号", "地面线", "地面", "比降"],
        ["K0+000", "地面线", "地面"]  # 检测桩号格式
    ]

    def __init__(self, excel_path, header_row=1, similarity_threshold=0.6):
        """
        Initialize the mapper.

        Args:
            excel_path: Path to the Excel file
            header_row: Row number containing headers (1-indexed)
            similarity_threshold: Minimum similarity score for fuzzy matching (0-1)
        """
        self.excel_path = Path(excel_path)
        self.header_row = header_row
        self.similarity_threshold = similarity_threshold
        self.column_map = None
        self.template_type = None  # Will be 'neat', 'standard', or 'custom'

    def _similarity(self, str1, str2):
        """Calculate similarity ratio between two strings."""
        return SequenceMatcher(None, str1.lower(), str2.lower()).ratio()

    def _identify_template_type(self, headers):
        """
        识别表头类型，判断使用哪个模板。

        Args:
            headers: 表头列表

        Returns:
            'neat': 使用 ps_template_neat（图1格式）
            'standard': 使用 ps_template（图2格式）
            'custom': 使用 ps_template_neat + 动态列映射（其他格式）
        """
        # 清理表头（去除空格和单位）
        cleaned_headers = []
        for h in headers:
            if h:
                h_clean = str(h).strip()
                # 去除单位括号
                h_clean = h_clean.replace("(m)", "").replace("（m）", "").strip()
                cleaned_headers.append(h_clean)

        headers_str = " ".join(cleaned_headers).lower()

        # 优先检测图2格式（standard）的强特征指标
        # 1. 检测"地面线"列（最可靠的standard格式指标）
        if "地面线" in headers_str:
            return "standard"

        # 2. 检测桩号是否为K0+000格式（另一个可靠的standard格式指标）
        for h in headers:
            if h and isinstance(h, str):
                if "K0+" in h.upper() or "k+" in h.lower():
                    return "standard"

        # 然后检测图1格式（neat）：包含"控制"列
        if "控制" in headers_str:
            # 检查是否有简洁格式的特征：控制、桩号、地面、渠底、差值、比降
            has_control = any("控制" in str(h) for h in cleaned_headers)
            has_station = any("桩号" in str(h) for h in cleaned_headers)
            has_diff = any("差值" in str(h) for h in cleaned_headers)

            if has_control and has_station and has_diff:
                return "neat"

        # 其他格式使用 neat 模板 + 动态映射
        return "custom"

    def _find_best_match(self, header_value, keywords):
        """
        Find the best matching keyword for a header value.

        Args:
            header_value: The header text from Excel
            keywords: List of possible keywords to match against

        Returns:
            Best similarity score (0-1)
        """
        if not header_value or not isinstance(header_value, str):
            return 0.0

        header_clean = header_value.strip()
        max_score = 0.0

        for keyword in keywords:
            # Exact match
            if keyword in header_clean or header_clean in keyword:
                return 1.0

            # Fuzzy match
            score = self._similarity(header_clean, keyword)
            max_score = max(max_score, score)

        return max_score

    def detect_headers(self, sheet_name=None):
        """
        Read header row and map to column letters.

        Args:
            sheet_name: Name of the sheet to read (None for active sheet)

        Returns:
            Dictionary mapping column names to letters: {"控制": "A", "差值": "J", ...}
        """
        try:
            # Open workbook
            wb = openpyxl.load_workbook(self.excel_path, data_only=True)
            if sheet_name:
                sheet = wb[sheet_name]
            else:
                sheet = wb.active

            # Read all header values first for template type detection
            all_headers = []
            for cell in sheet[self.header_row]:
                all_headers.append(cell.value)

            # Identify template type
            self.template_type = self._identify_template_type(all_headers)
            print(f"  📋 检测到表头类型: {self.template_type}")
            if self.template_type == "neat":
                print(f"     → 使用 ps_template_neat 模板（图1格式）")
            elif self.template_type == "standard":
                print(f"     → 使用 ps_template 模板（图2格式）")
            else:
                print(f"     → 使用 ps_template_neat + 动态列映射（自定义格式）")

            # Read header row and map columns
            column_map = {}
            unmatched_columns = []

            # Iterate through columns
            for col_idx, cell in enumerate(sheet[self.header_row], start=1):
                col_letter = openpyxl.utils.get_column_letter(col_idx)
                header_value = cell.value

                if not header_value:
                    continue

                # Try to match this header to one of our required columns
                best_match_name = None
                best_match_score = 0.0

                for col_name, keywords in self.COLUMN_KEYWORDS.items():
                    score = self._find_best_match(header_value, keywords)

                    if score > best_match_score and score >= self.similarity_threshold:
                        best_match_score = score
                        best_match_name = col_name

                if best_match_name:
                    # Avoid duplicate mappings
                    if best_match_name not in column_map:
                        column_map[best_match_name] = col_letter
                    else:
                        # If duplicate, keep the one with higher score
                        pass
                else:
                    if header_value.strip():
                        unmatched_columns.append(f"{col_letter}:{header_value}")

            wb.close()

            # Validate all required columns found
            missing_columns = []
            for required_col in self.COLUMN_KEYWORDS.keys():
                if required_col not in column_map:
                    missing_columns.append(required_col)

            if missing_columns:
                print(f"⚠️  Warning: Could not detect columns: {', '.join(missing_columns)}")
                print(f"   Using default mapping for missing columns")
                print(f"   Detected: {column_map}")
                print(f"   Unmatched headers: {unmatched_columns}")

                # Fill in missing columns with defaults
                for col in missing_columns:
                    column_map[col] = self.DEFAULT_MAPPING[col]

            self.column_map = column_map
            return column_map

        except Exception as e:
            print(f"❌ Error detecting headers: {e}")
            print(f"   Falling back to default column mapping")
            self.column_map = self.DEFAULT_MAPPING.copy()
            return self.column_map

    def save_column_mapping(self, output_path):
        """
        Save the detected column mapping to a JSON file.

        Args:
            output_path: Path to save the mapping JSON
        """
        if not self.column_map:
            raise ValueError("No column mapping detected. Call detect_headers() first.")

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Save both column mapping and template type
        mapping_data = {
            "template_type": self.template_type,
            "column_mapping": self.column_map,
            "description": {
                "neat": "图1格式 - 简洁表头",
                "standard": "图2格式 - 详细表头",
                "custom": "自定义格式 - 动态列映射"
            }.get(self.template_type, "未知类型")
        }

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(mapping_data, f, ensure_ascii=False, indent=2)

        print(f"✓ Saved column mapping to {output_path}")

    def generate_prompt_from_template(self, template_path, output_path):
        """
        Fill template placeholders with detected column names.

        Args:
            template_path: Path to the original prompt template
            output_path: Path to save the customized prompt

        Returns:
            Path to the generated prompt file
        """
        if not self.column_map:
            raise ValueError("No column mapping detected. Call detect_headers() first.")

        template_path = Path(template_path)
        output_path = Path(output_path)

        # Read template
        with open(template_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Replace placeholders
        # Format: {控制} -> "控制（列A）" to make it clear which column is being used
        for col_name, col_letter in self.column_map.items():
            placeholder = f"{{{col_name}}}"
            replacement = f"{col_name}（列{col_letter}）"
            content = content.replace(placeholder, replacement)

        # Save customized prompt
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)

        print(f"✓ Generated customized prompt template: {output_path}")
        return output_path

    def generate_ps_template(self, ps_template_base_dir, output_dir):
        """
        Create customized PowerShell scripts with correct column references.
        根据检测到的表头类型选择合适的源模板。

        Args:
            ps_template_base_dir: Base directory containing PS template folders
            output_dir: Directory to save customized PS scripts

        Returns:
            Path to the output directory
        """
        if not self.column_map:
            raise ValueError("No column mapping detected. Call detect_headers() first.")

        if not self.template_type:
            raise ValueError("Template type not detected. Call detect_headers() first.")

        ps_template_base_dir = Path(ps_template_base_dir)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # 根据模板类型选择源模板目录
        if self.template_type == "neat":
            # 图1格式：使用 ps_template_neat
            source_template_dir = ps_template_base_dir.parent / "ps_template_neat"
            print(f"  📂 使用源模板: ps_template_neat/")
        elif self.template_type == "standard":
            # 图2格式：使用 ps_template
            source_template_dir = ps_template_base_dir
            print(f"  📂 使用源模板: ps_template/")
        else:
            # 自定义格式：使用 ps_template_neat + 动态映射
            source_template_dir = ps_template_base_dir.parent / "ps_template_neat"
            print(f"  📂 使用源模板: ps_template_neat/ (动态列映射)")

        # 检查源模板目录是否存在
        if not source_template_dir.exists():
            print(f"  ⚠️  警告：源模板目录不存在: {source_template_dir}")
            print(f"  → 回退使用: {ps_template_base_dir}")
            source_template_dir = ps_template_base_dir

        # 对于 standard 格式，直接复制模板，不做任何列替换
        # standard 格式的模板已经是为图2设计的，列位置固定
        if self.template_type == "standard":
            print(f"  ✓ 图2格式（standard），直接复制模板，不做列替换")
            import shutil
            for ps_file in source_template_dir.glob("*.ps1"):
                shutil.copy2(ps_file, output_dir / ps_file.name)
                print(f"    ✓ 复制: {ps_file.name}")
            print(f"✓ Generated PowerShell templates in: {output_dir}")
            return output_dir

        # 需要列替换：创建列映射
        # 注意：这里的映射是"默认模板中的列" -> "实际Excel中的列"
        # 对于 neat 模板，默认列是: A(控制), B(桩号), C(地面), D(渠底), E(差值), F(比降)
        if self.template_type == "neat":
            # 图1格式的默认列布局
            old_to_new = {
                "A": self.column_map.get("控制", "A"),
                "B": self.column_map.get("桩号", "B"),
                "C": self.column_map.get("地面", "C"),
                "D": self.column_map.get("渠底", "D"),
                "E": self.column_map.get("差值", "E"),
                "F": self.column_map.get("比降", "F")
            }
        else:
            # 图2格式的默认列布局 (standard/custom)
            # ps_template (图2): A(控制), C(桩号), D(地面线), G(渠底), J(差值), K(比降)
            old_to_new = {
                "A": self.column_map.get("控制", "A"),
                "C": self.column_map.get("桩号", "C"),
                "D": self.column_map.get("地面", "D"),  # 图2中D列通常是地面线或地面
                "G": self.column_map.get("渠底", "G"),
                "J": self.column_map.get("差值", "J"),
                "K": self.column_map.get("比降", "K")
            }

        # Process each PowerShell template
        for ps_file in source_template_dir.glob("*.ps1"):
            self._convert_ps_file(ps_file, output_dir / ps_file.name, old_to_new)

        print(f"✓ Generated customized PowerShell templates in: {output_dir}")
        return output_dir

    def _convert_ps_file(self, input_path, output_path, column_mapping):
        """
        Convert a single PowerShell file with new column references.

        Args:
            input_path: Original PS file
            output_path: Output PS file
            column_mapping: Dict mapping old columns to new columns
        """
        with open(input_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Replace column references
        # This is tricky because we need to replace in Range() calls and formulas
        # Strategy: Replace patterns like "A$targetRow", "C$i", Range("A1"), etc.

        for old_col, new_col in column_mapping.items():
            # Skip if no change needed
            if old_col == new_col:
                continue

            # Pattern 1: Range("A$targetRow") or Range("A$i:F$i")
            content = re.sub(
                rf'Range\("([^"]*){old_col}([^"]*)"\)',
                lambda m: f'Range("{m.group(1)}{new_col}{m.group(2)}")',
                content
            )

            # Pattern 2: "A$targetRow", "A$i", etc. (standalone quoted references)
            content = re.sub(
                rf'"{old_col}\$',
                f'"{new_col}$',
                content
            )

            # Pattern 3: In Excel formula strings like "=C$i+3" or "=G$i-2.2"
            # Match = followed by column letter followed by $ and variable
            content = re.sub(
                rf'(=)({old_col})(\$[\w]+)',
                rf'\1{new_col}\3',
                content
            )

            # Pattern 4: In formula construction like '/K' + $targetRow
            # This handles cases like '="1/"&ROUND(1/K' + $targetRow + ',0)'
            content = re.sub(
                rf'(/|,)({old_col})([\"\' ])',
                rf'\1{new_col}\3',
                content
            )

            # Pattern 5: Column in formula like K$newRow, K$targetRow
            content = re.sub(
                rf'\b{old_col}(\$[\w]+)',
                rf'{new_col}\1',
                content
            )

            # Pattern 6: Column range construction like "K$targetRow" + ":K" + $endRow
            # Match literal ":K" in strings
            content = re.sub(
                rf'(:\s*){old_col}("|\' )',
                rf'\1{new_col}\2',
                content
            )

        # Save converted file
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)

        print(f"  ✓ Converted: {input_path.name} -> {output_path.name}")


def main():
    """Example usage"""
    excel_file = Path(__file__).parent / "test_space" / "example.xlsx"

    mapper = ExcelHeaderMapper(excel_file)
    column_map = mapper.detect_headers()

    print("\n=== Detected Column Mapping ===")
    for col_name, col_letter in column_map.items():
        print(f"{col_name}: 列{col_letter}")

    # Save mapping
    mapper.save_column_mapping("conv_his/column_mapping.json")

    # Generate templates
    mapper.generate_prompt_from_template(
        "prompt_template_neat2.md",
        "conv_his/prompt_template_current.md"
    )

    mapper.generate_ps_template(
        "ps_template",
        "conv_his/ps_template_current"
    )


if __name__ == "__main__":
    main()
