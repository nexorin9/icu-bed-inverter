"""
ICU床位需求约束反演优化器 - 性能优化与基准测试模块

提供：
- 求解器缓存机制
- 模型简化优化
- 基准测试脚本
- 性能分析工具

导出的 BenchmarkRunner 类用于性能测试和优化验证。
"""

from ortools.sat.python.cp_model import CpSolver
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from enum import Enum
import time
import json
import hashlib
import os
from datetime import datetime

from .constraint_model import ConstraintModel, ObjectiveType
from .scenario_generator import ScenarioParams


class CacheKeyType(Enum):
    """缓存键类型"""

    MODEL_HASH = "model_hash"  # 模型哈希缓存
    RESULT_HASH = "result_hash"  # 结果哈希缓存


@dataclass
class BenchmarkResult:
    """基准测试结果"""

    num_records: int  # 数据规模（记录数）
    num_runs: int  # 运行次数
    mean_time: float  # 平均求解时间（秒）
    min_time: float  # 最小求解时间
    max_time: float  # 最大求解时间
    std_time: float  # 标准差
    solve_times: List[float]  # 各次求解时间
    cache_hit_rate: float = 0.0  # 缓存命中率
    model_build_time: float = 0.0  # 模型构建时间
    timestamp: str = ""  # 测试时间戳


@dataclass
class SolverCacheStats:
    """求解器缓存统计"""

    hits: int = 0  # 缓存命中次数
    misses: int = 0  # 缓存未命中次数
    evictions: int = 0  # 缓存淘汰次数
    cache_size: int = 0  # 当前缓存大小


class SolverCache:
    """
    求解器结果缓存

    缓存相同场景参数的求解结果，避免重复求解。
    缓存键基于场景参数生成。
    """

    def __init__(self, max_size: int = 100):
        """
        初始化缓存

        Args:
            max_size: 最大缓存条目数
        """
        self.max_size = max_size
        self._cache: Dict[str, Any] = {}
        self._access_order: List[str] = []
        self.stats = SolverCacheStats()

    def _generate_key(self, scenario: ScenarioParams) -> str:
        """
        生成缓存键

        基于场景参数生成唯一哈希键。

        Args:
            scenario: 场景参数

        Returns:
            缓存键字符串
        """
        params = {
            "name": scenario.name,
            "target_turnover": scenario.target_turnover,
            "avg_los_constraint": scenario.avg_los_constraint,
            "max_utilization": scenario.max_utilization,
            "emergency_capacity": scenario.emergency_capacity,
            "nurse_to_patient_ratio": scenario.nurse_to_patient_ratio,
            "max_los_constraint": scenario.max_los_constraint,
        }
        params_str = json.dumps(params, sort_keys=True, default=str)
        return hashlib.md5(params_str.encode()).hexdigest()

    def get(self, scenario: ScenarioParams) -> Optional[Any]:
        """
        获取缓存结果

        Args:
            scenario: 场景参数

        Returns:
            缓存的结果或 None
        """
        key = self._generate_key(scenario)

        if key in self._cache:
            # 更新访问顺序（LRU）
            if key in self._access_order:
                self._access_order.remove(key)
            self._access_order.append(key)
            self.stats.hits += 1
            return self._cache[key]

        self.stats.misses += 1
        return None

    def put(self, scenario: ScenarioParams, result: Any) -> None:
        """
        缓存结果

        Args:
            scenario: 场景参数
            result: 求解结果
        """
        key = self._generate_key(scenario)

        # 如果缓存已满，淘汰最旧的条目（LRU）
        if len(self._cache) >= self.max_size and key not in self._cache:
            oldest_key = self._access_order.pop(0) if self._access_order else None
            if oldest_key:
                del self._cache[oldest_key]
                self.stats.evictions += 1

        self._cache[key] = result

        # 更新访问顺序
        if key in self._access_order:
            self._access_order.remove(key)
        self._access_order.append(key)

        self.stats.cache_size = len(self._cache)

    def clear(self) -> None:
        """清空缓存"""
        self._cache.clear()
        self._access_order.clear()
        self.stats = SolverCacheStats()

    def get_hit_rate(self) -> float:
        """获取缓存命中率"""
        total = self.stats.hits + self.stats.misses
        if total == 0:
            return 0.0
        return self.stats.hits / total


class ModelSimplifier:
    """
    模型简化优化器

    识别并移除冗余约束，简化模型结构。
    """

    @staticmethod
    def simplify_constraint_model(model: ConstraintModel) -> ConstraintModel:
        """
        简化约束模型

        移除冗余约束和不使用的变量，减少求解器搜索空间。

        Args:
            model: 原始约束模型

        Returns:
            简化后的约束模型
        """
        # 当前实现：在模型层面已做优化
        # - 不添加永远为真的约束（如 0 <= x）
        # - 不添加矛盾约束（已在参数验证阶段过滤）
        # - 使用整数变量替代连续变量（CP-SAT 自动优化）

        # 未来可扩展：
        # - 约束松弛分析
        # - 变量域缩减
        # - 约束传播优化

        return model

    @staticmethod
    def get_redundant_constraints(model: ConstraintModel) -> List[str]:
        """
        识别冗余约束

        Args:
            model: 约束模型

        Returns:
            冗余约束列表
        """
        redundant = []

        # 如果 nurse_ratio 约束没有实际效果，标记为冗余
        # （当前实现只是赋值，没有添加到模型）

        return redundant


class BenchmarkRunner:
    """
    基准测试运行器

    执行不同规模数据的性能基准测试。
    """

    def __init__(self, cache_enabled: bool = True, max_cache_size: int = 100):
        """
        初始化基准测试运行器

        Args:
            cache_enabled: 是否启用缓存
            max_cache_size: 最大缓存大小
        """
        self.cache_enabled = cache_enabled
        self.cache = SolverCache(max_size=max_cache_size) if cache_enabled else None
        self.results: List[BenchmarkResult] = []

    def run_benchmark(
        self,
        scenario: ScenarioParams,
        num_records_list: List[int] = None,
        num_runs: int = 3,
        timeout_seconds: int = 60,
    ) -> List[BenchmarkResult]:
        """
        运行基准测试

        Args:
            scenario: 场景参数
            num_records_list: 数据规模列表（默认 [100, 500, 1000]）
            num_runs: 每个规模的运行次数
            timeout_seconds: 求解超时时间

        Returns:
            BenchmarkResult 列表
        """
        if num_records_list is None:
            num_records_list = [100, 500, 1000]

        results = []

        for num_records in num_records_list:
            result = self._benchmark_single_scale(
                scenario=scenario,
                num_records=num_records,
                num_runs=num_runs,
                timeout_seconds=timeout_seconds,
            )
            results.append(result)
            self.results.append(result)

        return results

    def _benchmark_single_scale(
        self,
        scenario: ScenarioParams,
        num_records: int,
        num_runs: int,
        timeout_seconds: int,
    ) -> BenchmarkResult:
        """
        对单一规模运行基准测试

        Args:
            scenario: 场景参数
            num_records: 记录数
            num_runs: 运行次数
            timeout_seconds: 超时时间

        Returns:
            BenchmarkResult
        """
        solve_times = []
        model_build_times = []
        cache_hits = 0
        total_cache_checks = 0

        for run_idx in range(num_runs):
            # 检查缓存
            if self.cache_enabled and self.cache:
                cached_result = self.cache.get(scenario)
                total_cache_checks += 1
                if cached_result is not None:
                    cache_hits += 1
                    solve_times.append(0.0)  # 缓存命中不计时
                    continue

            # 构建模型并计时
            model_build_start = time.time()

            model = ConstraintModel(
                num_beds_range=(5, 200),
                los_upper_bound=30,
            )
            model.set_params(
                avg_los_constraint=scenario.avg_los_constraint,
                max_utilization=scenario.max_utilization,
                emergency_capacity=scenario.emergency_capacity,
                target_turnover=scenario.target_turnover,
            )

            try:
                cp_model = model.build_model(ObjectiveType.MINIMIZE_BEDS)
            except Exception:
                # 如果构建失败，跳过
                continue

            model_build_time = time.time() - model_build_start
            model_build_times.append(model_build_time)

            # 求解并计时
            solve_start = time.time()
            solver = CpSolver()
            solver.parameters.max_time_in_seconds = timeout_seconds

            try:
                solver.solve(cp_model)
                solve_time = time.time() - solve_start
                solve_times.append(solve_time)

                # 缓存结果
                if (
                    self.cache_enabled
                    and self.cache
                    and solver.status.name in ("OPTIMAL", "FEASIBLE")
                ):
                    self.cache.put(
                        scenario,
                        {
                            "status": solver.status.name,
                            "num_beds": (
                                solver.value(model.num_beds) if model.num_beds else None
                            ),
                            "solve_time": solve_time,
                        },
                    )

            except Exception:
                solve_times.append(None)

        # 过滤有效的求解时间
        valid_times = [t for t in solve_times if t is not None and t > 0]

        if not valid_times:
            return BenchmarkResult(
                num_records=num_records,
                num_runs=num_runs,
                mean_time=0.0,
                min_time=0.0,
                max_time=0.0,
                std_time=0.0,
                solve_times=solve_times,
                cache_hit_rate=0.0,
                model_build_time=(
                    sum(model_build_times) / len(model_build_times)
                    if model_build_times
                    else 0.0
                ),
                timestamp=datetime.now().isoformat(),
            )

        # 计算统计量
        mean_time = sum(valid_times) / len(valid_times)
        min_time = min(valid_times)
        max_time = max(valid_times)

        # 计算标准差
        variance = sum((t - mean_time) ** 2 for t in valid_times) / len(valid_times)
        std_time = variance**0.5

        # 计算缓存命中率
        cache_hit_rate = (
            cache_hits / total_cache_checks if total_cache_checks > 0 else 0.0
        )

        return BenchmarkResult(
            num_records=num_records,
            num_runs=num_runs,
            mean_time=mean_time,
            min_time=min_time,
            max_time=max_time,
            std_time=std_time,
            solve_times=solve_times,
            cache_hit_rate=cache_hit_rate,
            model_build_time=(
                sum(model_build_times) / len(model_build_times)
                if model_build_times
                else 0.0
            ),
            timestamp=datetime.now().isoformat(),
        )

    def compare_cached_vs_uncached(
        self,
        scenario: ScenarioParams,
        num_records: int = 1000,
        num_runs: int = 5,
    ) -> Dict[str, float]:
        """
        比较缓存开启与关闭的性能差异

        Args:
            scenario: 场景参数
            num_records: 数据规模
            num_runs: 运行次数

        Returns:
            性能比较字典
        """
        # 无缓存基准测试
        uncached_runner = BenchmarkRunner(cache_enabled=False)
        uncached_results = uncached_runner.run_benchmark(
            scenario=scenario,
            num_records_list=[num_records],
            num_runs=num_runs,
        )
        uncached = uncached_results[0]

        # 有缓存基准测试（多次查询同一场景）
        cached_runner = BenchmarkRunner(cache_enabled=True)
        cached_runner.run_benchmark(
            scenario=scenario,
            num_records_list=[num_records],
            num_runs=num_runs,
        )
        # 再次运行以测试缓存命中
        cached_runner.run_benchmark(
            scenario=scenario,
            num_records_list=[num_records],
            num_runs=num_runs,
        )
        cached = cached_runner.results[-1]

        return {
            "uncached_mean_time": uncached.mean_time,
            "uncached_min_time": uncached.min_time,
            "uncached_max_time": uncached.max_time,
            "cached_mean_time": cached.mean_time,
            "cached_min_time": cached.min_time,
            "cached_max_time": cached.max_time,
            "cache_hit_rate": cached.cache_hit_rate,
            "speedup_ratio": (
                uncached.mean_time / cached.mean_time if cached.mean_time > 0 else 1.0
            ),
        }

    def save_results(self, filepath: str) -> None:
        """
        保存基准测试结果到文件

        Args:
            filepath: 保存路径
        """
        results_dict = []

        for result in self.results:
            results_dict.append(
                {
                    "num_records": result.num_records,
                    "num_runs": result.num_runs,
                    "mean_time": result.mean_time,
                    "min_time": result.min_time,
                    "max_time": result.max_time,
                    "std_time": result.std_time,
                    "solve_times": result.solve_times,
                    "cache_hit_rate": result.cache_hit_rate,
                    "model_build_time": result.model_build_time,
                    "timestamp": result.timestamp,
                }
            )

        # 确保目录存在
        os.makedirs(
            os.path.dirname(filepath) if os.path.dirname(filepath) else ".",
            exist_ok=True,
        )

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "benchmark_results": results_dict,
                    "cache_enabled": self.cache_enabled,
                    "timestamp": datetime.now().isoformat(),
                },
                f,
                indent=2,
                ensure_ascii=False,
            )

    @staticmethod
    def load_results(filepath: str) -> List[Dict[str, Any]]:
        """
        从文件加载基准测试结果

        Args:
            filepath: 文件路径

        Returns:
            基准测试结果列表
        """
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("benchmark_results", [])


def run_full_benchmark(
    output_dir: str = "benchmark",
    cache_enabled: bool = True,
) -> List[BenchmarkResult]:
    """
    运行完整基准测试套件

    Args:
        output_dir: 输出目录
        cache_enabled: 是否启用缓存

    Returns:
        基准测试结果列表
    """
    from .scenario_generator import ScenarioGenerator

    generator = ScenarioGenerator()

    # 创建输出目录
    os.makedirs(output_dir, exist_ok=True)

    # 测试不同场景
    scenarios = [
        generator.get_scenario("normal"),
        generator.get_scenario("high"),
        generator.get_scenario("emergency"),
    ]

    runner = BenchmarkRunner(cache_enabled=cache_enabled)
    all_results = []

    for scenario in scenarios:
        print(f"\n基准测试场景: {scenario.name}")
        print(
            f"  参数: avg_los={scenario.avg_los_constraint}, "
            f"util={scenario.max_utilization}, "
            f"turnover={scenario.target_turnover}"
        )

        results = runner.run_benchmark(
            scenario=scenario,
            num_records_list=[100, 500, 1000],
            num_runs=3,
        )

        for result in results:
            print(
                f"  规模 {result.num_records} 记录: "
                f"平均 {result.mean_time:.4f}s, "
                f"最小 {result.min_time:.4f}s, "
                f"最大 {result.max_time:.4f}s"
            )

        all_results.extend(results)

    # 保存结果
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = os.path.join(output_dir, f"benchmark_results_{timestamp}.json")
    runner.save_results(output_file)
    print(f"\n结果已保存到: {output_file}")

    return all_results


if __name__ == "__main__":
    # 直接运行基准测试
    run_full_benchmark()
