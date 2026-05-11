# AutoCAD 自动化控制项目

使用 Python + COM 接口实现对 AutoCAD 的自动化控制。

## 功能特性

### 🎨 绘图功能
- ✅ 连接到正在运行的 AutoCAD 实例
- ✅ 绘制基本图形（线、圆、圆弧、矩形）
- ✅ 添加文字标注
- ✅ 图层管理（创建、切换）
- ✅ 执行 AutoCAD 命令
- ✅ 保存文件

### 📊 信息获取
- ✅ 获取图纸详细信息（文件名、路径、版本等）
- ✅ 获取图层信息（名称、颜色、状态）
- ✅ 统计实体类型和数量
- ✅ 获取图纸边界和尺寸
- ✅ 分析布局和视口（小图纸识别）
- ✅ 统计图块使用情况

### 🔄 图纸复刻
- ✅ 导出所有图形元素（坐标、属性）
- ✅ 自动生成复刻代码
- ✅ 支持直线、圆、圆弧、多段线、文字
- ✅ 完整保留几何信息
- ✅ 支持 JSON 数据导出

## 环境要求

- Windows 操作系统
- Python 3.6+
- AutoCAD（任意版本，需已安装）

## 安装步骤

### 方式1：使用 Conda 环境（推荐） ⭐

1. **创建 Conda 环境**（首次使用）
   ```bash
   # 双击运行
   setup_conda.bat
   
   # 或者手动执行
   conda create -n autocad_env python=3.10 -y
   conda activate autocad_env
   pip install -r requirements.txt
   ```

2. **确保 AutoCAD 已安装**

详细说明请查看：[Conda 环境配置指南](conda_quickstart.md)

### 方式2：使用系统 Python

```bash
pip install -r requirements.txt
```

### 注意事项

本项目通过 COM 接口与 AutoCAD 通信，因此需要在系统中安装 AutoCAD。

## 使用方法

### 🚀 快速开始

#### 1. 绘图示例

1. **打开 AutoCAD**（必须先启动 AutoCAD）

2. **运行示例程序**：

```bash
python examples.py
```

3. **选择示例**：根据菜单提示选择要运行的示例

#### 2. 获取图纸信息

```bash
# 一键运行
获取图纸信息.bat

# 或直接运行 Python 脚本
python get_drawing_info.py     # 详细报告
python quick_info.py            # 快速查看
```

#### 3. 复刻图纸

```bash
# 一键运行
复刻图纸.bat

# 或手动执行
python export_for_replication.py  # 导出元素
python replicate_simple.py         # 复刻到新图纸
```

**详细教程**：
- 📖 [如何获取图纸信息](如何获取图纸信息.md)
- 📖 [图纸复刻使用说明](图纸复刻使用说明.md)
- 📖 [快速开始-复刻图纸](快速开始-复刻图纸.md)

### 基本使用

```python
from autocad_controller import AutoCADController

# 创建控制器实例
cad = AutoCADController()

# 连接到运行中的 AutoCAD
if cad.connect():
    # 绘制矩形
    cad.draw_rectangle((0, 0), (100, 50))
    
    # 绘制圆
    cad.draw_circle((50, 25, 0), 15)
    
    # 添加文字
    cad.add_text("Hello AutoCAD!", (10, 60, 0), 5)
    
    # 缩放到全部显示
    cad.zoom_extents()
```

## 核心 API

### AutoCADController 类

#### 连接方法

- `connect()` - 连接到运行中的 AutoCAD
- `start_autocad()` - 启动新的 AutoCAD 实例
- `close()` - 关闭连接

#### 绘图方法

- `draw_line(start_point, end_point)` - 绘制直线
- `draw_circle(center, radius)` - 绘制圆
- `draw_rectangle(corner1, corner2)` - 绘制矩形
- `add_text(text, position, height)` - 添加文字

#### 图层方法

- `get_all_layers()` - 获取所有图层
- `create_layer(layer_name, color)` - 创建新图层
- `set_active_layer(layer_name)` - 设置当前图层

#### 信息获取方法

- `get_drawing_info()` - 获取图纸基本信息（返回字典）
- `print_drawing_info()` - 打印图纸信息
- `get_layer_details()` - 获取图层详细信息
- `print_layer_details()` - 打印图层详情表格
- `get_entities_by_type()` - 获取实体类型统计
- `print_entity_statistics()` - 打印实体统计
- `get_bounds()` - 获取图纸边界
- `print_bounds()` - 打印边界信息
- `get_blocks_count()` - 获取图块统计
- `get_all_viewports_info()` - 获取视口信息
- `analyze_drawing_structure()` - 综合分析图纸结构

#### 其他方法

- `execute_command(command)` - 执行 AutoCAD 命令
- `zoom_extents()` - 缩放到全部显示
- `save_as(file_path)` - 另存为文件
- `get_entity_count()` - 获取实体数量

## 示例说明

### 绘图示例
- **示例1**: 绘制基本图形（矩形、圆和对角线）
- **示例2**: 图层管理（创建图层并在不同图层上绘制）
- **示例3**: 绘制图案（网格和规律图案）
- **示例4**: 绘制几何图形（正多边形）
- **示例5**: 执行命令（直接执行 AutoCAD 命令）
- **示例6**: 房屋平面图（综合示例）

### 信息获取示例

#### 获取图纸基本信息
```python
from autocad_controller import AutoCADController

cad = AutoCADController()
if cad.connect():
    # 方式1：打印格式化信息
    cad.print_drawing_info()
    
    # 方式2：获取字典数据
    info = cad.get_drawing_info()
    print(f"文件名: {info['文件名']}")
    print(f"实体数: {info['模型空间实体数']}")
```

#### 分析图层
```python
cad = AutoCADController()
if cad.connect():
    # 打印图层表格
    cad.print_layer_details()
    
    # 获取图层数据
    layers = cad.get_layer_details()
    active_layers = [l for l in layers if l['是否开启']]
```

#### 统计实体类型
```python
cad = AutoCADController()
if cad.connect():
    # 打印统计
    cad.print_entity_statistics()
    
    # 获取数据
    entities = cad.get_entities_by_type()
    line_count = entities.get('AcDbLine', 0)
```

### 图纸复刻示例

#### 导出并复刻图纸
```python
# 步骤1：导出原图纸元素
from export_for_replication import export_drawing_simple
elements = export_drawing_simple()

# 步骤2：保存数据
from export_for_replication import save_elements
save_elements(elements, 'my_drawing.json')

# 步骤3：生成复刻代码
from export_for_replication import generate_replication_script
generate_replication_script(elements, 'replicate_my_drawing.py')

# 步骤4：在新图纸中运行复刻代码
# python replicate_my_drawing.py
```

## 坐标系统

AutoCAD 使用三维坐标系统：
- `(x, y, z)` - x横坐标，y纵坐标，z高度
- 平面绘图时 z 通常为 0

## 常见问题

### Q: 提示"连接失败"？
A: 请确保 AutoCAD 已经启动并且可见。

### Q: 如何启动 AutoCAD？
A: 可以使用 `start_autocad()` 方法，或手动打开 AutoCAD。

### Q: 支持哪些 AutoCAD 版本？
A: 支持所有安装了 COM 接口的 AutoCAD 版本（2000及以后版本）。

### Q: 可以控制多个 AutoCAD 实例吗？
A: 默认连接到最后打开的实例。要控制特定实例需要额外的代码。

### Q: 如何保存文件？
A: 使用 `save_as(file_path)` 方法，路径必须是完整路径。

## 进阶使用

### 批量处理

```python
cad = AutoCADController()
if cad.connect():
    # 批量绘制
    for i in range(10):
        x = i * 50
        cad.draw_circle((x, 0, 0), 10)
```

### 读取数据

```python
# 获取所有图层
layers = cad.get_all_layers()

# 获取实体数量
count = cad.get_entity_count()
```

### 执行复杂命令

```python
# 执行命令字符串
cad.execute_command("_LINE 0,0 100,100 ")
cad.execute_command("_ZOOM E")
```

## 扩展开发

你可以基于 `AutoCADController` 类扩展更多功能：

- 读取图纸中的现有对象
- 修改对象属性（颜色、线型等）
- 创建块和插入块
- 导入导出不同格式
- 批量处理多个文件

## 📁 项目文件说明

### 核心文件
- `autocad_controller.py` - AutoCAD 控制器核心类
- `examples.py` - 绘图示例集合

### 信息获取工具
- `get_drawing_info.py` - 获取图纸详细信息（完整版）
- `quick_info.py` - 快速查看图纸关键信息
- `get_drawing_info_demo.py` - 信息获取演示
- `获取图纸信息.bat` - 一键运行批处理

### 图纸复刻工具
- `export_for_replication.py` - 导出图纸元素（简化版，推荐）
- `export_drawing_elements.py` - 导出图纸元素（完整版）
- `replicate_simple.py` - 复刻代码（自动生成）
- `replicate_drawing.py` - 复刻代码（自动生成）
- `复刻图纸.bat` - 一键运行批处理

### 文档
- `README.md` - 项目主文档（本文件）
- `如何获取图纸信息.md` - 信息获取详细教程
- `图纸复刻使用说明.md` - 复刻功能详细说明
- `快速开始-复刻图纸.md` - 复刻功能快速入门
- `获取图纸信息说明.md` - 信息获取功能说明
- `INSTALL_GUIDE.md` - 安装指南
- `conda_quickstart.md` - Conda 环境配置

### 特定项目
- `draw_u_channel.py` - U型渠绘制工具
- `replicate_u_channel.py` - U型渠复刻工具
- `U型渠绘制说明.md` - U型渠专题文档
- `快速使用指南-识别小图纸.md` - 小图纸识别指南
- `识别小图纸数量说明.md` - 小图纸数量统计

### 配置和测试
- `requirements.txt` - Python 依赖列表
- `setup_conda.bat` - Conda 环境配置脚本
- `install.bat` - 快速安装脚本
- `test_ezdxf.py` - DXF 文件测试

## 参考资料

- [AutoCAD ActiveX/COM API 文档](https://help.autodesk.com/view/OARX/2024/CHS/)
- [pywin32 文档](https://github.com/mhammond/pywin32)

## 常见应用场景

### 1. 图纸信息查询
快速了解图纸内容、图层、实体统计等信息。

### 2. 图纸复刻与备份
将图纸内容导出为数据格式，可以：
- 备份到版本控制系统
- 生成变体图纸
- 批量修改后重建

### 3. 自动化绘图
根据数据或计算结果自动生成 CAD 图纸。

### 4. 批量处理
对多个图纸进行统一操作。

### 5. 图纸分析
分析图纸结构、识别小图纸数量等。

## 许可证

MIT License

## 作者

Created with ❤️ for AutoCAD automation

---

**提示**: 使用前请确保已经打开 AutoCAD！

## 更新日志

### v2.0 (最新)
- ✅ 新增图纸元素导出功能
- ✅ 新增自动复刻代码生成
- ✅ 新增详细的图纸信息获取
- ✅ 新增图层、实体、边界分析
- ✅ 新增布局和视口识别
- ✅ 完善文档和使用指南

### v1.0
- ✅ 基础绘图功能
- ✅ 图层管理
- ✅ 命令执行
- ✅ 基本示例

