# 📦 旧版本代码存档

这个文件夹包含项目开发过程中的旧版本代码和文档，保留用于参考和历史记录。

## 📁 文件分类

### 旧版本复刻脚本（8个）

1. **replicate_simple.py** - 最初的简单版本
2. **replicate_fixed.py** - 修复直线不显示的版本
3. **replicate_with_colors.py** - 添加颜色支持
4. **replicate_perfect.py** - 完善颜色和图层
5. **replicate_with_real_dimensions.py** - 首次尝试真实标注
6. **replicate_with_dimensions_visual.py** - 标注可视化版本
7. **replicate_debug.py** - 调试版本
8. **replicate_dimensions_fixed.py** - 标注坐标修复版本
9. **replicate_with_scale.py** - 标注比例版本（使用 ScaleFactor）

### 旧版本导出脚本（3个）

1. **export_drawing_elements.py** - 基础导出
2. **export_for_replication.py** - 简化导出
3. **export_with_layer_colors.py** - 颜色导出

### 旧版本文档（7个）

1. **图纸复刻使用说明.md** - 初期使用说明
2. **快速开始-复刻图纸.md** - 快速入门
3. **标注复刻说明.md** - 标注功能说明
4. **标注比例说明.md** - 比例功能说明
5. **标注比例正确说明.md** - 比例修正说明
6. **标注调试指南.md** - 调试指南
7. **标注问题解决方案.md** - 问题解决

### 旧版本批处理（1个）

1. **复刻图纸.bat** - 早期批处理菜单

### 诊断工具（2个）

1. **diagnose_drawing.py** - 图纸诊断工具
2. **analyze_drawing_structure.py** - 结构分析工具

### 旧数据文件（3个）

1. **drawing_complete.json** - 完整导出数据
2. **drawing_data.json** - 基础导出数据
3. **drawing_with_dimensions_summary.txt** - 标注数据摘要

## 🎯 当前最新版本

如需使用最新功能，请返回根目录使用：

- **export_with_dimensions.py** - 最新的导出脚本
- **replicate_force_text.py** - 最新的复刻脚本（强制文字版）
- **复刻完整图纸.bat** - 最新的批处理菜单

## 📚 版本演进历史

### 第一阶段：基础功能（replicate_simple.py）
- 实现基本的线段复刻
- 问题：直线不显示

### 第二阶段：修复显示（replicate_fixed.py）
- 修复直线显示问题
- 添加多段线支持
- 问题：颜色不正确

### 第三阶段：颜色支持（replicate_with_colors.py → replicate_perfect.py）
- 正确导出和应用图层颜色
- 完善属性复刻
- 问题：标注对象缺失

### 第四阶段：标注支持（replicate_with_real_dimensions.py）
- 添加标注对象导出
- 实现真实标注创建
- 问题：标注创建失败

### 第五阶段：标注修复（replicate_dimensions_fixed.py）
- 修复坐标点缺失问题
- 使用 text_position 作为 dim_line_point
- 问题：标注值不正确

### 第六阶段：比例支持（replicate_with_scale.py）
- 尝试使用 ScaleFactor
- 问题：ScaleFactor 影响视觉大小而非数值

### 第七阶段：最终方案（replicate_force_text.py）✅
- 使用 TextOverride 强制设置标注值
- 设置 DIMLFAC = 1.0 禁用自动缩放
- 完美解决标注值显示问题

## ⚠️ 注意事项

这些文件仅供参考，可能包含以下问题：
- 已知的 bug
- 不完整的功能
- 已被更好方案替代的实现

**建议使用根目录的最新版本脚本！**

## 🗑️ 清理说明

如果你确定不再需要这些文件，可以安全删除整个 `deprecated` 文件夹。

所有功能都已在最新版本中实现。

