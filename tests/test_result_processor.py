"""
ICU床位需求约束反演优化器 - 结果后处理器单元测试

测试 ResultProcessor 类的各项功能：
- 关键指标提取
- 灵敏度分析结果解析
- 帕累托前沿数据提取
- 临界点识别
- 场景对比
- 结果摘要生成
"""

import pytest
from src.result_processor import (
    ResultProcessor, KeyMetrics, CriticalPoint, ScenarioComparison,
    RecommendationLevel, create_result_processor, quick_process
)
from src.solver import SolveResult, SolveStatus
from src.scenario_generator import ScenarioParams


class TestResultProcessorInit:
    """ResultProcessor 初始化测试"""

    def test_init_default(self):
        """测试默认初始化"""
        processor = ResultProcessor()

        assert processor.safety_margin_pct == 0.15
        assert processor.min_safety_beds == 2

    def test_init_custom(self):
        """测试自定义初始化"""
        processor = ResultProcessor(
            safety_margin_pct=0.20,
            min_safety_beds=3,
        )

        assert processor.safety_margin_pct == 0.20
        assert processor.min_safety_beds == 3


class TestExtractMetrics:
    """关键指标提取测试"""

    def test_extract_metrics_feasible(self, normal_scenario_params):
        """测试提取可行解指标"""
        processor = ResultProcessor()

        result = SolveResult(
            status=SolveStatus.OPTIMAL,
            num_beds=20,
            avg_los=7,
            max_los=15,
            bed_utilization=75,
        )

        metrics = processor.extract_metrics(result, normal_scenario_params)

        assert isinstance(metrics, KeyMetrics)
        assert metrics.minimum_beds == 20
        assert metrics.expected_utilization == 0.75
        assert metrics.avg_los == 7
        assert metrics.max_los == 15

    def test_extract_metrics_infeasible(self, normal_scenario_params):
        """测试提取无解指标"""
        processor = ResultProcessor()

        result = SolveResult(
            status=SolveStatus.INFEASIBLE,
        )

        metrics = processor.extract_metrics(result, normal_scenario_params)

        assert metrics.minimum_beds == 0
        assert metrics.recommended_beds == 0

    def test_extract_metrics_safety_margin(self, normal_scenario_params):
        """测试安全余量计算"""
        processor = ResultProcessor(safety_margin_pct=0.15)

        result = SolveResult(
            status=SolveStatus.OPTIMAL,
            num_beds=20,
            avg_los=7,
            max_los=15,
            bed_utilization=80,
        )

        metrics = processor.extract_metrics(result, normal_scenario_params)

        # 安全余量 = max(20 * 0.15, 2) = max(3, 2) = 3
        assert metrics.safety_margin == 3
        assert metrics.recommended_beds == 23

    def test_extract_metrics_min_safety_beds(self, normal_scenario_params):
        """测试最少安全余量床位"""
        processor = ResultProcessor(safety_margin_pct=0.05, min_safety_beds=3)

        result = SolveResult(
            status=SolveStatus.OPTIMAL,
            num_beds=50,
            avg_los=7,
        )

        metrics = processor.extract_metrics(result, normal_scenario_params)

        # 50 * 0.05 = 2.5 -> 2 (取整)，但 min_safety_beds=3
        # 所以实际取 max(2, 3) = 3
        assert metrics.safety_margin >= 3


class TestParseSensitivityResults:
    """灵敏度分析结果解析测试"""

    def test_parse_sensitivity_results_basic(self):
        """测试基本灵敏度解析"""
        processor = ResultProcessor()

        sensitivity_data = {
            'num_beds': [10, 15, 20, 25, 30],
            'avg_los': [8, 7, 6, 6, 5],
            'utilization': [90, 80, 70, 65, 60],
            'feasible': [True, True, True, True, True],
        }

        parsed = processor.parse_sensitivity_results(sensitivity_data)

        assert len(parsed) == 5
        assert parsed[0]['num_beds'] == 10
        assert parsed[0]['feasible'] is True

    def test_parse_sensitivity_results_partial_feasible(self):
        """测试部分可行灵敏度解析"""
        processor = ResultProcessor()

        sensitivity_data = {
            'num_beds': [5, 10, 15, 20, 25],
            'avg_los': [None, None, 7, 6, 5],
            'utilization': [None, None, 85, 75, 65],
            'feasible': [False, False, True, True, True],
        }

        parsed = processor.parse_sensitivity_results(sensitivity_data)

        assert len(parsed) == 5
        assert parsed[0]['feasible'] is False
        assert parsed[2]['feasible'] is True

    def test_parse_sensitivity_results_empty(self):
        """测试空灵敏度数据"""
        processor = ResultProcessor()

        parsed = processor.parse_sensitivity_results({})
        assert parsed == []

    def test_parse_sensitivity_results_none(self):
        """测试None灵敏度数据"""
        processor = ResultProcessor()

        parsed = processor.parse_sensitivity_results(None)
        assert parsed == []


class TestExtractParetoFrontier:
    """帕累托前沿提取测试"""

    def test_extract_pareto_frontier_basic(self):
        """测试基本帕累托提取"""
        processor = ResultProcessor()

        pareto_data = [
            {'target_turnover': 2.0, 'required_beds': 15, 'feasible': True},
            {'target_turnover': 2.5, 'required_beds': 18, 'feasible': True},
            {'target_turnover': 3.0, 'required_beds': 20, 'feasible': True},
            {'target_turnover': 3.5, 'required_beds': 22, 'feasible': True},
        ]

        frontier = processor.extract_pareto_frontier(pareto_data)

        assert len(frontier) == 4
        assert frontier[0]['required_beds'] == 15

    def test_extract_pareto_frontier_with_infeasible(self):
        """测试含不可行点的帕累托提取"""
        processor = ResultProcessor()

        pareto_data = [
            {'target_turnover': 2.0, 'required_beds': 15, 'feasible': True},
            {'target_turnover': 2.5, 'required_beds': None, 'feasible': False},
            {'target_turnover': 3.0, 'required_beds': 20, 'feasible': True},
        ]

        frontier = processor.extract_pareto_frontier(pareto_data)

        # 应该只包含可行点
        assert all(p['feasible'] for p in frontier)

    def test_extract_pareto_frontier_empty(self):
        """测试空帕累托数据"""
        processor = ResultProcessor()

        frontier = processor.extract_pareto_frontier([])
        assert frontier == []

    def test_extract_pareto_frontier_none(self):
        """测试None帕累托数据"""
        processor = ResultProcessor()

        frontier = processor.extract_pareto_frontier(None)
        assert frontier == []


class TestIdentifyCriticalPoint:
    """临界点识别测试"""

    def test_identify_critical_point_feasible(self, normal_scenario_params):
        """测试可行情况下的临界点"""
        processor = ResultProcessor()

        sensitivity_data = {
            'num_beds': [10, 15, 20, 25, 30],
            'avg_los': [9, 8, 7, 6, 5],
            'utilization': [95, 85, 75, 65, 55],
            'feasible': [False, False, True, True, True],
        }

        critical = processor.identify_critical_point(sensitivity_data, normal_scenario_params)

        assert isinstance(critical, CriticalPoint)
        assert critical.beds == 20  # 第一个可行点

    def test_identify_critical_point_infeasible(self, normal_scenario_params):
        """测试无解情况"""
        processor = ResultProcessor()

        sensitivity_data = {
            'num_beds': [10, 15, 20],
            'feasible': [False, False, False],
        }

        critical = processor.identify_critical_point(sensitivity_data, normal_scenario_params)

        assert critical.beds == 0
        assert critical.is_critical is False

    def test_identify_critical_point_empty(self, normal_scenario_params):
        """测试空数据"""
        processor = ResultProcessor()

        critical = processor.identify_critical_point({}, normal_scenario_params)

        assert critical.beds == 0
        assert critical.is_critical is False


class TestCompareScenarios:
    """场景对比测试"""

    def test_compare_scenarios_basic(self, normal_scenario_params):
        """测试基本场景对比"""
        processor = ResultProcessor()

        results = {
            'normal': SolveResult(
                status=SolveStatus.OPTIMAL,
                num_beds=20,
                avg_los=7,
                bed_utilization=75,
            ),
        }

        scenarios = {
            'normal': normal_scenario_params,
        }

        comparisons = processor.compare_scenarios(
            ['normal'],
            results,
            scenarios,
        )

        assert len(comparisons) == 1
        assert comparisons[0].scenario_name == 'normal'
        assert comparisons[0].feasibility is True

    def test_compare_scenarios_infeasible(self, normal_scenario_params):
        """测试无解场景对比"""
        processor = ResultProcessor()

        results = {
            'extreme': SolveResult(status=SolveStatus.INFEASIBLE),
        }

        scenarios = {
            'extreme': ScenarioParams(
                name='extreme',
                avg_los_constraint=1.0,
                target_turnover=10.0,
            ),
        }

        comparisons = processor.compare_scenarios(
            ['extreme'],
            results,
            scenarios,
        )

        assert len(comparisons) == 1
        assert comparisons[0].feasibility is False
        assert comparisons[0].recommendation == RecommendationLevel.NOT_RECOMMENDED

    def test_compare_scenarios_multiple(self, normal_scenario_params, high_load_scenario_params):
        """测试多场景对比"""
        processor = ResultProcessor()

        results = {
            'normal': SolveResult(status=SolveStatus.OPTIMAL, num_beds=20, avg_los=7, bed_utilization=75),
            'high_load': SolveResult(status=SolveStatus.OPTIMAL, num_beds=25, avg_los=5, bed_utilization=80),
        }

        scenarios = {
            'normal': normal_scenario_params,
            'high_load': high_load_scenario_params,
        }

        comparisons = processor.compare_scenarios(
            ['normal', 'high_load'],
            results,
            scenarios,
        )

        assert len(comparisons) == 2


class TestGenerateSummary:
    """结果摘要生成测试"""

    def test_generate_summary_feasible(self, normal_scenario_params):
        """测试可行结果摘要"""
        processor = ResultProcessor()

        result = SolveResult(
            status=SolveStatus.OPTIMAL,
            num_beds=20,
            avg_los=7,
            max_los=15,
            bed_utilization=75,
            solve_time=0.5,
            solver_name='CP-SAT',
        )

        summary = processor.generate_summary(result, normal_scenario_params)

        assert 'status' in summary
        assert 'solve_time' in summary
        assert 'scenario' in summary
        assert 'metrics' in summary
        assert summary['status'] == 'optimal'
        assert summary['metrics']['minimum_beds'] == 20

    def test_generate_summary_infeasible(self, normal_scenario_params):
        """测试无解结果摘要"""
        processor = ResultProcessor()

        result = SolveResult(status=SolveStatus.INFEASIBLE)

        summary = processor.generate_summary(result, normal_scenario_params)

        assert summary['status'] == 'infeasible'
        assert summary['metrics']['minimum_beds'] == 0

    def test_generate_summary_with_sensitivity(self, normal_scenario_params):
        """测试含灵敏度数据的结果摘要"""
        processor = ResultProcessor()

        result = SolveResult(
            status=SolveStatus.OPTIMAL,
            num_beds=20,
            sensitivity_data={
                'num_beds': [15, 20, 25],
                'feasible': [False, True, True],
            },
        )

        summary = processor.generate_summary(result, normal_scenario_params)

        assert 'critical_point' in summary


class TestFormatComparisonTable:
    """对比表格格式化测试"""

    def test_format_comparison_table(self, normal_scenario_params):
        """测试表格格式化"""
        processor = ResultProcessor()

        comparisons = [
            ScenarioComparison(
                scenario_name='normal',
                scenario_description='标准场景',
                minimum_beds=20,
                recommended_beds=23,
                expected_utilization=0.75,
                expected_turnover=2.5,
                feasibility=True,
                recommendation=RecommendationLevel.RECOMMENDED,
            ),
        ]

        table = processor.format_comparison_table(comparisons)

        assert isinstance(table, str)
        assert 'normal' in table
        assert '20' in table
        assert '23' in table

    def test_format_comparison_table_empty(self):
        """测试空表格"""
        processor = ResultProcessor()

        table = processor.format_comparison_table([])
        assert table == "无对比数据"


class TestGetRecommendationText:
    """推荐建议文本测试"""

    def test_recommendation_text_feasible(self, normal_scenario_params):
        """测试可行解建议"""
        processor = ResultProcessor()

        metrics = KeyMetrics(
            minimum_beds=20,
            recommended_beds=23,
            safety_margin=3,
            safety_margin_pct=0.13,
            expected_utilization=0.75,
            expected_turnover=2.5,
            avg_los=7,
            max_los=15,
        )

        text = processor.get_recommendation_text(metrics, normal_scenario_params)

        assert isinstance(text, str)
        assert 'ICU床位配置建议' in text
        assert '最低所需床位' in text
        assert '推荐配置床位' in text

    def test_recommendation_text_infeasible(self, normal_scenario_params):
        """测试无解建议"""
        processor = ResultProcessor()

        metrics = KeyMetrics(
            minimum_beds=0,
            recommended_beds=0,
            safety_margin=0,
            safety_margin_pct=0.0,
            expected_utilization=0.0,
            expected_turnover=0.0,
            avg_los=0,
            max_los=0,
        )

        text = processor.get_recommendation_text(metrics, normal_scenario_params)

        assert '无可行解' in text


class TestCreateResultProcessor:
    """创建后处理器测试"""

    def test_create_result_processor_default(self):
        """测试默认创建"""
        processor = create_result_processor()

        assert isinstance(processor, ResultProcessor)
        assert processor.safety_margin_pct == 0.15

    def test_create_result_processor_custom(self):
        """测试自定义创建"""
        processor = create_result_processor(
            safety_margin_pct=0.20,
            min_safety_beds=5,
        )

        assert processor.safety_margin_pct == 0.20
        assert processor.min_safety_beds == 5


class TestQuickProcess:
    """快速处理测试"""

    def test_quick_process(self, normal_scenario_params):
        """测试快速处理"""
        result = SolveResult(
            status=SolveStatus.OPTIMAL,
            num_beds=20,
            avg_los=7,
        )

        summary = quick_process(result, normal_scenario_params)

        assert isinstance(summary, dict)
        assert 'status' in summary
        assert 'metrics' in summary


class TestEdgeCases:
    """边界情况测试"""

    def test_recommendation_level_values(self):
        """测试推荐等级枚举值"""
        assert RecommendationLevel.OPTIMAL.value == "optimal"
        assert RecommendationLevel.RECOMMENDED.value == "recommended"
        assert RecommendationLevel.ACCEPTABLE.value == "acceptable"
        assert RecommendationLevel.NOT_RECOMMENDED.value == "not_recommended"

    def test_key_metrics_dataclass(self):
        """测试KeyMetrics数据类"""
        metrics = KeyMetrics(
            minimum_beds=20,
            recommended_beds=23,
            safety_margin=3,
            safety_margin_pct=0.13,
            expected_utilization=0.75,
            expected_turnover=2.5,
            avg_los=7,
            max_los=15,
        )

        assert metrics.minimum_beds == 20
        assert metrics.recommended_beds == 23

    def test_critical_point_dataclass(self):
        """测试CriticalPoint数据类"""
        critical = CriticalPoint(
            beds=20,
            utilization_improvement=15.5,
            message="临界点测试",
            is_critical=True,
        )

        assert critical.beds == 20
        assert critical.is_critical is True
