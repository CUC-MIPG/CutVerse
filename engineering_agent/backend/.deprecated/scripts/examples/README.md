# 📚 示例代码

这个文件夹包含各种使用示例和教程，帮助你快速上手 AutoCAD Python 自动化。

## 🎯 示例列表

### 1. U型渠绘制示例

完整的 U 型渠道绘制示例，展示如何使用 API 绘制复杂图形。

**文件：**
- `draw_u_channel.py` - 主绘制脚本
- `replicate_u_channel.py` - 识别和复刻脚本
- `U型渠绘制说明.md` - 详细文档
- `快速绘制U型渠.md` - 快速指南
- `u_channel.svg` - 参考图形

**运行：**
```bash
cd examples
python draw_u_channel.py
```

**功能展示：**
- 绘制直线和圆弧
- 添加标注和文字
- 创建图层
- 设置颜色和样式

### 2. 图纸信息获取示例

演示如何获取 AutoCAD 图纸的详细信息。

**文件：**
- `get_drawing_info_demo.py` - 信息获取演示

**运行：**
```bash
cd examples
python get_drawing_info_demo.py
```

**功能展示：**
- 获取图纸基本信息
- 统计实体数量
- 查看图层信息
- 分析图纸结构

### 3. 小图纸识别示例

演示如何批量识别和统计小图纸中的元素数量。

**文件：**
- `快速使用指南-识别小图纸.md` - 详细教程
- `识别小图纸数量说明.md` - 功能说明

**适用场景：**
- 批量统计图纸元素
- 质量检查
- 数据分析

### 4. 基础 API 使用示例

展示核心 API 的基本用法。

**文件：**
- `examples.py` - 综合示例

**运行：**
```bash
cd examples
python examples.py
```

**功能展示：**
- 连接 AutoCAD
- 绘制基本图形
- 添加文字
- 图层管理

### 5. DXF 文件处理示例

使用 ezdxf 库处理 DXF 文件的示例。

**文件：**
- `test_ezdxf.py` - ezdxf 测试脚本

**运行：**
```bash
cd examples
python test_ezdxf.py
```

### 6. 批处理示例

**文件：**
- `run_examples.bat` - 运行所有示例的批处理

**运行：**
```bash
cd examples
run_examples.bat
```

## 🚀 快速开始

### 1. 确保环境已配置

```bash
# 返回项目根目录
cd ..

# 激活 Conda 环境
activate_env.bat
```

### 2. 打开 AutoCAD

确保 AutoCAD 已经打开并准备好接受命令。

### 3. 运行示例

```bash
cd examples
python draw_u_channel.py
```

## 📖 学习路径

### 入门（推荐顺序）

1. **examples.py** - 了解基本 API 使用
2. **get_drawing_info_demo.py** - 学习信息获取
3. **draw_u_channel.py** - 绘制复杂图形

### 进阶

1. **replicate_u_channel.py** - 图纸识别和复刻
2. **快速使用指南-识别小图纸.md** - 批量处理

## 💡 核心概念

### 1. 连接 AutoCAD

```python
from autocad_controller import AutoCADController

cad = AutoCADController()
if cad.connect():
    print("✅ 连接成功")
```

### 2. 绘制基本图形

```python
# 绘制直线
cad.draw_line((0, 0, 0), (100, 0, 0))

# 绘制圆
cad.draw_circle((50, 50, 0), 25)

# 绘制圆弧
cad.draw_arc((50, 50, 0), 25, 0, 180)
```

### 3. 添加文字和标注

```python
# 添加文字
cad.add_text("Hello", (10, 10, 0), 5)

# 添加对齐标注
cad.add_dimension_aligned(
    (0, 0, 0),    # 延伸线1
    (100, 0, 0),  # 延伸线2
    (50, -10, 0)  # 标注线位置
)
```

### 4. 图层管理

```python
# 创建图层
cad.create_layer("新图层", 1)  # 颜色1=红色

# 设置当前图层
cad.set_active_layer("新图层")
```

### 5. 获取信息

```python
# 获取图纸信息
info = cad.get_drawing_info()

# 获取所有图层
layers = cad.get_all_layers()

# 统计实体
stats = cad.print_entity_statistics()
```

## 🔧 调试技巧

### 1. 查看错误信息

所有示例都包含详细的错误处理和日志输出。

### 2. 使用 IPython

```bash
ipython
```

然后逐行执行代码，观察结果：

```python
from autocad_controller import AutoCADController
cad = AutoCADController()
cad.connect()
# ... 继续实验
```

### 3. 检查 AutoCAD 命令行

在 AutoCAD 中按 `F2` 查看命令历史，了解执行了什么操作。

## 📝 修改和扩展

所有示例代码都可以自由修改和扩展：

1. **修改参数** - 改变坐标、颜色、大小等
2. **组合功能** - 结合多个示例创建新功能
3. **添加功能** - 基于示例添加新的绘图功能

## 🎓 进一步学习

完成这些示例后，你可以：

1. 查看 `autocad_controller.py` 了解完整 API
2. 阅读根目录的 `README.md` 了解项目全貌
3. 使用最新的导出和复刻功能处理实际图纸

## ⚠️ 注意事项

- 运行示例前确保 AutoCAD 已打开
- 建议在空白图纸上测试
- 某些示例可能需要特定的 AutoCAD 版本

## 🤝 贡献

如果你创建了有用的示例，欢迎添加到这个文件夹！

---

**返回项目根目录：** `cd ..`

**查看主文档：** 阅读根目录的 `README.md`

