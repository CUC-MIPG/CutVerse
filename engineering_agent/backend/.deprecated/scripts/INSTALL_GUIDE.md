# 安装指南 / Installation Guide

## 问题：Conda 未安装

如果你看到错误：
```
'conda' is not recognized as an internal or external command
```

这意味着你的电脑上还没有安装 Conda。

---

## 解决方案 / Solutions

### 方案 1：安装 Anaconda（推荐新手）⭐

**下载地址**: https://www.anaconda.com/download

**特点**:
- ✅ 完整版，包含常用科学计算包
- ✅ 带图形界面，易于管理
- ✅ 安装包较大（~500MB）

**安装步骤**:
1. 下载 Anaconda 安装程序
2. 运行安装程序
3. **重要**: 安装时勾选 "Add Anaconda to PATH" 
4. 安装完成后**重启命令行**
5. 验证安装: 打开新的命令行窗口，输入 `conda --version`

---

### 方案 2：安装 Miniconda（推荐进阶用户）

**下载地址**: https://docs.conda.io/en/latest/miniconda.html

**特点**:
- ✅ 精简版，只包含核心功能
- ✅ 安装包小（~50MB）
- ✅ 速度快

**安装步骤**:
1. 下载 Miniconda 安装程序
2. 运行安装程序
3. **重要**: 安装时勾选 "Add Miniconda to PATH"
4. 安装完成后**重启命令行**
5. 验证安装: `conda --version`

---

### 方案 3：使用系统 Python（不需要 Conda）

如果你不想安装 Conda，可以直接使用系统 Python：

**步骤**:

1. **安装 Python**（如果还没有）
   - 下载: https://www.python.org/downloads/
   - 安装时勾选 "Add Python to PATH"

2. **安装依赖**
   ```bash
   pip install -r requirements.txt
   ```

3. **运行程序**
   ```bash
   python examples.py
   ```

---

## 快速诊断工具

运行环境检查工具：
```bash
双击运行: check_environment.bat
```

这个工具会自动检查：
- ✅ Conda 是否安装
- ✅ Python 是否安装
- ✅ 环境是否创建
- ✅ 依赖包是否安装

并给出具体的修复建议。

---

## 完整安装流程

### 使用 Conda（推荐）

```bash
# 1. 安装 Anaconda 或 Miniconda
#    下载: https://www.anaconda.com/download

# 2. 重启命令行

# 3. 验证 Conda 安装
conda --version

# 4. 创建环境（自动化）
双击运行: setup_conda.bat

# 5. 使用
双击运行: run_examples.bat
```

### 使用系统 Python

```bash
# 1. 安装 Python
#    下载: https://www.python.org/downloads/

# 2. 安装依赖
pip install -r requirements.txt

# 3. 运行
python examples.py
```

---

## 常见问题

### Q1: 安装 Conda 后还是提示找不到？
**A**: 需要重启命令行窗口（或重启电脑），让 PATH 环境变量生效。

### Q2: 安装时没有勾选 "Add to PATH" 怎么办？
**A**: 两种方法：
1. 重新安装并勾选该选项
2. 手动添加到 PATH（高级操作）

### Q3: 我应该选择 Anaconda 还是 Miniconda？
**A**: 
- 新手/硬盘空间充足：选 Anaconda
- 进阶用户/需要精简：选 Miniconda
- 不想用 Conda：直接用 Python

### Q4: Conda 和 Python 有什么区别？
**A**:
- **Python**: 编程语言本身
- **Conda**: 环境和包管理工具（可以管理多个 Python 版本）

### Q5: 我已经有 Python 了，还需要 Conda 吗？
**A**: 不是必须的。如果你只做这一个项目，直接用 Python + pip 就够了。
Conda 的优势是可以创建隔离的环境，避免不同项目的依赖冲突。

---

## 验证安装

安装完成后，运行以下命令验证：

```bash
# 检查 Conda（如果使用 Conda）
conda --version

# 检查 Python
python --version

# 检查 pip
pip --version

# 检查 pywin32
python -c "import win32com.client; print('OK')"
```

如果所有命令都能正常执行，说明安装成功！

---

## 获取帮助

如果遇到问题，可以：

1. 运行诊断工具: `check_environment.bat`
2. 查看详细文档: `README.md`
3. 查看 Conda 指南: `conda_quickstart.md`

---

## 下载链接汇总

| 软件 | 下载地址 | 推荐 |
|------|----------|------|
| Anaconda | https://www.anaconda.com/download | ⭐ 新手 |
| Miniconda | https://docs.conda.io/en/latest/miniconda.html | ⭐ 进阶 |
| Python | https://www.python.org/downloads/ | 不用 Conda |

---

**提示**: 安装任何软件后，记得重启命令行窗口！

