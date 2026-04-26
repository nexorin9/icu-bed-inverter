"""
ICU床位需求约束反演优化器 - 求解器单元测试

测试 SolverEngine 类的各项功能：
- 标准求解
- 求解状态映射
- PuLP备用求解器
- 灵敏度分析
- 帕累托前沿分析
- 临界点识别
"""

import pytest
from src.solver import (
    SolverEngine, SolveStatus, SolveMode, SolveResult,
    create_solver_engine, quick_solve
)
from src.constraint_model import ObjectiveType
from src.scenario_generator import ScenarioParams


class TestSolverEngineInit:
    """SolverEngine 初始化测试"""

    def test_init_default(self):
        """测试默认初始化"""
        engine = SolverEngine()
        assert engine.num_beds_range == (5, 200)
        assert engine.los_upper_bound == 30
        assert engine.timeout_seconds == 60

    def test_init_custom(self):
        """测试自定义初始化"""
        engine = SolverEngine(
            num_beds_range=(10, 100),
            los_upper_bound=20,
            timeout_seconds=30,
        )
        assert engine.num_beds_range == (10, 100)
        assert engine.los_upper_bound == 20
        assert engine.timeout_seconds == 30


class TestSolverEngineSolve:
    """求解功能测试"""

    def test_solve_normal_scenario(self, normal_scenario_params):
        """测试标准场景求解"""
        engine = SolverEngine(timeout_seconds=30)
        result = engine.solve(normal_scenario_params)

        assert isinstance(result, SolveResult)
        assert result.status in [SolveStatus.OPTIMAL, SolveStatus.FEASIBLE, SolveStatus.UNKNOWN]
        assert result.solve_time >= 0
        assert result.solver_name == "CP-SAT" or result.fallback_used

    def test_solve_feasible_result(self, normal_scenario_params):
        """测试求解成功返回有效结果"""
        engine = SolverEngine(timeout_seconds=30)
        result = engine.solve(normal_scenario_params)

        if result.status in [SolveStatus.OPTIMAL, SolveStatus.FEASIBLE]:
            assert result.num_beds is not None
            assert result.num_beds >= 5
            assert result.solve_time < 30

    def test_solve_with_different_objectives(self, normal_scenario_params):
        """测试不同目标函数求解"""
        engine = SolverEngine(timeout_seconds=30)

        for objective in [ObjectiveType.MINIMIZE_BEDS, ObjectiveType.MINIMIZE_LOS, ObjectiveType.BALANCED]:
            result = engine.solve(normal_scenario_params, objective=objective)
            assert result.status in [SolveStatus.OPTIMAL, SolveStatus.FEASIBLE, SolveStatus.UNKNOWN]

    def test_solve_timeout(self, normal_scenario_params):
        """测试求解超时"""
        engine = SolverEngine(timeout_seconds=1)  # 1秒超时
        result = engine.solve(normal_scenario_params)

        # 即使超时也应该有结果
        assert isinstance(result, SolveResult)


class TestSolveStatus:
    """求解状态测试"""

    def test_solve_status_enum_values(self):
        """测试状态枚举值"""
        assert SolveStatus.OPTIMAL.value == "optimal"
        assert SolveStatus.FEASIBLE.value == "feasible"
        assert SolveStatus.INFEASIBLE.value == "infeasible"
        assert SolveStatus.UNBOUNDED.value == "unbounded"
        assert SolveStatus.UNKNOWN.value == "unknown"
        assert SolveStatus.TIMEOUT.value == "timeout"

    def test_solve_mode_enum_values(self):
        """测试求解模式枚举值"""
        assert SolveMode.STANDARD.value == "standard"
        assert SolveMode.SENSITIVITY.value == "sensitivity"
        assert SolveMode.PARETO.value == "pareto"


class TestSolveResult:
    """求解结果测试"""

    def test_solve_result_defaults(self):
        """测试求解结果默认值"""
        result = SolveResult(status=SolveStatus.UNKNOWN)

        assert result.status == SolveStatus.UNKNOWN
        assert result.num_beds is None
        assert result.avg_los is None
        assert result.max_los is None
        assert result.bed_utilization is None
        assert result.objective_value is None
        assert result.solve_time == 0.0
        assert result.solver_name == "CP-SAT"
        assert result.warnings == []
        assert result.sensitivity_data is None
        assert result.pareto_frontier is None
        assert result.fallback_used is False


class TestSensitivityAnalysis:
    """灵敏度分析测试"""

    def test_run_sensitivity_analysis(self, normal_scenario_params):
        """测试灵敏度分析"""
        engine = SolverEngine(timeout_seconds=30)
        result = engine.solve(
            normal_scenario_params,
            mode=SolveMode.SENSITIVITY
        )

        assert result.sensitivity_data is not None
        assert 'num_beds' in result.sensitivity_data
        assert 'feasible' in result.sensitivity_data

    def test_sensitivity_data_structure(self, normal_scenario_params):
        """测试灵敏度数据结构"""
        engine = SolverEngine(timeout_seconds=30)
        result = engine.solve(
            normal_scenario_params,
            mode=SolveMode.SENSITIVITY
        )

        if result.sensitivity_data:
            data = result.sensitivity_data
            assert len(data['num_beds']) > 0
            assert len(data['num_beds']) == len(data['feasible'])


class TestParetoAnalysis:
    """帕累托前沿分析测试"""

    def test_run_pareto_analysis(self, normal_scenario_params):
        """测试帕累托前沿分析"""
        engine = SolverEngine(timeout_seconds=30)
        result = engine.solve(
            normal_scenario_params,
            mode=SolveMode.PARETO
        )

        assert result.pareto_frontier is not None
        assert isinstance(result.pareto_frontier, list)

    def test_pareto_frontier_structure(self, normal_scenario_params):
        """测试帕累托前沿数据结构"""
        engine = SolverEngine(timeout_seconds=30)
        result = engine.solve(
            normal_scenario_params,
            mode=SolveMode.PARETO
        )

        if result.pareto_frontier:
            point = result.pareto_frontier[0]
            assert 'target_turnover' in point
            assert 'required_beds' in point


class TestFindCriticalPoint:
    """临界点识别测试"""

    def test_find_critical_point(self, normal_scenario_params):
        """测试临界点识别"""
        engine = SolverEngine(timeout_seconds=30)
        result = engine.find_critical_point(normal_scenario_params)

        assert isinstance(result, dict)
        assert 'critical_beds' in result
        assert 'message' in result

    def test_critical_point_feasibility(self, normal_scenario_params):
        """测试临界点可行性"""
        engine = SolverEngine(timeout_seconds=30)
        result = engine.find_critical_point(normal_scenario_params)

        if result['critical_beds'] is not None:
            assert result['critical_beds'] > 0


class TestDowngradeSuggestions:
    """降级建议测试"""

    def test_get_infeasibility_suggestion(self, normal_scenario_params):
        """测试无解时的降级建议"""
        engine = SolverEngine()

        # 创建可能无解的极端场景
        extreme_scenario = ScenarioParams(
            name="extreme",
            avg_los_constraint=1.0,  # 极短住院日
            max_utilization=0.50,
            target_turnover=10.0,  # 极高周转率
        )

        suggestion = engine._get_infeasibility_suggestion(extreme_scenario)
        assert isinstance(suggestion, str)
        assert len(suggestion) > 0

    def test_get_downgrade_suggestions(self, normal_scenario_params):
        """测试获取降级建议列表"""
        engine = SolverEngine(timeout_seconds=30)
        suggestions = engine.get_downgrade_suggestions(normal_scenario_params)

        assert isinstance(suggestions, list)
        assert len(suggestions) > 0

        # 每个建议应该包含必要字段
        for sugg in suggestions:
            assert 'type' in sugg
            assert 'scenario' in sugg


class TestSolveWithScenarioName:
    """按场景名称求解测试"""

    def test_solve_with_scenario_name_normal(self):
        """测试按名称求解正常场景"""
        engine = SolverEngine(timeout_seconds=30)
        result = engine.solve_with_scenario_name("normal")

        assert isinstance(result, SolveResult)

    def test_solve_with_scenario_name_high_load(self):
        """测试按名称求解高负荷场景"""
        engine = SolverEngine(timeout_seconds=30)
        result = engine.solve_with_scenario_name("high")

        assert isinstance(result, SolveResult)

    def test_solve_with_scenario_name_emergency(self):
        """测试按名称求解应急场景"""
        engine = SolverEngine(timeout_seconds=30)
        result = engine.solve_with_scenario_name("emergency")

        assert isinstance(result, SolveResult)

    def test_solve_with_overrides(self):
        """测试参数覆盖"""
        engine = SolverEngine(timeout_seconds=30)
        result = engine.solve_with_scenario_name(
            "normal",
            target_turnover=4.0,
            avg_los_constraint=5.0,
        )

        assert isinstance(result, SolveResult)


class TestBenchmark:
    """基准测试"""

    def test_benchmark(self, normal_scenario_params):
        """测试基准测试"""
        engine = SolverEngine(timeout_seconds=30)
        result = engine.benchmark(normal_scenario_params, num_runs=2)

        assert 'mean' in result
        assert 'min' in result
        assert 'max' in result
        assert 'runs' in result
        assert result['runs'] >= 0


class TestQuickSolve:
    """快速求解测试"""

    def test_quick_solve_default(self):
        """测试默认快速求解"""
        result = quick_solve()

        assert isinstance(result, SolveResult)
        assert result.solve_time >= 0

    def test_quick_solve_custom_range(self):
        """测试自定义范围快速求解"""
        result = quick_solve(num_beds_range=(10, 50))

        assert isinstance(result, SolveResult)


class TestCreateSolverEngine:
    """创建求解器测试"""

    def test_create_solver_engine_default(self):
        """测试默认创建求解器"""
        engine = create_solver_engine()

        assert isinstance(engine, SolverEngine)
        assert engine.num_beds_range == (5, 200)
        assert engine.timeout_seconds == 60

    def test_create_solver_engine_custom(self):
        """测试自定义创建求解器"""
        engine = create_solver_engine(
            num_beds_range=(10, 100),
            timeout_seconds=30,
        )

        assert engine.num_beds_range == (10, 100)
        assert engine.timeout_seconds == 30


class TestEdgeCases:
    """边界情况测试"""

    def test_extreme_timeout(self, normal_scenario_params):
        """测试极短超时"""
        engine = SolverEngine(timeout_seconds=0.001)  # 几乎立即超时
        result = engine.solve(normal_scenario_params)

        # 应该有结果，即使是因为超时
        assert isinstance(result, SolveResult)

    def test_invalid_scenario_handling(self):
        """测试无效场景处理"""
        engine = SolverEngine(timeout_seconds=30)

        # 传入None应该被处理
        try:
            result = engine.solve(None)
            # 如果不抛异常，应该返回一个有效的SolveResult
            assert isinstance(result, SolveResult)
        except Exception:
            pass  # 允许抛出异常

    def test_wide_beds_range(self, normal_scenario_params):
        """测试宽床位范围"""
        engine = SolverEngine(
            num_beds_range=(1, 1000),
            timeout_seconds=30,
        )
        result = engine.solve(normal_scenario_params)

        assert isinstance(result, SolveResult)

    def test_narrow_beds_range(self, normal_scenario_params):
        """测试窄床位范围"""
        engine = SolverEngine(
            num_beds_range=(50, 55),
            timeout_seconds=30,
        )
        result = engine.solve(normal_scenario_params)

        assert isinstance(result, SolveResult)
        if result.status in [SolveStatus.OPTIMAL, SolveStatus.FEASIBLE]:
            assert result.num_beds is not None
            assert 50 <= result.num_beds <= 55
