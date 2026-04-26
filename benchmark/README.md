# ICU床位优化器 - 基准测试模块

本目录包含 ICU 床位需求约束反演优化器的性能基准测试模块。

## 目录结构

```
benchmark/
├── README.md           # 本文件
├── run_benchmark.py    # 基准测试运行脚本
└── .gitkeep            # 保持目录结构
```

## 功能特性

### 1. 求解器缓存机制

`SolverCache` 类提供基于场景参数的 LRU 缓存：

- **缓存键生成**：基于场景参数（周转率、住院日约束、利用率等）生成 MD5 哈希
- **LRU 淘汰策略**：缓存满时自动淘汰最久未使用的条目
- **命中率统计**：跟踪缓存命中/未命中次数

### 2. 模型简化优化

`ModelSimplifier` 类提供模型优化功能：

- 移除冗余约束
- 优化变量域
- 约束传播优化（预留扩展）

### 3. 基准测试运行器

`BenchmarkRunner` 类执行标准化性能测试：

- 多规模测试：100、500、1000 条记录
- 多场景测试：normal、high、emergency、relaxed
- 统计指标：平均时间、最小时间、最大时间、标准差
- 缓存效果评估

## 使用方法

### 命令行运行

```bash
# 运行完整基准测试
python -m benchmark.run_benchmark

# 指定场景
python -m benchmark.run_benchmark --scenarios normal high

# 指定数据规模
python -m benchmark.run_benchmark --records 100 500 1000 2000

# 指定运行次数
python -m benchmark.run_benchmark --runs 5

# 禁用缓存
python -m benchmark.run_benchmark --no-cache

# 比较缓存性能
python -m benchmark.run_benchmark --compare-cache

# 指定输出文件
python -m benchmark.run_benchmark --output benchmark/results.json
```

### Python API 使用

```python
from src.benchmark import BenchmarkRunner, run_full_benchmark
from src.scenario_generator import ScenarioGenerator

# 创建场景
generator = ScenarioGenerator()
scenario = generator.get_scenario('normal')

# 创建运行器
runner = BenchmarkRunner(cache_enabled=True, max_cache_size=100)

# 运行基准测试
results = runner.run_benchmark(
    scenario=scenario,
    num_records_list=[100, 500, 1000],
    num_runs=3,
    timeout_seconds=60,
)

# 保存结果
runner.save_results('benchmark/results.json')

# 比较缓存效果
comparison = runner.compare_cached_vs_uncached(
    scenario=scenario,
    num_records=1000,
    num_runs=5,
)
print(f"加速比: {comparison['speedup_ratio']:.2f}x")
```

## 输出格式

基准测试结果保存为 JSON 格式：

```json
{
  "metadata": {
    "timestamp": "2026-04-19T14:00:00",
    "scenarios": ["normal", "high", "emergency"],
    "records": [100, 500, 1000],
    "runs": 3,
    "timeout": 60,
    "cache_enabled": true,
    "cache_size": 100
  },
  "results": [
    {
      "scenario": "normal",
      "num_records": 100,
      "num_runs": 3,
      "mean_time": 0.0234,
      "min_time": 0.0210,
      "max_time": 0.0256,
      "std_time": 0.0019,
      "cache_hit_rate": 0.0,
      "model_build_time": 0.0056,
      "solve_times": [0.0234, 0.0210, 0.0256],
      "timestamp": "2026-04-19T14:00:00"
    }
  ]
}
```

## 性能指标说明

| 指标 | 说明 |
|------|------|
| mean_time | 平均求解时间（秒） |
| min_time | 最小求解时间 |
| max_time | 最大求解时间 |
| std_time | 求解时间标准差 |
| cache_hit_rate | 缓存命中率 |
| model_build_time | 模型构建时间 |

## 基准测试环境

建议的基准测试环境：

- CPU: 4 核以上
- 内存: 8GB 以上
- Python: 3.10+
- OR-Tools: 9.4+

## 扩展

如需添加新的基准测试场景或指标，可以修改：

- `src/benchmark.py`: 核心基准测试类
- `benchmark/run_benchmark.py`: 命令行接口