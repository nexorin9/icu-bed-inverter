# ICU床位需求约束反演优化器 - 安装指南

## 环境要求

- **Python 版本**：3.9 或更高（推荐 3.11）
- **操作系统**：Windows / macOS / Linux
- **依赖**：OR-Tools、pandas、openpyxl 等（详见 requirements.txt）

## 安装方式

### 方式一：pip 安装（推荐）

```bash
# 克隆项目
git clone <repository-url>
cd icu-bed-inverter

# 安装依赖
pip install -r requirements.txt
```

### 方式二：开发模式安装

```bash
# 克隆项目
git clone <repository-url>
cd icu-bed-inverter

# 安装依赖（可编辑模式）
pip install -e .

# 或使用 setup.py
python setup.py develop
```

### 方式三：Docker 安装

```bash
# 构建镜像
docker build -t icu-bed-inverter .

# 运行容器
docker run -v $(pwd)/data:/app/data icu-bed-inverter \
  --data /app/data/icu_admissions_2024.csv \
  --scenario normal
```

使用 docker-compose（推荐）：

```bash
# 启动服务
docker-compose up -d

# 进入容器
docker-compose exec icu-bed-inverter bash
```

## 依赖说明

### 核心依赖

| 依赖 | 版本 | 说明 |
|------|------|------|
| ortools | >= 9.4 | Google OR-Tools CP-SAT 求解器 |
| pulp | >= 2.7 | PuLP 线性规划库（备用求解器） |
| pandas | >= 1.5 | 数据处理 |
| numpy | >= 1.23 | 数值计算 |

### 可选依赖

| 依赖 | 版本 | 说明 |
|------|------|------|
| openpyxl | >= 3.0 | Excel 文件支持 |
| jinja2 | >= 3.1 | HTML 报告模板引擎 |
| matplotlib | >= 3.5 | 备用可视化 |
| weasyprint | >= 59 | PDF 导出支持 |
| fastapi | >= 0.100 | Web API 服务 |

### 开发依赖

| 依赖 | 版本 | 说明 |
|------|------|------|
| pytest | >= 7.0 | 测试框架 |
| pytest-cov | >= 4.0 | 代码覆盖率 |
| ruff | >= 0.1 | 代码检查 |
| mypy | >= 1.0 | 类型检查 |
| black | >= 23.0 | 代码格式化 |

## 验证安装

安装完成后，运行以下命令验证：

```bash
# 查看版本
python -m icu-bed-inverter --version

# 运行测试
pytest tests/ -v

# 快速分析示例数据
python -m icu-bed-inverter \
  --data data/icu_admissions_2024.csv \
  --scenario normal
```

## 常见问题

### Q1: OR-Tools 安装失败

**问题**：在 Windows 上安装 ortools 失败

**解决方案**：
```bash
# 使用预编译 wheel
pip install ortools --prefer-binary

# 或从 conda-forge 安装
conda install -c conda-forge ortools
```

### Q2: PuLP 求解器警告

**问题**：PuLP 显示 "CBC solver not available"

**解决方案**：
```bash
# 安装 CBC 求解器
# Windows: 通过 conda
conda install -c conda-forge coincbc

# macOS: 通过 brew
brew install coin-or-cbc

# Linux: 通过 apt
sudo apt-get install coinor-cbc
```

### Q3: 中文显示异常

**问题**：终端或 HTML 报告中中文显示为方块

**解决方案**：
- 确保系统安装了中文字体（如 WenQuanYi、Source Han Sans）
- HTML 报告使用 web-safe 字体自动降级

### Q4: Excel 文件读取失败

**问题**：读取 .xlsx 文件报错

**解决方案**：
```bash
pip install openpyxl>=3.0
```

### Q5: Docker 内存不足

**问题**：CP-SAT 求解器在大规模数据上内存不足

**解决方案**：
```bash
# 增加 Docker 内存限制至 4GB 或更高
docker run --memory=4g -v $(pwd)/data:/app/data icu-bed-inverter ...
```

## 目录结构

安装后，项目目录结构如下：

```
icu-bed-inverter/
├── .gitignore
├── README.md
├── requirements.txt
├── setup.py
├── pyproject.toml          # 可选（现代 Python 项目）
├── buymeacoffee.png
├── __init__.py
├── __main__.py
├── data/                    # 示例数据目录
│   ├── icu_admissions_2024.csv
│   ├── icu_admissions_2024.xlsx
│   └── icu_admissions_2024.json
├── src/                     # 源代码目录
│   ├── __init__.py
│   ├── data_loader.py
│   ├── stats.py
│   ├── constraint_model.py
│   ├── solver.py
│   └── ...
├── templates/               # HTML 报告模板
│   └── report.html
├── tests/                   # 测试目录
│   ├── conftest.py
│   ├── test_*.py
│   └── ...
├── docs/                    # 文档目录
│   ├── ARCHITECTURE.md
│   ├── ALGORITHM.md
│   └── INSTALLATION.md
├── benchmark/               # 基准测试
├── api/                     # Web API（可选）
├── config/                  # 配置文件
│   └── default.yaml
└── output/                  # 输出目录（运行时生成）
```

## 卸载

```bash
pip uninstall icu-bed-inverter
```

## 后续步骤

安装完成后，建议：

1. 阅读 [README.md](../README.md) 了解快速开始
2. 查看 [ARCHITECTURE.md](ARCHITECTURE.md) 了解系统架构
3. 查看 [ALGORITHM.md](ALGORITHM.md) 了解算法原理
4. 运行示例数据分析
