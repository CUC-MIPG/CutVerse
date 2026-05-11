@echo off
chcp 65001 >nul
echo ========================================
echo 开始整理项目文件...
echo ========================================
echo.

echo 移动旧版本复刻脚本...
move /Y replicate_fixed.py deprecated\ 2>nul
move /Y replicate_with_colors.py deprecated\ 2>nul
move /Y replicate_perfect.py deprecated\ 2>nul
move /Y replicate_with_dimensions_visual.py deprecated\ 2>nul
move /Y replicate_with_real_dimensions.py deprecated\ 2>nul
move /Y replicate_debug.py deprecated\ 2>nul
move /Y replicate_dimensions_fixed.py deprecated\ 2>nul
move /Y replicate_with_scale.py deprecated\ 2>nul
echo   ✅ 复刻脚本已移动

echo.
echo 移动旧版本导出脚本...
move /Y export_drawing_elements.py deprecated\ 2>nul
move /Y export_for_replication.py deprecated\ 2>nul
move /Y export_with_layer_colors.py deprecated\ 2>nul
echo   ✅ 导出脚本已移动

echo.
echo 移动旧版本文档...
move /Y 图纸复刻使用说明.md deprecated\ 2>nul
move /Y 快速开始-复刻图纸.md deprecated\ 2>nul
move /Y 标注复刻说明.md deprecated\ 2>nul
move /Y 标注比例说明.md deprecated\ 2>nul
move /Y 标注比例正确说明.md deprecated\ 2>nul
move /Y 标注调试指南.md deprecated\ 2>nul
move /Y 标注问题解决方案.md deprecated\ 2>nul
echo   ✅ 文档已移动

echo.
echo 移动旧批处理...
move /Y 复刻图纸.bat deprecated\ 2>nul
echo   ✅ 批处理已移动

echo.
echo 移动诊断工具...
move /Y diagnose_drawing.py deprecated\ 2>nul
move /Y analyze_drawing_structure.py deprecated\ 2>nul
echo   ✅ 诊断工具已移动

echo.
echo 移动旧数据文件...
move /Y drawing_complete.json deprecated\ 2>nul
move /Y drawing_data.json deprecated\ 2>nul
move /Y drawing_with_dimensions_summary.txt deprecated\ 2>nul
echo   ✅ 数据文件已移动

echo.
echo 移动示例文件到 examples...
move /Y draw_u_channel.py examples\ 2>nul
move /Y replicate_u_channel.py examples\ 2>nul
move /Y U型渠绘制说明.md examples\ 2>nul
move /Y 快速绘制U型渠.md examples\ 2>nul
move /Y u_channel.svg examples\ 2>nul
move /Y examples.py examples\ 2>nul
move /Y get_drawing_info_demo.py examples\ 2>nul
move /Y test_ezdxf.py examples\ 2>nul
move /Y run_examples.bat examples\ 2>nul
move /Y 快速使用指南-识别小图纸.md examples\ 2>nul
move /Y 识别小图纸数量说明.md examples\ 2>nul
echo   ✅ 示例文件已移动

echo.
echo ========================================
echo ✅ 整理完成！
echo ========================================
echo.
echo 根目录现在只保留：
echo   - 核心代码 (autocad_controller.py)
echo   - 最新脚本 (export_with_dimensions.py, replicate_force_text.py)
echo   - 信息工具 (get_drawing_info.py, quick_info.py)
echo   - 批处理 (复刻完整图纸.bat, 获取图纸信息.bat)
echo   - 安装脚本
echo   - 文档和配置
echo.
echo 旧版本代码在: deprecated\
echo 示例代码在: examples\
echo.
pause

