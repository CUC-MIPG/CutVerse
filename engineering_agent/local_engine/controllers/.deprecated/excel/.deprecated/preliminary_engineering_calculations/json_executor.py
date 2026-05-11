"""
JSON-based PowerShell Template Executor
基于JSON的PowerShell模板执行器

这个模块负责:
1. 解析LLM输出的JSON格式操作参数
2. 验证参数合法性
3. 填充PowerShell模板
4. 执行PowerShell脚本
"""

import json
import re
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass

from executor import CodeExecutor, ExecutionResult


@dataclass
class ActionParams:
    """操作参数数据类"""
    action: str  # "modify_slope" or "add_drop"
    params: Dict[str, Any]  # 操作所需的参数
    reasoning: str  # LLM的推理说明


class JsonBasedExecutor:
    """基于JSON的执行器

    负责将LLM输出的JSON格式操作转换为PowerShell脚本并执行
    """

    # 支持的操作类型
    VALID_ACTIONS = {"modify_slope", "add_drop"}

    def __init__(self, ps_template_dir: Path, workspace_dir: Path, excel_path: str, config_path: Path = None):
        """初始化执行器

        Args:
            ps_template_dir: PowerShell模板目录路径
            workspace_dir: 工作区目录(用于保存生成的脚本)
            excel_path: Excel文件的绝对路径
            config_path: 配置文件路径（可选，默认为ps_template_dir的父目录下的config.json）
        """
        self.ps_template_dir = Path(ps_template_dir)
        self.workspace_dir = Path(workspace_dir)
        self.excel_path = excel_path

        # 加载配置文件
        if config_path is None:
            # 默认配置文件路径：ps_template_dir的父目录下的config.json
            config_path = self.ps_template_dir.parent / "config.json"
        self.config = self._load_config(config_path)

        # 从配置文件读取合法的坡度值集合
        self.valid_slopes = set(self.config.get("valid_slopes", [0.01, 0.005, 0.002, 0.001, 0.007]))

        # 初始化代码执行器
        self.code_executor = CodeExecutor(workspace_dir=workspace_dir)

        # 加载PowerShell模板
        self.templates = self._load_templates()

        # 加载Excel操作样板代码
        self.excel_boilerplate = self._load_excel_boilerplate()

    def _load_config(self, config_path: Path) -> Dict[str, Any]:
        """加载配置文件

        Args:
            config_path: 配置文件路径

        Returns:
            配置字典
        """
        config_path = Path(config_path)
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                print(f"✓ Loaded configuration from {config_path}")
                print(f"  Valid slopes: {config.get('valid_slopes', [])}")
                return config
            except Exception as e:
                print(f"⚠️  Failed to load config from {config_path}: {e}")
                print(f"   Using default configuration")
                return {}
        else:
            print(f"⚠️  Config file not found: {config_path}")
            print(f"   Using default configuration")
            return {}

    def _load_templates(self) -> Dict[str, str]:
        """加载PowerShell模板文件

        Returns:
            模板字典 {"modify_slope": "...", "add_drop": "..."}
        """
        templates = {}

        # 加载 change_rate.ps1 (对应 modify_slope 操作)
        change_rate_path = self.ps_template_dir / "change_rate.ps1"
        if change_rate_path.exists():
            templates["modify_slope"] = change_rate_path.read_text(encoding='utf-8')
        else:
            raise FileNotFoundError(f"模板文件不存在: {change_rate_path}")

        # 加载 add_drop.ps1
        add_drop_path = self.ps_template_dir / "add_drop.ps1"
        if add_drop_path.exists():
            templates["add_drop"] = add_drop_path.read_text(encoding='utf-8')
        else:
            raise FileNotFoundError(f"模板文件不存在: {add_drop_path}")

        return templates

    def _load_excel_boilerplate(self) -> Dict[str, str]:
        """生成Excel操作样板代码

        Returns:
            {"header": "...", "footer": "..."}
        """
        header = f'''# ==========================================
# Excel文件操作样板 - 头部
# ==========================================

# 定义Excel文件路径
$excelPath = "{self.excel_path}"

# 尝试获取已运行的Excel实例
$excel = $null
try {{
    $excel = [System.Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
    Write-Host "成功连接到已运行的Excel实例"
}} catch {{
    Write-Host "未找到已运行的Excel，创建新实例"
    $excel = New-Object -ComObject Excel.Application
    $excel.Visible = $true
}}

# 打开工作簿 (如果尚未打开)
$workbook = $null
$alreadyOpen = $false

foreach ($wb in $excel.Workbooks) {{
    if ($wb.FullName -eq $excelPath) {{
        $workbook = $wb
        $alreadyOpen = $true
        Write-Host "工作簿已打开，直接使用"
        break
    }}
}}

if (-not $workbook) {{
    Write-Host "打开工作簿: $excelPath"
    $workbook = $excel.Workbooks.Open($excelPath)
}}

# 获取第一个工作表 (Sheet1)
$sheet = $workbook.Worksheets.Item(1)

Write-Host "Excel准备完成，开始执行操作..."
Write-Host "-------------------------------------------"

'''

        footer = '''
# ==========================================
# Excel文件操作样板 - 尾部
# ==========================================

Write-Host "-------------------------------------------"
Write-Host "操作执行完成，保存工作簿..."

# 保存工作簿
$workbook.Save()

Write-Host "工作簿已保存"
# 注意: 不关闭Excel，保持打开状态供后续操作或用户检查
'''

        return {"header": header, "footer": footer}

    def parse_json(self, llm_response: str) -> ActionParams:
        """解析LLM返回的JSON字符串

        Args:
            llm_response: LLM的原始响应 (可能包含markdown代码块)

        Returns:
            ActionParams对象

        Raises:
            ValueError: JSON格式错误或参数不合法
        """
        # 尝试提取JSON (处理可能的markdown包裹)
        json_str = self._extract_json(llm_response)

        # 解析JSON
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON解析失败: {e}\n原始内容:\n{json_str}")

        # 验证必需字段
        if "action" not in data:
            raise ValueError("JSON缺少必需字段: action")
        if "params" not in data:
            raise ValueError("JSON缺少必需字段: params")

        action = data["action"]
        params = data["params"]
        reasoning = data.get("reasoning", "未提供推理说明")

        # 验证action类型
        if action not in self.VALID_ACTIONS:
            raise ValueError(f"不支持的操作类型: {action}，必须是 {self.VALID_ACTIONS} 之一")

        # 根据操作类型验证参数
        if action == "modify_slope":
            self._validate_modify_slope_params(params)
        elif action == "add_drop":
            self._validate_add_drop_params(params)

        return ActionParams(action=action, params=params, reasoning=reasoning)

    def _extract_json(self, text: str) -> str:
        """从文本中提取JSON

        支持以下格式:
        1. 纯JSON对象
        2. ```json ... ``` 包裹的JSON
        3. ``` ... ``` 包裹的JSON

        Args:
            text: 包含JSON的文本

        Returns:
            提取的JSON字符串
        """
        text = text.strip()

        # 尝试提取markdown代码块中的JSON
        # 匹配 ```json ... ``` 或 ``` ... ```
        code_block_pattern = r'```(?:json)?\s*\n?(.*?)\n?```'
        match = re.search(code_block_pattern, text, re.DOTALL)

        if match:
            return match.group(1).strip()

        # 如果没有代码块，尝试直接解析整个文本
        # 查找第一个 { 到最后一个 }
        first_brace = text.find('{')
        last_brace = text.rfind('}')

        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            return text[first_brace:last_brace+1]

        # 如果都失败，返回原文本 (让json.loads报错)
        return text

    def _validate_modify_slope_params(self, params: Dict[str, Any]) -> None:
        """验证 modify_slope 操作的参数

        Args:
            params: 参数字典

        Raises:
            ValueError: 参数不合法
        """
        # 检查必需字段
        required_fields = ["target_row", "slope_value", "end_row"]
        for field in required_fields:
            if field not in params:
                raise ValueError(f"modify_slope缺少必需参数: {field}")

        target_row = params["target_row"]
        slope_value = params["slope_value"]
        end_row = params["end_row"]

        # 验证数据类型
        if not isinstance(target_row, int):
            raise ValueError(f"target_row必须是整数，当前类型: {type(target_row)}")
        if not isinstance(end_row, int):
            raise ValueError(f"end_row必须是整数，当前类型: {type(end_row)}")
        if not isinstance(slope_value, (int, float)):
            raise ValueError(f"slope_value必须是数字，当前类型: {type(slope_value)}")

        # 验证数值范围
        if target_row < 2:
            raise ValueError(f"target_row必须>=2，当前值: {target_row}")
        if end_row < target_row:
            raise ValueError(f"end_row({end_row})必须>=target_row({target_row})")

        # 验证slope_value在合法集合中
        if slope_value not in self.valid_slopes:
            raise ValueError(f"slope_value必须是{self.valid_slopes}之一，当前值: {slope_value}")

    def _validate_add_drop_params(self, params: Dict[str, Any]) -> None:
        """验证 add_drop 操作的参数

        Args:
            params: 参数字典

        Raises:
            ValueError: 参数不合法
        """
        # 检查必需字段
        if "target_row" not in params:
            raise ValueError("add_drop缺少必需参数: target_row")

        target_row = params["target_row"]

        # 验证数据类型
        if not isinstance(target_row, int):
            raise ValueError(f"target_row必须是整数，当前类型: {type(target_row)}")

        # 验证数值范围
        if target_row < 2:
            raise ValueError(f"target_row必须>=2，当前值: {target_row}")

        # 验证 drop_value（可选参数，默认为2.2）
        if "drop_value" in params:
            drop_value = params["drop_value"]
            if not isinstance(drop_value, (int, float)):
                raise ValueError(f"drop_value必须是数字，当前类型: {type(drop_value)}")
            if drop_value <= 0:
                raise ValueError(f"drop_value必须>0，当前值: {drop_value}")

    def fill_template(self, action_params: ActionParams) -> str:
        """填充PowerShell模板

        Args:
            action_params: 操作参数对象

        Returns:
            填充后的PowerShell脚本
        """
        action = action_params.action
        params = action_params.params

        # 获取对应的模板
        template = self.templates[action]

        # 根据操作类型填充参数
        if action == "modify_slope":
            filled = self._fill_modify_slope_template(template, params)
        elif action == "add_drop":
            filled = self._fill_add_drop_template(template, params)
        else:
            raise ValueError(f"未知操作类型: {action}")

        return filled

    def _fill_modify_slope_template(self, template: str, params: Dict[str, Any]) -> str:
        """填充 modify_slope 模板

        Args:
            template: 原始模板
            params: 参数字典 {target_row, slope_value, end_row}

        Returns:
            填充后的脚本
        """
        # 替换占位符
        filled = template.replace("$targetRow = ___", f"$targetRow = {params['target_row']}")
        filled = filled.replace("$endRow    = ___", f"$endRow    = {params['end_row']}")
        filled = filled.replace("$newSlope  = ___", f"$newSlope  = {params['slope_value']}")

        return filled

    def _fill_add_drop_template(self, template: str, params: Dict[str, Any]) -> str:
        """填充 add_drop 模板

        Args:
            template: 原始模板
            params: 参数字典 {target_row, drop_value (可选，默认2.2)}

        Returns:
            填充后的脚本
        """
        # 获取跌水值，默认为2.2
        drop_value = params.get('drop_value', 2.2)

        # 替换占位符
        filled = template.replace("$i = ___", f"$i = {params['target_row']}")
        filled = filled.replace("$dropValue = ___", f"$dropValue = {drop_value}")

        return filled

    def wrap_with_boilerplate(self, core_script: str) -> str:
        """用Excel操作样板包装核心脚本

        Args:
            core_script: 核心操作脚本

        Returns:
            完整的PowerShell脚本
        """
        return (
            self.excel_boilerplate["header"] +
            "\n" +
            core_script +
            "\n" +
            self.excel_boilerplate["footer"]
        )

    def execute_from_json(
        self,
        json_response: str,
        round_number: Optional[int] = None,
        save_script: bool = True
    ) -> ExecutionResult:
        """从JSON响应执行操作 (主入口方法)

        Args:
            json_response: LLM返回的JSON字符串
            round_number: 当前轮次编号 (用于保存文件名)
            save_script: 是否保存生成的脚本

        Returns:
            ExecutionResult对象

        Raises:
            ValueError: JSON解析或验证失败
        """
        # 1. 解析JSON
        action_params = self.parse_json(json_response)

        print(f"\n[JSON执行器] 操作类型: {action_params.action}")
        print(f"[JSON执行器] 参数: {action_params.params}")
        print(f"[JSON执行器] 推理: {action_params.reasoning}")

        # 2. 填充模板
        core_script = self.fill_template(action_params)

        # 3. 包装完整脚本
        full_script = self.wrap_with_boilerplate(core_script)

        # 4. 保存脚本 (可选)
        if save_script:
            saved_path = self.code_executor.save_code(
                code=full_script,
                language="PowerShell",
                round_number=round_number
            )
            print(f"[JSON执行器] 脚本已保存: {saved_path}")

        # 5. 执行PowerShell脚本
        print(f"[JSON执行器] 开始执行PowerShell脚本...")
        result = self.code_executor.execute(
            code=full_script,
            language="PowerShell",
            timeout=60
        )

        if result.success:
            print(f"[JSON执行器] ✓ 执行成功")
        else:
            print(f"[JSON执行器] ✗ 执行失败: {result.error}")

        return result


# ==========================================
# 使用示例
# ==========================================

if __name__ == "__main__":
    # 测试用例
    from pathlib import Path

    # 配置路径
    current_dir = Path(__file__).parent
    ps_template_dir = current_dir / "ps_template"
    workspace_dir = current_dir / "conv_his"
    excel_path = str(current_dir / "test_space" / "test.xlsx")

    # 创建执行器
    executor = JsonBasedExecutor(
        ps_template_dir=ps_template_dir,
        workspace_dir=workspace_dir,
        excel_path=excel_path
    )

    # 测试1: modify_slope
    json_response_1 = '''
    {
      "action": "modify_slope",
      "params": {
        "target_row": 15,
        "slope_value": 0.005,
        "end_row": 40
      },
      "reasoning": "第20-35行J值持续>2，在上游第15行将坡度从0.01降为0.005"
    }
    '''

    print("=" * 60)
    print("测试1: modify_slope 操作")
    print("=" * 60)

    try:
        result = executor.execute_from_json(json_response_1, round_number=999, save_script=True)
        print(f"\n执行结果:")
        print(f"  成功: {result.success}")
        print(f"  输出: {result.output}")
        print(f"  错误: {result.error}")
        print(f"  耗时: {result.execution_time}秒")
    except Exception as e:
        print(f"\n执行异常: {e}")

    # 测试2: add_drop
    json_response_2 = '''
    ```json
    {
      "action": "add_drop",
      "params": {
        "target_row": 22
      },
      "reasoning": "第22行J值为-1.2严重悬空，在此处插入跌水"
    }
    ```
    '''

    print("\n" + "=" * 60)
    print("测试2: add_drop 操作 (带markdown包裹)")
    print("=" * 60)

    try:
        result = executor.execute_from_json(json_response_2, round_number=998, save_script=True)
        print(f"\n执行结果:")
        print(f"  成功: {result.success}")
        print(f"  输出: {result.output}")
        print(f"  错误: {result.error}")
        print(f"  耗时: {result.execution_time}秒")
    except Exception as e:
        print(f"\n执行异常: {e}")
