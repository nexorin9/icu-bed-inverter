# ICU床位需求约束反演优化器

[![Python版本](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![许可证](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![测试状态](https://img.shields.io/badge/tests-170%20passed-brightgreen.svg)](tests/)
[![代码覆盖率](https://img.shields.io/badge/coverage-59%25-yellow.svg)](.coveragerc)

用 OR-Tools CP-SAT 约束求解器建模 ICU 床位周转问题，输入历史数据，输出「床位数-周转率」关系曲线和临界点，回答「要达到 X 周转率至少需要几张 ICU 床」的战略问题。

## 核心功能

- **约束反演建模**：基于 OR-Tools CP-SAT，输入历史 ICU 入出科数据，反演满足目标周转率的最小床位配置
- **多场景分析**：支持正常/高负荷/应急三种预设场景，自定义参数灵活配置
- **帕累托前沿分析**：展示床位数与周转率之间的 trade-off 关系
- **灵敏度分析**：逐步增加床位数求最优解，识别关键临界点
- **可视化输出**：HTML 交互式报告 + ECharts 曲线图 + CSV 清单
- **CLI 交互工具**：支持命令行参数和交互式引导两种使用模式

## 技术栈

- **Python 3.11+**：主要开发语言
- **OR-Tools (Google)**：CP-SAT 约束求解器
- **PuLP**：线性规划备用求解器
- **Pandas**：数据处理与分析
- **ECharts**：可视化图表（Python 封装）
- **Jinja2**：HTML 报告模板引擎
- **Matplotlib**：备用可视化

## 目录结构

```
icu-bed-inverter/
├── .gitignore
├── README.md
├── requirements.txt
├── setup.py                        # 包安装配置
├── buymeacoffee.png
├── __init__.py                     # 包初始化
├── __main__.py                     # 支持 python -m icu-bed-inverter 调用
├── data/
│   ├── README.md
│   ├── icu_admissions_2024.csv      # 示例数据（CSV格式）
│   ├── icu_admissions_2024.xlsx     # 示例数据（Excel格式）
│   ├── icu_admissions_2024.json     # 示例数据（JSON格式）
│   └── data_stats.json              # 数据统计摘要
├── src/
│   ├── __init__.py
│   ├── data_loader.py               # 多格式数据加载器（CSV/Excel/JSON）
│   ├── synthetic_data.py            # 合成数据生成器
│   ├── stats.py                     # 床位周转率统计模块
│   ├── constraint_model.py          # OR-Tools CP-SAT 约束建模引擎
│   ├── scenario_generator.py         # 参数化场景生成器（4种预设场景 + 自定义）
│   ├── solver.py                    # 求解器封装（CP-SAT + PuLP降级）
│   ├── result_processor.py           # 结果后处理器（指标提取、临界点识别）
│   ├── visualizer.py                # ECharts 可视化模块（4种图表类型）
│   ├── html_report.py               # HTML 报告生成器（Jinja2模板）
│   ├── csv_exporter.py              # CSV 导出器（4类清单）
│   ├── cli.py                       # CLI 主程序（完整参数解析）
│   ├── terminal_output.py           # 终端彩色输出（ANSI支持）
│   └── main.py                      # 包入口（python -m 调用）
├── templates/
│   └── report.html                  # HTML 报告 Jinja2 模板
├── tests/
│   ├── __init__.py
│   ├── conftest.py                  # pytest 共享 fixtures
│   ├── test_data_loader.py
│   ├── test_stats.py
│   ├── test_constraint_model.py
│   ├── test_solver.py
│   ├── test_result_processor.py
│   └── test_integration.py          # 完整流程集成测试
├── pytest.ini                       # pytest 配置
├── .coveragerc                      # 代码覆盖率配置
└── output/                          # 分析结果输出目录（运行时生成）
```

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 准备数据

将 ICU 入出科数据放入 `data/` 目录，支持 CSV/Excel/JSON 三种格式。参考 `data/README.md` 了解数据格式要求。

### 运行分析

**命令行模式：**

```bash
python -m icu-bed-inverter --data data/icu_admissions_2024.csv --scenario normal
```

**交互式模式：**

```bash
python -m icu-bed-inverter
```

### 完整 CLI 参数说明

| 参数 | 简写 | 说明 | 默认值 |
|------|------|------|--------|
| `--data` | `-d` | ICU 入出科数据文件路径（必填，支持 CSV/Excel/JSON） | - |
| `--scenario` | `-s` | 分析场景：`normal`/`high`/`emergency`/`relaxed`/`custom` | `normal` |
| `--beds` | `-b` | ICU 总床位数 | `30` |
| `--target-turnover` | `-t` | 目标周转率（出院人数/平均占用床位） | 场景预设 |
| `--avg-los` | - | 平均住院日上限约束（天） | 场景预设 |
| `--max-los` | - | 最大住院日上限约束（天） | 场景预设 |
| `--max-utilization` | `-u` | 床位利用率上限（0-1，如 0.85 表示 85%） | 场景预设 |
| `--emergency-capacity` | `-e` | 急诊入口容量（人/天） | - |
| `--nurse-ratio` | `-n` | 护患比（如 0.4 表示每 10 张床需 4 名护士） | - |
| `--format` | `-f` | 输出格式：`html`/`csv`/`both` | `html` |
| `--output` | `-o` | 输出目录路径 | `output` |
| `--timeout` | - | 求解器超时时间（秒） | `60` |
| `--beds-range` | - | 床位搜索范围（最小 最大） | `5 200` |
| `--solve-mode` | `-m` | 求解模式：`standard`/`sensitivity`/`pareto` | `standard` |
| `--no-pulp-fallback` | - | 禁用 PuLP 备用求解器 | `False` |
| `--quiet` | `-q` | 静默模式，减少输出 | `False` |
| `--version` | `-v` | 显示版本信息 | - |

**求解模式说明：**
- `standard`：标准模式，求解满足约束的最小床位数
- `sensitivity`：灵敏度分析模式，逐步增加床位数求最优解，识别临界点
- `pareto`：帕累托前沿分析，展示床位数与周转率的 trade-off 关系

### 交互模式使用说明

无参数启动时自动进入交互式引导模式，按以下步骤操作：

```
$ python -m icu-bed-inverter

============================================================
  ICU床位需求约束反演优化器
  OR-Tools CP-SAT 约束求解器
============================================================

[1/4] 配置数据源
----------------------------------------
请提供 ICU 入出科数据文件路径
  支持格式: CSV (.csv), Excel (.xlsx), JSON (.json)
  按 Enter 使用示例数据: data/icu_admissions_2024.csv

数据文件路径:                              # 输入路径或直接回车用示例数据

[2/4] 选择分析场景
----------------------------------------
请选择分析场景:
  [1] normal    - 标准运营场景（周转率≥2.5，住院日≤7天）
  [2] high      - 高负荷场景（周转率≥3.0，住院日≤5天）
  [3] emergency - 应急场景（周转率≥3.5，住院日≤4天）
  [4] relaxed   - 宽松场景（周转率≥2.0，住院日≤10天）
  [5] custom    - 自定义参数
请输入选项 [1-5，默认1]:                   # 选择 1-5

[3/4] 设置目标参数
----------------------------------------
  （custom 场景下会提示输入目标周转率、最大住院日、床位利用率上限）

[4/4] 配置输出
----------------------------------------
请选择输出格式:
  [1] html - 交互式HTML分析报告（推荐）
  [2] csv  - CSV清单导出
  [3] both - 同时生成HTML报告和CSV清单
输出目录 [默认: output]:                   # 输入目录或回车用默认
```

确认后执行分析，结果即时在终端展示，并保存到指定输出目录。

### 输出说明

**HTML 报告（`output/icu_report_{scenario}_{timestamp}.html`）**：
- 报告头部：项目名称、数据时间范围、分析场景
- 关键发现摘要：最低所需床位、推荐床位数、周转率目标
- 床位-周转率曲线图：ECharts 交互式图表，支持缩放和导出
- 历史趋势图：床位利用率时序图、平均住院日分布直方图、入出科人数对比图、季节性波动雷达图
- 各场景对比表格：正常/高负荷/应急场景的关键指标对照
- 建议区块：整改建议、下一步行动

**CSV 清单（`output/` 目录）**：
- `statistics_summary_{timestamp}.csv`：历史统计摘要（入出科总人数、平均住院日、床位利用率、周转率）
- `scenario_{scenario}_{timestamp}.csv`：场景分析结果（含求解状态、最小床位、推荐床位、约束满足情况）
- `recommendation_{scenario}_{timestamp}.csv`：推荐方案（含指标、假设条件、潜在风险）

**终端输出**：
- 分析进度（5 步流程：[1/5] 加载数据 → [2/5] 初始化引擎 → [3/5] 执行求解 → [4/5] 生成输出 → [5/5] 完成）
- 彩色高亮关键指标
- 警告信息（数据异常、约束冲突、无解建议）

## 场景说明

| 场景 | 周转率目标 | 住院日上限 | 床位利用率上限 |
|------|-----------|-----------|---------------|
| 正常 | ≥2.5 | ≤7天 | ≤85% |
| 高负荷 | ≥3.0 | ≤5天 | ≤90% |
| 应急 | ≥3.5 | ≤4天 | ≤95% |
| 宽松 | ≥2.0 | ≤10天 | ≤75% |

## 适用对象

- 医院管理者：战略规划床位配置
- ICU 主任：优化周转率与服务质量
- 信息科：数据驱动决策支持
- 医保办：成本控制与资源配置

## 文档

详细技术文档位于 `docs/` 目录：

- [架构设计](docs/ARCHITECTURE.md) - 系统架构、核心模块、数据流设计
- [算法说明](docs/ALGORITHM.md) - 数学模型、CP-SAT求解算法、灵敏度分析
- [安装指南](docs/INSTALLATION.md) - 环境配置、依赖安装、常见问题

贡献指南见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 常见问题 FAQ

**Q1: 求解器显示 UNBOUNDED 或无解怎么办？**
A1: 这是由于约束条件过于严格（如周转率目标过高 + 住院日限制过短）。建议：
- 降低目标周转率（如从 3.5 降至 3.0）
- 放宽住院日上限（如从 4 天增至 7 天）
- 使用 `python -m icu-bed-inverter --scenario relaxed` 先验证基础模型
- 检查历史数据是否有过多极端值（异常长住院日患者）

**Q2: 数据文件有哪些格式要求？**
A2: 支持 CSV/Excel/JSON 三种格式，必需字段：
- `patient_id`：患者唯一标识
- `admission_time`：入科时间（格式：`YYYY-MM-DD HH:MM:SS`）
- `discharge_time`：出科时间（格式同上，须晚于入科时间）
可选字段：`bed_id`（床位号）、`department`（科室）、`discharge_destination`（出科去向）

**Q3: 如何解读帕累托前沿图？**
A3: 帕累托前沿展示了床位数与周转率之间的最优 trade-off 关系：
- 曲线上方（更多床位 + 更高周转率）：当前模型无法同时达到
- 曲线上的点：给定床位数的理论最优周转率
- 临界点（曲线拐弯处）：床位小幅增加可带来周转率大幅提升，是最优投资节点

**Q4: 灵敏度分析与帕累托分析有什么区别？**
A4:
- 灵敏度分析：从当前床位配置出发，逐步增加床位，观察各约束的边际值变化，识别瓶颈约束
- 帕累托分析：固定目标函数，在多个目标（床位数最小化 vs 周转率最大化）之间寻找最优平衡点集

**Q5: PuLP 备用求解器是什么？为什么需要它？**
A5: PuLP 是纯 Python 实现的线性规划库。当 OR-Tools CP-SAT 在极端参数下无法找到可行解时，PuLP 可通过 LP Relaxation 提供近似参考解或降级建议，提升整体鲁棒性。

**Q6: Docker 部署如何使用？**
A6: （Dockerfile 已在规划中，届时可使用以下命令）
```bash
docker build -t icu-bed-inverter .
docker run -v $(pwd)/data:/app/data icu-bed-inverter --data /app/data/icu_admissions_2024.csv --scenario normal
```

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
