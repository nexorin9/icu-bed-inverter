# ICU床位需求约束反演优化器 - 算法说明

## 核心问题建模

### 约束反演问题定义

**正向问题**（给定床位数，求解周转率）：
已知 ICU 床位数 B、平均住院日 L，计算月度出院人数 N 和周转率 T。

**反向问题**（给定目标周转率，反推床位数）：
已知目标周转率 T，求满足约束的最小床位数 B。

本项目解决**反向问题**。

### 数学模型

**决策变量**：
- $B$：ICU 床位数（整数）
- $L_{avg}$：平均住院日（天，整数）
- $L_{max}$：最大住院日（天，整数）
- $U$：床位利用率（百分比，整数）

**约束条件**：

1. **平均住院日约束**：
   $$L_{avg} \leq L_{avg}^{max}$$

2. **床位利用率上限约束**：
   $$U \leq U^{max} \times 100$$

3. **周转率约束**：
   周转率定义：$T = \frac{月出院人数}{平均占用床位数}$
   $$\text{月出院人数} = \frac{B \times U \times 30}{L_{avg}}$$
   转换为约束：
   $$L_{avg} \leq \frac{30}{T_{target}}$$

4. **住院日一致性约束**：
   $$L_{avg} \leq L_{max}$$

5. **急诊入口容量约束**（可选）：
   $$B \geq E_{capacity}$$

6. **护理人员配比约束**（可选）：
   $$N_{nurses} = B \times R_{nurse\_to\_patient}$$

**目标函数**：
- 主要目标：$\min B$（最小化床位数）
- 次要目标：$\min L_{avg}$（最小化平均住院日）

### 约束反演公式推导

从周转率约束反推住院日上限：

$$T = \frac{N}{B \times U} = \frac{N \times L_{avg}}{B \times L_{avg} \times U} = \frac{N \times L_{avg}}{B \times 30}$$

整理得：
$$L_{avg} = \frac{T \times B \times 30}{N}$$

当给定目标周转率 $T_{target}$ 和月出院人数 $N$ 时：

$$L_{avg}^{max} = \frac{30}{T_{target}}$$

这是约束模型中 **周转率约束** 的核心公式。

## CP-SAT 求解算法

### OR-Tools CP-SAT 简介

CP-SAT 是 Google OR-Tools 中的约束规划求解器，结合了 SAT 求解器和 CP（约束规划）技术，在组合优化问题上性能优异。

### 模型构建流程

```
1. 创建 CpModel 实例
   │
   ▼
2. 定义决策变量（整数域）
   │  num_beds ∈ [5, 200]
   │  avg_los ∈ [1, 30]
   │  max_los ∈ [1, 30]
   │  utilization ∈ [0, 100]
   │
   ▼
3. 添加约束条件
   │  - 平均住院日约束
   │  - 利用率上限约束
   │  - 周转率约束
   │  - 一致性约束
   │
   ▼
4. 设置目标函数
   │  minimize(num_beds)
   │
   ▼
5. 调用 CpSolver 求解
```

### 状态映射

| CpSolverStatus | 含义 | 映射状态 |
|---------------|------|---------|
| OPTIMAL | 全局最优解 | OPTIMAL |
| FEASIBLE | 可行解 | FEASIBLE |
| INFEASIBLE | 无可行解 | INFEASIBLE |
| MODEL_INVALID | 模型无效 | UNKNOWN |
| UNKNOWN | 未知状态 | UNKNOWN |

## 灵敏度分析算法

### 床位步进分析

逐步增加床位数（10-200，步长+5），对每个床位数求解：

```
for B in range(10, 201, 5):
    固定 B，求解最小 avg_los
    记录可行性和利用率
```

### 临界点识别

从灵敏度数据中识别利用率改善最大的点：

```
找到第一个可行床位数 B_min
计算相邻床位间的利用率差值 ΔU
识别 max(ΔU) 对应的床位数为临界点
```

**临界点特征**：床位小幅增加（+5）导致利用率大幅下降（>10%）

### 约束边际值计算

每增加一张床位，约束松绑的程度：

$$\text{marginal}(B) = U(B - 1) - U(B)$$

其中 $U(B)$ 是床位数为 $B$ 时的利用率。

## 帕累托前沿分析

### 多目标优化问题

在**床位数最小化**和**周转率最大化**之间寻找平衡点集。

### 扫描算法

对目标周转率从低到高扫描：

```
T_values = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0]

for T in T_values:
    构造约束: avg_los <= 30/T
    求解最小床位数 B
    帕累托点: (B, T)
```

## PuLP 降级求解

当 CP-SAT 不可用或求解失败时，使用 PuLP 线性规划作为备用：

```
LP 变量:
    B ∈ [5, 200]（整数）
    L ∈ [1, 30]（整数）

目标函数: minimize(B)

约束:
    L <= L_max
    B >= E_capacity
```

**注意**：PuLP 使用 LP Relaxation，可能产生近似解。

## 多院区模型

### 各院区独立决策变量

$$B_i, L_i, U_i \quad \forall i \in \text{campuses}$$

### 院区间流转约束

$$\text{transfer}_{i,j} \leq B_i \times R_{max} \quad \forall i,j$$

### 总床位数约束（可选）

$$\sum_i B_i \leq B_{total}$$

### 多院区目标函数

- **最小化总床位**：$\min \sum_i B_i$
- **均匀分布惩罚**：$\min \sum_i (B_i - \bar{B})^2$

## 性能优化策略

### 1. LRU 缓存

相同场景参数的求解结果缓存，避免重复计算：

```
cache = LRUCache(maxsize=128)

def solve(scenario):
    key = hash(scenario)
    if key in cache:
        return cache[key]
    result = cp_solver.solve(model)
    cache[key] = result
    return result
```

### 2. 模型简化

去除冗余约束，减少搜索空间：

```
简化规则:
1. 如果 avg_los_constraint > los_upper_bound，删除该约束
2. 合并同类约束
3. 预处理常数表达式
```

### 3. 超时控制

- 标准求解：60 秒
- 灵敏度分析单步：10 秒
- 帕累托分析单步：15 秒

## 求解失败处理

### 无可行解诊断

1. **约束过于严格**：
   - 周转率目标过高
   - 住院日上限过短
   - 利用率上限过低

2. **数据异常**：
   - 历史数据中极端长住院日患者
   - 月均出院人数与床位数不匹配

### 降级建议生成

```python
if avg_los_constraint < 5.0:
    suggestions.append("放宽住院日上限至5-7天")
if target_turnover > 3.5:
    suggestions.append("降低目标周转率至3.0-3.5")
if max_utilization < 0.80:
    suggestions.append("提高利用率上限至80-85%")
```

## 算法复杂度

| 操作 | 时间复杂度 | 空间复杂度 |
|------|----------|----------|
| 单次 CP-SAT 求解 | $O(2^n)$ 最坏，实践中 $O(10^3-10^5)$ | $O(n)$ |
| 灵敏度分析（N=39步） | $O(N \times T_{solve})$ | $O(N)$ |
| 帕累托分析（N=8点） | $O(N \times T_{solve})$ | $O(N)$ |
| 数据加载（CSV/Excel） | $O(m)$ | $O(m)$ |

其中 $n$ 为约束变量数，$m$ 为记录数，$T_{solve}$ 为单次求解时间。

## 参考资料

- [OR-Tools CP-SAT 文档](https://developers.google.com/optimization/cp/cp_solver)
- [Google OR-Tools GitHub](https://github.com/google/or-tools)
- [PuLP 线性规划库](https://coin-or.github.io/pulp/)
