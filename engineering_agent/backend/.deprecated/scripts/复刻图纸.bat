@echo off
chcp 65001 > nul
echo ================================
echo   AutoCAD 图纸复刻工具
echo ================================
echo.
echo 请选择功能:
echo   1. 导出图纸元素（简化版 - 推荐）
echo   2. 导出图纸元素（完整版）
echo   3. 运行复刻代码
echo   4. 退出
echo.

choice /c 1234 /n /m "请选择 [1/2/3/4]: "

if errorlevel 4 goto :end
if errorlevel 3 goto :replicate
if errorlevel 2 goto :export_full
if errorlevel 1 goto :export_simple

:export_simple
echo.
echo 正在运行简化版导出...
echo （支持：直线、圆、圆弧、多段线、文字）
echo.
python export_for_replication.py
pause
goto :end

:export_full
echo.
echo 正在运行完整版导出...
echo （支持所有类型的图形元素）
echo.
python export_drawing_elements.py
pause
goto :end

:replicate
echo.
echo 请选择要运行的复刻代码:
echo   1. replicate_simple.py （简化版生成的）
echo   2. replicate_drawing.py （完整版生成的）
echo   3. 其他文件
echo.

choice /c 123 /n /m "请选择 [1/2/3]: "

if errorlevel 3 goto :replicate_custom
if errorlevel 2 goto :replicate_full
if errorlevel 1 goto :replicate_simple_file

:replicate_simple_file
if exist replicate_simple.py (
    echo.
    echo 正在运行 replicate_simple.py...
    python replicate_simple.py
) else (
    echo.
    echo ❌ 文件 replicate_simple.py 不存在
    echo 请先导出图纸元素
)
pause
goto :end

:replicate_full_file
if exist replicate_drawing.py (
    echo.
    echo 正在运行 replicate_drawing.py...
    python replicate_drawing.py
) else (
    echo.
    echo ❌ 文件 replicate_drawing.py 不存在
    echo 请先导出图纸元素
)
pause
goto :end

:replicate_custom
set /p filename="请输入文件名: "
if exist %filename% (
    echo.
    echo 正在运行 %filename%...
    python %filename%
) else (
    echo.
    echo ❌ 文件 %filename% 不存在
)
pause
goto :end

:end

