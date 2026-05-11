# Conda 环境快速配置指南

## 📦 方式1：一键配置（推荐）

### 步骤1：创建 Conda 环境
双击运行 **`setup_conda.bat`**

这将自动：
- 创建名为 `autocad_env` 的 conda 环境
- 使用 Python 3.10
- 安装所有依赖包（pywin32）

### 步骤2：使用
直接双击运行 **`run_examples.bat`** 即可

---

## 🔧 方式2：手动配置

### 创建环境
```bash
conda create -n autocad_env python=3.10 -y
```

### 激活环境
```bash
conda activate autocad_env
```

### 安装依赖
```bash
pip install -r requirements.txt
```

### 运行程序
```bash
python examples.py
```

---

## 📋 环境信息

- **环境名称**: `autocad_env`
- **Python 版本**: 3.10
- **依赖包**: pywin32

---

## 🛠️ 常用命令

### 激活环境
```bash
conda activate autocad_env
```

### 退出环境
```bash
conda deactivate
```

### 查看所有环境
```bash
conda env list
```

### 删除环境
```bash
conda remove -n autocad_env --all
```

### 查看已安装的包
```bash
conda list
# 或
pip list
```

---

## 🚀 快捷方式

| 操作 | 脚本 | 说明 |
|------|------|------|
| 创建环境 | `setup_conda.bat` | 首次使用，创建并配置环境 |
| 激活环境 | `activate_env.bat` | 打开一个已激活环境的命令行 |
| 运行示例 | `run_examples.bat` | 自动激活环境并运行示例 |
| 通用安装 | `install.bat` | 选择 Conda 或系统 Python |

---

## ❓ 常见问题

### Q: 提示 "conda 不是内部或外部命令"？
**A**: 需要先安装 Anaconda 或 Miniconda
- Anaconda: https://www.anaconda.com/download
- Miniconda: https://docs.conda.io/en/latest/miniconda.html

### Q: 如何验证环境是否创建成功？
**A**: 运行以下命令：
```bash
conda env list
```
应该能看到 `autocad_env` 在列表中。

### Q: 可以使用其他 Python 版本吗？
**A**: 可以，修改 `setup_conda.bat` 中的版本号：
```bash
conda create -n autocad_env python=3.9 -y
```

### Q: 环境创建失败怎么办？
**A**: 
1. 确保 Conda 已正确安装
2. 尝试更新 Conda: `conda update conda`
3. 检查网络连接
4. 更换镜像源（如果在国内）

---

## 🌏 配置国内镜像源（可选）

如果下载速度慢，可以配置清华镜像源：

```bash
conda config --add channels https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/free/
conda config --add channels https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/main/
conda config --set show_channel_urls yes
```

---

## ✅ 推荐工作流程

1. **首次使用**：
   - 双击 `setup_conda.bat` 创建环境

2. **日常开发**：
   - 方式A: 直接双击 `run_examples.bat`
   - 方式B: 双击 `activate_env.bat` 打开命令行

3. **自定义开发**：
   ```bash
   conda activate autocad_env
   python your_script.py
   ```

---

**提示**: 所有批处理文件都会自动尝试激活 conda 环境，无需手动操作！

