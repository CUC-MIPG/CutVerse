@echo off
chcp 65001 > nul
echo ================================
echo   AutoCAD 图纸信息获取工具
echo ================================
echo.
echo 请选择运行模式:
echo   1. 详细报告 (包含所有信息)
echo   2. 快速查看 (只看关键信息)
echo   3. 退出
echo.

choice /c 123 /n /m "请选择 [1/2/3]: "

if errorlevel 3 goto :end
if errorlevel 2 goto :quick
if errorlevel 1 goto :detail

:detail
echo.
echo 正在运行详细报告模式...
echo.
python get_drawing_info.py
goto :end

:quick
echo.
echo 正在运行快速查看模式...
echo.
python quick_info.py
pause
goto :end

:end

