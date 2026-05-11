"""Test path extraction for preliminary_calculation tool"""
import re
import os

def test_path_extraction(requirements):
    """Extract file path from requirements string"""
    # Try absolute path first
    abs_path_pattern = r'([A-Z]:\\(?:[^\\/:*?"<>|\r\n]+\\)*[^\\/:*?"<>|\r\n]+\.xlsx?|/(?:[^/\0]+/)*[^/\0]+\.xlsx?)'
    abs_match = re.search(abs_path_pattern, requirements, re.IGNORECASE)

    if abs_match:
        file_path = abs_match.group(1)
        file_path = os.path.normpath(file_path)
        return ('absolute', file_path)

    # Try filename pattern
    filename_pattern = r'([A-Za-z0-9_\u4e00-\u9fa5\-]+\.xlsx?)'
    filename_match = re.search(filename_pattern, requirements)

    if filename_match:
        return ('filename', filename_match.group(1))

    return ('none', None)

# Test cases
test_cases = [
    ("对文件 Final_test_1.xlsx 进行试算", 'filename', 'Final_test_1.xlsx'),
    (r"处理 D:\data\test_file.xlsx", 'absolute', r'D:\data\test_file.xlsx'),
    (r"对 D:\develop\New_Start\engineering_agent\local_engine\controllers\excel\test_space\Final_test.xlsx 进行计算",
     'absolute', r'D:\develop\New_Start\engineering_agent\local_engine\controllers\excel\test_space\Final_test.xlsx'),
    ("调整参数到合理范围", 'none', None),
    (r"C:\Users\test\数据表.xlsx", 'absolute', r'C:\Users\test\数据表.xlsx'),
]

print("=" * 80)
print("Path Extraction Tests")
print("=" * 80)

all_passed = True
for i, (input_str, expected_type, expected_path) in enumerate(test_cases, 1):
    result_type, result_path = test_path_extraction(input_str)

    passed = result_type == expected_type
    if expected_path and result_path:
        # Normalize for comparison
        passed = passed and os.path.normpath(result_path) == os.path.normpath(expected_path)

    status = "PASS" if passed else "FAIL"
    print(f"\nTest {i}: [{status}]")
    print(f"  Input: {input_str[:60]}...")
    print(f"  Expected: {expected_type} - {expected_path}")
    print(f"  Got:      {result_type} - {result_path}")

    if not passed:
        all_passed = False

print("\n" + "=" * 80)
if all_passed:
    print("All tests PASSED")
else:
    print("Some tests FAILED")
print("=" * 80)
