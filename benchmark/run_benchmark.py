#!/usr/bin/env python3
"""
ICU床位需求约束反演优化器 - 基准测试脚本

测试不同数据规模下的求解性能：
- 100 条记录
- 500 条记录
- 1000 条记录

用法:
    python -m benchmark.run_benchmark
    python -m benchmark.run_benchmark --scenarios normal high emergency
    python -m benchmark.run_benchmark --records 100 500 1000 2000
    python -m benchmark.run_benchmark --runs 5 --output benchmark/results.json
"""

import sys
import os
import argparse
import time
import json
from datetime import datetime
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.scenario_generator import ScenarioGenerator
from src.benchmark import BenchmarkRunner, run_full_benchmark


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description='ICU床位优化器 - 性能基准测试',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m benchmark.run_benchmark                    # 运行完整基准测试
  python -m benchmark.run_benchmark --scenarios normal # 仅测试 normal 场景
  python -m benchmark.run_benchmark --records 100 500 # 测试指定规模
  python -m benchmark.run_benchmark --runs 5           # 每次规模运行5次
        """
    )

    parser.add_argument(
        '--scenarios', '-s',
        nargs='+',
        choices=['normal', 'high', 'emergency', 'relaxed'],
        default=['normal', 'high', 'emergency'],
        help='要测试的场景列表 (默认: normal high emergency)'
    )

    parser.add_argument(
        '--records', '-r',
        nargs='+',
        type=int,
        default=[100, 500, 1000],
        help='数据规模列表 (默认: 100 500 1000)'
    )

    parser.add_argument(
        '--runs', '-n',
        type=int,
        default=3,
        help='每个规模的运行次数 (默认: 3)'
    )

    parser.add_argument(
        '--output', '-o',
        type=str,
        default='benchmark/benchmark_results.json',
        help='输出文件路径 (默认: benchmark/benchmark_results.json)'
    )

    parser.add_argument(
        '--no-cache',
        action='store_true',
        help='禁用缓存进行基准测试'
    )

    parser.add_argument(
        '--cache-size',
        type=int,
        default=100,
        help='缓存大小 (默认: 100)'
    )

    parser.add_argument(
        '--timeout',
        type=int,
        default=60,
        help='求解超时时间，秒 (默认: 60)'
    )

    parser.add_argument(
        '--compare-cache',
        action='store_true',
        help='比较缓存开启与关闭的性能差异'
    )

    return parser.parse_args()


def print_header():
    """打印基准测试标题"""
    print("=" * 60)
    print("ICU床位需求约束反演优化器 - 性能基准测试")
    print("=" * 60)
    print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()


def print_results_table(results, scenarios):
    """打印结果表格"""
    print("\n" + "-" * 70)
    print(f"{'场景':<12} {'记录数':<10} {'平均时间(s)':<12} {'最小(s)':<10} {'最大(s)':<10} {'标准差(s)':<10}")
    print("-" * 70)

    scenario_idx = 0
    for result in results:
        scenario_name = scenarios[scenario_idx % len(scenarios)].name
        print(f"{scenario_name:<12} {result.num_records:<10} "
              f"{result.mean_time:<12.4f} {result.min_time:<10.4f} "
              f"{result.max_time:<10.4f} {result.std_time:<10.4f}")
        scenario_idx += 1

    print("-" * 70)


def save_results_to_file(results, args, scenarios, filepath):
    """保存结果到文件"""
    os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else '.', exist_ok=True)

    output_data = {
        'metadata': {
            'timestamp': datetime.now().isoformat(),
            'scenarios': [s.name for s in scenarios],
            'records': args.records,
            'runs': args.runs,
            'timeout': args.timeout,
            'cache_enabled': not args.no_cache,
            'cache_size': args.cache_size,
        },
        'results': [
            {
                'scenario': scenarios[i % len(scenarios)].name,
                'num_records': r.num_records,
                'num_runs': r.num_runs,
                'mean_time': r.mean_time,
                'min_time': r.min_time,
                'max_time': r.max_time,
                'std_time': r.std_time,
                'cache_hit_rate': r.cache_hit_rate,
                'model_build_time': r.model_build_time,
                'solve_times': r.solve_times,
                'timestamp': r.timestamp,
            }
            for i, r in enumerate(results)
        ]
    }

    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    print(f"\n结果已保存到: {filepath}")


def run_compare_cache_benchmark(runner, scenario, num_records, num_runs, timeout):
    """运行缓存比较基准测试"""
    print("\n" + "=" * 60)
    print("缓存性能比较测试")
    print("=" * 60)

    # 无缓存测试
    print("\n[1/2] 无缓存基准测试...")
    uncached_runner = BenchmarkRunner(cache_enabled=False)
    uncached_results = uncached_runner.run_benchmark(
        scenario=scenario,
        num_records_list=[num_records],
        num_runs=num_runs,
        timeout_seconds=timeout,
    )
    uncached = uncached_results[0]

    print(f"  规模: {num_records} 记录, 运行次数: {num_runs}")
    print(f"  平均时间: {uncached.mean_time:.4f}s")
    print(f"  最小时间: {uncached.min_time:.4f}s")
    print(f"  最大时间: {uncached.max_time:.4f}s")

    # 有缓存测试（多次查询触发缓存）
    print("\n[2/2] 有缓存基准测试（首次查询）...")
    cached_runner = BenchmarkRunner(cache_enabled=True, max_cache_size=100)
    cached_results_first = cached_runner.run_benchmark(
        scenario=scenario,
        num_records_list=[num_records],
        num_runs=num_runs,
        timeout_seconds=timeout,
    )
    cached_first = cached_results_first[0]

    print(f"  平均时间: {cached_first.mean_time:.4f}s")
    print(f"  缓存命中率: {cached_first.cache_hit_rate:.2%}")

    # 再次运行触发缓存命中
    print("\n  有缓存基准测试（缓存命中查询）...")
    cached_runner.run_benchmark(
        scenario=scenario,
        num_records_list=[num_records],
        num_runs=num_runs,
        timeout_seconds=timeout,
    )
    cached_cached = cached_runner.results[-1]

    print(f"  平均时间: {cached_cached.mean_time:.4f}s")
    print(f"  缓存命中率: {cached_cached.cache_hit_rate:.2%}")

    # 计算加速比
    if uncached.mean_time > 0:
        speedup = uncached.mean_time / max(cached_cached.mean_time, 0.0001)
        print(f"\n  加速比: {speedup:.2f}x")

    return {
        'uncached': uncached,
        'cached_first': cached_first,
        'cached_hit': cached_cached,
    }


def main():
    """主函数"""
    args = parse_args()
    print_header()

    generator = ScenarioGenerator()

    # 获取场景列表
    scenarios = []
    for name in args.scenarios:
        scenario = generator.get_scenario(name)
        scenarios.append(scenario)
        print(f"场景: {scenario.name}")
        print(f"  avg_los_constraint: {scenario.avg_los_constraint}")
        print(f"  max_utilization: {scenario.max_utilization}")
        print(f"  target_turnover: {scenario.target_turnover}")
        print()

    # 创建基准测试运行器
    runner = BenchmarkRunner(
        cache_enabled=not args.no_cache,
        max_cache_size=args.cache_size,
    )

    all_results = []

    # 如果启用了缓存比较，先运行比较测试
    if args.compare_cache and not args.no_cache:
        compare_results = run_compare_cache_benchmark(
            runner=runner,
            scenario=scenarios[0],
            num_records=500,  # 使用中等规模
            num_runs=args.runs,
            timeout=args.timeout,
        )
        all_results.extend([compare_results['uncached'], compare_results['cached_first']])

    # 运行主基准测试
    print("=" * 60)
    print("主基准测试")
    print("=" * 60)
    print(f"数据规模: {args.records}")
    print(f"运行次数: {args.runs}")
    print(f"缓存: {'启用' if not args.no_cache else '禁用'}")
    print(f"超时: {args.timeout}s")
    print()

    for scenario in scenarios:
        print(f"\n测试场景: {scenario.name}")

        results = runner.run_benchmark(
            scenario=scenario,
            num_records_list=args.records,
            num_runs=args.runs,
            timeout_seconds=args.timeout,
        )

        for result in results:
            print(f"  {result.num_records} 记录: "
                  f"平均 {result.mean_time:.4f}s, "
                  f"最小 {result.min_time:.4f}s, "
                  f"最大 {result.max_time:.4f}s, "
                  f"std {result.std_time:.4f}s, "
                  f"缓存命中率 {result.cache_hit_rate:.2%}")

        all_results.extend(results)

    # 打印汇总表格
    print_results_table(all_results, scenarios)

    # 保存结果
    if args.output:
        save_results_to_file(all_results, args, scenarios, args.output)

    # 打印完成信息
    print()
    print("=" * 60)
    print(f"基准测试完成! 时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    return 0


if __name__ == "__main__":
    sys.exit(main())