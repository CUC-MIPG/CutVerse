"""
创建测试Excel文件
自动生成测试数据，方便测试Excel Executor
"""

from pathlib import Path

try:
    import openpyxl
    from openpyxl import Workbook
except ImportError:
    print("错误: 需要安装 openpyxl")
    print("运行: pip install openpyxl")
    exit(1)


def create_test_excel():
    """创建测试Excel文件"""

    print("\n" + "=" * 60)
    print("创建测试Excel文件")
    print("=" * 60)

    # 创建工作簿
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"

    # 添加表头
    ws['A1'] = '姓名'
    ws['B1'] = '销售额'
    ws['C1'] = '备注'

    # 添加测试数据
    test_data = [
        ('张三', 120, ''),
        ('李四', 95, ''),
        ('王五', 150, ''),
        ('赵六', 88, ''),
        ('孙七', 200, ''),
        ('周八', 75, ''),
        ('吴九', 130, ''),
        ('郑十', 110, ''),
    ]

    for i, (name, sales, note) in enumerate(test_data, start=2):
        ws[f'A{i}'] = name
        ws[f'B{i}'] = sales
        ws[f'C{i}'] = note

    # 设置列宽
    ws.column_dimensions['A'].width = 12
    ws.column_dimensions['B'].width = 12
    ws.column_dimensions['C'].width = 15

    # 保存文件
    file_path = Path(__file__).parent / "test_space" / "test_data.xlsx"
    # 确保目录存在
    file_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(file_path)

    print(f"\n✓ 测试文件创建成功!")
    print(f"  文件路径: {file_path}")
    print(f"  数据行数: {len(test_data) + 1} (含表头)")
    print(f"\n文件内容预览:")
    print("  | 姓名 | 销售额 | 备注 |")
    print("  |------|--------|------|")
    for name, sales, note in test_data:
        print(f"  | {name} | {sales:6} | {note:4} |")

    print("\n" + "=" * 60)
    print("测试数据说明:")
    print("  - B列包含销售额数据 (75-200)")
    print("  - 大于100的值: 张三(120), 王五(150), 孙七(200), 吴九(130), 郑十(110)")
    print("  - 小于100的值: 李四(95), 赵六(88), 周八(75)")
    print("\n建议的测试指令:")
    print("  1. '将B列所有大于100的值标红'")
    print("  2. '在C列对应B列大于100的行添加'优秀''")
    print("  3. '将B列小于90的值背景色设置为黄色'")
    print("=" * 60)

    return file_path


def main():
    try:
        file_path = create_test_excel()
        print(f"\n下一步:")
        print(f"  1. 运行快速测试: python quick_test.py")
        print(f"  2. 运行完整测试: python excel_executor/examples/test_basic.py")
        print(f"  3. 使用测试文件: {file_path}")
    except Exception as e:
        print(f"\n✗ 创建失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
