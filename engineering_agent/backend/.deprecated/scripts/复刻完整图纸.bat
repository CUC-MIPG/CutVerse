@echo off
chcp 65001 > nul
echo ========================================
echo   AutoCAD 完整图纸复刻工具
echo   (包含标注支持)
echo ========================================
echo.
echo 请选择操作:
echo.
echo 【导出】
echo   1. 导出图纸 (包含标注)
echo.
echo 【复刻】  
echo   2. 复刻 - 强制文字版 (推荐) ⭐ 最新
echo   3. 复刻 - 修复版
echo   4. 复刻 - 带比例 (标注值 x25)
echo   5. 复刻 - 真实标注对象
echo   6. 复刻 - 调试模式 (显示详细信息)
echo   7. 复刻 - 可视化标注
echo   8. 复刻 - 仅基本元素 (不含标注)
echo.
echo   0. 退出
echo.

choice /c 123456780 /n /m "请选择 [1/2/3/4/5/6/7/8/0]: "

if errorlevel 9 goto :end
if errorlevel 8 goto :replicate_basic
if errorlevel 7 goto :replicate_visual
if errorlevel 6 goto :replicate_debug
if errorlevel 5 goto :replicate_real
if errorlevel 4 goto :replicate_scale
if errorlevel 3 goto :replicate_fixed
if errorlevel 2 goto :replicate_force
if errorlevel 1 goto :export

:export
echo.
echo ========================================
echo 正在导出原图纸（包含标注）...
echo ========================================
echo.
echo 请确保：
echo   1. AutoCAD 已打开
echo   2. 原图纸已加载
echo.
pause
python export_with_dimensions.py
pause
goto :end

:replicate_force
echo.
echo ========================================
echo 正在复刻（强制文字版）...
echo ========================================
echo.
if not exist drawing_with_dimensions.json (
    echo ❌ 找不到 drawing_with_dimensions.json
    echo.
    echo 请先执行"选项1"导出图纸！
    pause
    goto :end
)
echo 功能：
echo   ✅ 直接使用 JSON 中的 measurement 值
echo   ✅ 强制用 TextOverride 显示
echo   ✅ 设置 DIMLFAC = 1.0 禁用自动缩放
echo   ✅ 不受 AutoCAD 标注样式影响
echo.
echo 解决问题：
echo   - 标注显示不正确（如显示 32 而不是 800）
echo   - AutoCAD 自动应用了不需要的缩放
echo.
echo 请确保：
echo   1. AutoCAD 已打开
echo   2. 已创建新的空白图纸
echo.
pause
python replicate_force_text.py
pause
goto :end

:replicate_fixed
echo.
echo ========================================
echo 正在复刻（修复版 - 无比例）...
echo ========================================
echo.
if not exist drawing_with_dimensions.json (
    echo ❌ 找不到 drawing_with_dimensions.json
    echo.
    echo 请先执行"选项1"导出图纸！
    pause
    goto :end
)
echo 修复内容：
echo   ✅ 解决 dim_line_point 缺失问题
echo   ✅ 使用 text_position 作为标注线位置
echo   ✅ 角度标注用文字表示
echo.
echo 请确保：
echo   1. AutoCAD 已打开
echo   2. 已创建新的空白图纸
echo.
pause
python replicate_dimensions_fixed.py
pause
goto :end

:replicate_scale
echo.
echo ========================================
echo 正在复刻（带比例 x25）...
echo ========================================
echo.
if not exist drawing_with_dimensions.json (
    echo ❌ 找不到 drawing_with_dimensions.json
    echo.
    echo 请先执行"选项1"导出图纸！
    pause
    goto :end
)
echo 功能：
echo   ✅ 所有标注值乘以 25
echo   ✅ 例如：测量值 800 → 显示 20000
echo   ✅ 自动应用到所有标注
echo.
echo 如需修改比例，请编辑 replicate_with_scale.py
echo 找到 DIMENSION_SCALE_FACTOR = 25 并修改
echo.
echo 请确保：
echo   1. AutoCAD 已打开
echo   2. 已创建新的空白图纸
echo.
pause
python replicate_with_scale.py
pause
goto :end

:replicate_real
echo.
echo ========================================
echo 正在复刻（真实标注对象-原始版）...
echo ========================================
echo.
if not exist drawing_with_dimensions.json (
    echo ❌ 找不到 drawing_with_dimensions.json
    echo.
    echo 请先执行"选项1"导出图纸！
    pause
    goto :end
)
echo 请确保：
echo   1. AutoCAD 已打开
echo   2. 已创建新的空白图纸
echo.
pause
python replicate_with_real_dimensions.py
pause
goto :end

:replicate_debug
echo.
echo ========================================
echo 正在复刻（调试模式）...
echo ========================================
echo.
if not exist drawing_with_dimensions.json (
    echo ❌ 找不到 drawing_with_dimensions.json
    echo.
    echo 请先执行"选项1"导出图纸！
    pause
    goto :end
)
echo 此模式会显示：
echo   ✅ 每个标注的详细信息
echo   ✅ 每个标注的创建过程
echo   ✅ 详细的错误信息
echo   ✅ 成功/失败统计
echo.
echo 请确保：
echo   1. AutoCAD 已打开
echo   2. 已创建新的空白图纸
echo.
pause
python replicate_debug.py
pause
goto :end

:replicate_visual
echo.
echo ========================================
echo 正在复刻（可视化标注）...
echo ========================================
echo.
if not exist drawing_with_dimensions.json (
    echo ❌ 找不到 drawing_with_dimensions.json
    echo.
    echo 请先执行"选项1"导出图纸！
    pause
    goto :end
)
echo 请确保：
echo   1. AutoCAD 已打开
echo   2. 已创建新的空白图纸
echo.
pause
python replicate_with_dimensions_visual.py
pause
goto :end

:replicate_basic
echo.
echo ========================================
echo 正在复刻（仅基本元素）...
echo ========================================
echo.
if exist drawing_complete.json (
    python replicate_perfect.py
) else if exist drawing_with_dimensions.json (
    python replicate_with_colors.py
) else (
    echo ❌ 找不到数据文件
    echo.
    echo 请先导出图纸！
)
pause
goto :end

:end

