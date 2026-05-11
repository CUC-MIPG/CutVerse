"""
测试节点类型标准化功能

验证旧格式的节点（type: "computer-use" + action_type）
能够被正确识别并转换为新格式
"""

import sys
import os

# 添加项目根目录到 Python 路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)


def test_normalize_legacy_gui_node():
    """测试旧格式的 GUI 节点标准化"""
    from useit_ai_run.workflow_management import normalize_computer_use_node_type, COMPUTER_USE_GUI_NODE_TYPE

    node_dict = {
        "id": "1766688781834101",
        "data": {
            "type": "computer-use",
            "action_type": "gui",
            "instruction": "打开微信桌面客户端窗口"
        }
    }

    normalized = normalize_computer_use_node_type(node_dict)
    assert normalized == COMPUTER_USE_GUI_NODE_TYPE
    assert normalized == "computer-use-gui"

    print("[OK] Legacy GUI node normalization test passed")


def test_normalize_legacy_excel_node():
    """测试旧格式的 Excel 节点标准化"""
    from useit_ai_run.workflow_management import normalize_computer_use_node_type, COMPUTER_USE_EXCEL_NODE_TYPE

    node_dict = {
        "id": "123456",
        "data": {
            "type": "computer-use",
            "action_type": "excel",
            "instruction": "打开Excel文件"
        }
    }

    normalized = normalize_computer_use_node_type(node_dict)
    assert normalized == COMPUTER_USE_EXCEL_NODE_TYPE
    assert normalized == "computer-use-excel"

    print("[OK] Legacy Excel node normalization test passed")


def test_normalize_legacy_word_node():
    """测试旧格式的 Word 节点标准化"""
    from useit_ai_run.workflow_management import normalize_computer_use_node_type, COMPUTER_USE_WORD_NODE_TYPE

    node_dict = {
        "id": "123457",
        "data": {
            "type": "computer-use",
            "action_type": "word",
            "instruction": "创建Word文档"
        }
    }

    normalized = normalize_computer_use_node_type(node_dict)
    assert normalized == COMPUTER_USE_WORD_NODE_TYPE
    assert normalized == "computer-use-word"

    print("[OK] Legacy Word node normalization test passed")


def test_normalize_legacy_autocad_node():
    """测试旧格式的 AutoCAD 节点标准化"""
    from useit_ai_run.workflow_management import normalize_computer_use_node_type, COMPUTER_USE_AUTOCAD_NODE_TYPE

    node_dict = {
        "id": "123458",
        "data": {
            "type": "computer-use",
            "action_type": "autocad",
            "instruction": "绘制CAD图形"
        }
    }

    normalized = normalize_computer_use_node_type(node_dict)
    assert normalized == COMPUTER_USE_AUTOCAD_NODE_TYPE
    assert normalized == "computer-use-autocad"

    print("[OK] Legacy AutoCAD node normalization test passed")


def test_normalize_new_format_node():
    """测试新格式的节点不会被修改"""
    from useit_ai_run.workflow_management import normalize_computer_use_node_type, COMPUTER_USE_GUI_NODE_TYPE

    node_dict = {
        "id": "123459",
        "data": {
            "type": "computer-use-gui",
            "instruction": "打开微信"
        }
    }

    normalized = normalize_computer_use_node_type(node_dict)
    assert normalized == COMPUTER_USE_GUI_NODE_TYPE
    assert normalized == "computer-use-gui"

    print("[OK] New format node normalization test passed")


def test_normalize_legacy_node_without_action_type():
    """测试旧格式节点但没有 action_type（应该默认为 GUI）"""
    from useit_ai_run.workflow_management import normalize_computer_use_node_type, COMPUTER_USE_GUI_NODE_TYPE

    node_dict = {
        "id": "123460",
        "data": {
            "type": "computer-use",
            "instruction": "执行某个操作"
        }
    }

    normalized = normalize_computer_use_node_type(node_dict)
    assert normalized == COMPUTER_USE_GUI_NODE_TYPE
    assert normalized == "computer-use-gui"

    print("[OK] Legacy node without action_type normalization test passed")


def test_normalize_non_computer_use_node():
    """测试非 Computer Use 节点保持不变"""
    from useit_ai_run.workflow_management import normalize_computer_use_node_type

    node_dict = {
        "id": "123461",
        "data": {
            "type": "flow-control-loop",
            "instruction": "循环执行"
        }
    }

    normalized = normalize_computer_use_node_type(node_dict)
    assert normalized == "flow-control-loop"

    print("[OK] Non-Computer Use node normalization test passed")


if __name__ == "__main__":
    """运行所有测试"""
    print("\n" + "="*60)
    print("Testing Node Type Normalization")
    print("="*60 + "\n")

    try:
        test_normalize_legacy_gui_node()
        test_normalize_legacy_excel_node()
        test_normalize_legacy_word_node()
        test_normalize_legacy_autocad_node()
        test_normalize_new_format_node()
        test_normalize_legacy_node_without_action_type()
        test_normalize_non_computer_use_node()

        print("\n" + "="*60)
        print("[SUCCESS] All normalization tests passed!")
        print("="*60 + "\n")

    except Exception as e:
        print(f"\n[FAILED] Test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        exit(1)
