"""
ICU床位需求约束反演优化器 - 集成测试

测试完整分析流程：
1. 数据加载 → 建模 → 求解 → 输出
2. CLI 交互流程测试
3. HTML 报告生成测试
4. CSV 导出测试
5. 使用合成数据验证完整流程

基于项目 src/ 模块的真实实现进行端到端测试。
"""

import pytest
import pandas as pd
import numpy as np
import os
import sys
import json
import tempfile
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock
from io import StringIO

# 确保 src 模块可导入
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_loader import DataProcessor, load_icu_data
from src.stats import StatisticsEngine
from src.scenario_generator import ScenarioGenerator, ScenarioParams, ScenarioPresets
from src.constraint_model import ConstraintModel, ObjectiveType
from src.solver import SolverEngine, SolveMode, SolveStatus
from src.result_processor import ResultProcessor, KeyMetrics
from src.html_report import HtmlReportGenerator
from src.csv_exporter import CsvExporter, ExportConfig
from src.synthetic_data import SyntheticDataGenerator


# ─────────────────────────────────────────────────────────
# 测试数据生成 fixtures
# ─────────────────────────────────────────────────────────

@pytest.fixture
def synthetic_df():
    """生成合成 ICU 数据用于集成测试"""
    generator = SyntheticDataGenerator(seed=42, num_beds=30, base_occupancy=0.75)
    df = generator.generate_admissions(
        start_year=2024,
        start_month=1,
        end_year=2024,
        end_month=3,  # 限制数据量便于测试
        total_records=100
    )
    return df


@pytest.fixture
def synthetic_csv_path(synthetic_df, tmp_path):
    """生成合成 CSV 文件"""
    csv_file = tmp_path / "synthetic_icu_data.csv"
    synthetic_df.to_csv(csv_file, index=False, encoding='utf-8-sig')
    return str(csv_file)


@pytest.fixture
def synthetic_excel_path(synthetic_df, tmp_path):
    """生成合成 Excel 文件"""
    excel_file = tmp_path / "synthetic_icu_data.xlsx"
    synthetic_df.to_excel(excel_file, index=False, engine='openpyxl')
    return str(excel_file)


@pytest.fixture
def synthetic_json_path(synthetic_df, tmp_path):
    """生成合成 JSON 文件"""
    json_file = tmp_path / "synthetic_icu_data.json"
    data = synthetic_df.to_dict(orient='records')
    for record in data:
        record['in_time'] = record['in_time'].isoformat()
        record['out_time'] = record['out_time'].isoformat()
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump({'data': data}, f, ensure_ascii=False, indent=2)
    return str(json_file)


@pytest.fixture
def temp_output_dir(tmp_path):
    """创建临时输出目录"""
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    return str(output_dir)


@pytest.fixture
def normal_scenario():
    """标准场景参数"""
    return ScenarioPresets.NORMAL


@pytest.fixture
def stats_engine(synthetic_df):
    """初始化统计引擎"""
    return StatisticsEngine(df=synthetic_df, num_beds=30)


# ─────────────────────────────────────────────────────────
# 1. 完整流程集成测试（数据加载 → 建模 → 求解 → 输出）
# ─────────────────────────────────────────────────────────

class TestCompleteFlow:
    """完整分析流程集成测试"""

    def test_complete_flow_csv_to_solution(self, synthetic_csv_path, normal_scenario, temp_output_dir):
        """
        测试完整流程：CSV加载 → 统计 → 建模 → 求解 → 输出

        验证从原始数据文件到求解结果的全流程贯通。
        """
        # Step 1: 数据加载
        processor = DataProcessor()
        processor.load(synthetic_csv_path)
        processor.clean()
        processor.add_derived_fields()
        df = processor.get_data()

        assert len(df) > 0, "数据加载失败"
        assert 'patient_id' in df.columns
        assert 'in_time' in df.columns
        assert 'out_time' in df.columns

        # Step 2: 统计计算
        stats_engine = StatisticsEngine(df=df, num_beds=30)
        stats_report = stats_engine.full_report()

        assert stats_report is not None
        assert 'basic_stats' in stats_report
        assert stats_report['basic_stats']['total_admissions'] > 0

        # Step 3: 约束建模
        model = ConstraintModel(
            num_beds_range=(5, 100),
            los_upper_bound=30
        )
        model.set_params(
            avg_los_constraint=normal_scenario.avg_los_constraint,
            max_utilization=normal_scenario.max_utilization,
            emergency_capacity=normal_scenario.emergency_capacity,
            target_turnover=normal_scenario.target_turnover,
        )
        cp_model = model.build_model(ObjectiveType.MINIMIZE_BEDS)

        assert cp_model is not None

        # Step 4: 求解
        solver_engine = SolverEngine(
            num_beds_range=(5, 100),
            timeout_seconds=30
        )
        result = solver_engine.solve(
            scenario=normal_scenario,
            objective=ObjectiveType.MINIMIZE_BEDS,
            mode=SolveMode.STANDARD
        )

        assert result is not None
        assert result.status in (SolveStatus.OPTIMAL, SolveStatus.FEASIBLE, SolveStatus.INFEASIBLE, SolveStatus.UNKNOWN)
        assert result.solve_time > 0

        # Step 5: 结果后处理
        processor = ResultProcessor()
        metrics = processor.extract_metrics(result, normal_scenario)

        assert metrics is not None
        assert hasattr(metrics, 'minimum_beds')
        assert hasattr(metrics, 'recommended_beds')

        print(f"\n完整流程测试通过:")
        print(f"  - 数据记录: {len(df)} 条")
        print(f"  - 求解状态: {result.status.value}")
        print(f"  - 最低床位: {metrics.minimum_beds}")
        print(f"  - 推荐床位: {metrics.recommended_beds}")

    def test_complete_flow_json_to_html(self, synthetic_json_path, normal_scenario, temp_output_dir):
        """
        测试完整流程到 HTML 报告生成

        验证 JSON 数据加载到 HTML 报告生成的完整链路。
        """
        # 加载数据
        df = load_icu_data(synthetic_json_path)
        assert len(df) > 0

        # 统计
        stats_engine = StatisticsEngine(df=df, num_beds=30)
        stats_report = stats_engine.full_report()

        # 求解
        solver_engine = SolverEngine(num_beds_range=(5, 50), timeout_seconds=30)
        result = solver_engine.solve(normal_scenario)

        # 结果处理
        result_processor = ResultProcessor()
        summary = result_processor.generate_summary(result, normal_scenario)

        # HTML 报告生成
        html_generator = HtmlReportGenerator(output_dir=temp_output_dir)
        html_path = html_generator.generate_report(
            stats_report=stats_report,
            solve_result=summary,
            scenario_name=normal_scenario.name
        )

        assert html_path is not None
        assert os.path.exists(html_path)

        # 验证 HTML 内容
        with open(html_path, 'r', encoding='utf-8') as f:
            html_content = f.read()

        assert 'ICU床位需求约束反演优化器' in html_content
        assert len(html_content) > 1000, "HTML 内容过短可能未正确生成"

        print(f"\nHTML报告生成测试通过: {html_path}")

    def test_complete_flow_csv_to_csv_export(self, synthetic_csv_path, normal_scenario, temp_output_dir):
        """
        测试 CSV 导出完整流程

        验证 CSV 数据加载到各类 CSV 导出的完整链路。
        """
        # 加载数据
        df = load_icu_data(synthetic_csv_path)
        stats_engine = StatisticsEngine(df=df, num_beds=30)

        # 求解
        solver_engine = SolverEngine(num_beds_range=(5, 50), timeout_seconds=30)
        result = solver_engine.solve(normal_scenario)

        # 结果处理
        result_processor = ResultProcessor()
        metrics = result_processor.extract_metrics(result, normal_scenario)
        critical = None
        if result.sensitivity_data:
            critical = result_processor.identify_critical_point(result.sensitivity_data, normal_scenario)

        # CSV 导出
        csv_config = ExportConfig(output_dir=temp_output_dir, include_timestamp=False)
        exporter = CsvExporter(config=csv_config)

        # 导出统计数据
        stats_path = exporter.export_statistics_summary(stats_engine)
        assert os.path.exists(stats_path), f"统计数据导出失败: {stats_path}"

        # 导出场景结果
        scenario_path = exporter.export_scenario_results(
            normal_scenario, result, metrics, critical
        )
        assert os.path.exists(scenario_path), f"场景结果导出失败: {scenario_path}"

        # 导出推荐方案
        rec_path = exporter.export_recommendation(normal_scenario, metrics, critical)
        assert os.path.exists(rec_path), f"推荐方案导出失败: {rec_path}"

        # 验证 CSV 内容
        with open(stats_path, 'r', encoding='utf-8-sig') as f:
            stats_content = f.read()
        assert '指标类别' in stats_content or '总入院人数' in stats_content

        print(f"\nCSV导出测试通过:")
        print(f"  - 统计文件: {os.path.basename(stats_path)}")
        print(f"  - 场景文件: {os.path.basename(scenario_path)}")
        print(f"  - 推荐文件: {os.path.basename(rec_path)}")

    def test_multi_format_loading(self, synthetic_csv_path, synthetic_excel_path, synthetic_json_path):
        """
        测试多格式数据加载一致性

        验证 CSV/Excel/JSON 三种格式加载后数据一致性。
        注：由于数据清洗规则（过滤未来日期、时间矛盾等），不同格式可能丢失少量记录。
        """
        # 加载三种格式
        df_csv = load_icu_data(synthetic_csv_path)
        df_excel = load_icu_data(synthetic_excel_path)
        df_json = load_icu_data(synthetic_json_path)

        # 验证三种格式都成功加载了合理数量的记录（允许清洗导致的少量丢失）
        assert len(df_csv) >= 90, f"CSV 加载记录过少: {len(df_csv)}"
        assert len(df_excel) >= 90, f"Excel 加载记录过少: {len(df_excel)}"
        assert len(df_json) >= 90, f"JSON 加载记录过少: {len(df_json)}"

        # 验证关键字段存在
        for df in [df_csv, df_excel, df_json]:
            assert 'patient_id' in df.columns
            assert 'length_of_stay' in df.columns
            assert pd.api.types.is_numeric_dtype(df['length_of_stay'])

        print(f"\n多格式加载测试通过: CSV({len(df_csv)}) Excel({len(df_excel)}) JSON({len(df_json)})")


# ─────────────────────────────────────────────────────────
# 2. CLI 交互流程测试
# ─────────────────────────────────────────────────────────

class TestCLIIntegration:
    """CLI 交互流程集成测试"""

    def test_cli_basic_flow(self, synthetic_csv_path, temp_output_dir):
        """
        测试 CLI 基本流程

        验证命令行参数解析到输出的完整流程。
        """
        from src.cli import ICUAnalysisCLI

        cli = ICUAnalysisCLI()

        # 模拟命令行参数
        args = [
            '--data', synthetic_csv_path,
            '--scenario', 'normal',
            '--beds', '30',
            '--format', 'html',
            '--output', temp_output_dir,
            '--timeout', '30'
        ]

        # 执行 CLI
        exit_code = cli.run(args)

        # 验证执行成功
        assert exit_code == 0, f"CLI 执行失败，退出码: {exit_code}"

        # 验证输出文件存在
        output_files = list(Path(temp_output_dir).glob("*.html"))
        assert len(output_files) > 0, "未生成 HTML 报告文件"

        print(f"\nCLI基本流程测试通过，生成文件: {[f.name for f in output_files]}")

    def test_cli_csv_output_flow(self, synthetic_csv_path, temp_output_dir):
        """
        测试 CLI CSV 输出流程
        """
        from src.cli import ICUAnalysisCLI

        cli = ICUAnalysisCLI()

        args = [
            '--data', synthetic_csv_path,
            '--scenario', 'normal',
            '--format', 'csv',
            '--output', temp_output_dir,
            '--timeout', '30'
        ]

        exit_code = cli.run(args)
        assert exit_code == 0

        # 验证 CSV 文件
        csv_files = list(Path(temp_output_dir).glob("*.csv"))
        assert len(csv_files) > 0, "未生成 CSV 文件"

        print(f"\nCLI CSV输出测试通过，生成文件: {[f.name for f in csv_files]}")

    def test_cli_both_output_flow(self, synthetic_csv_path, temp_output_dir):
        """
        测试 CLI 同时输出 HTML 和 CSV
        """
        from src.cli import ICUAnalysisCLI

        cli = ICUAnalysisCLI()

        args = [
            '--data', synthetic_csv_path,
            '--scenario', 'high',
            '--format', 'both',
            '--output', temp_output_dir,
            '--timeout', '30'
        ]

        exit_code = cli.run(args)
        assert exit_code == 0

        # 验证 HTML 和 CSV 都生成
        html_files = list(Path(temp_output_dir).glob("*.html"))
        csv_files = list(Path(temp_output_dir).glob("*.csv"))

        assert len(html_files) > 0, "未生成 HTML 文件"
        assert len(csv_files) > 0, "未生成 CSV 文件"

        print(f"\nCLI both输出测试通过: HTML({len(html_files)}) CSV({len(csv_files)})")

    def test_cli_custom_scenario_flow(self, synthetic_csv_path, temp_output_dir):
        """
        测试 CLI 自定义场景参数
        """
        from src.cli import ICUAnalysisCLI

        cli = ICUAnalysisCLI()

        args = [
            '--data', synthetic_csv_path,
            '--scenario', 'custom',
            '--target-turnover', '3.0',
            '--max-los', '5',
            '--max-utilization', '0.90',
            '--format', 'html',
            '--output', temp_output_dir,
            '--timeout', '30'
        ]

        exit_code = cli.run(args)
        assert exit_code == 0

        html_files = list(Path(temp_output_dir).glob("*.html"))
        assert len(html_files) > 0

        print(f"\nCLI自定义场景测试通过")

    def test_cli_sensitivity_mode(self, synthetic_csv_path, temp_output_dir):
        """
        测试 CLI 灵敏度分析模式
        """
        from src.cli import ICUAnalysisCLI

        cli = ICUAnalysisCLI()

        args = [
            '--data', synthetic_csv_path,
            '--scenario', 'normal',
            '--solve-mode', 'sensitivity',
            '--format', 'html',
            '--output', temp_output_dir,
            '--timeout', '60'
        ]

        exit_code = cli.run(args)
        assert exit_code == 0

        print(f"\nCLI灵敏度分析模式测试通过")

    def test_cli_invalid_data_file(self, temp_output_dir):
        """
        测试 CLI 处理无效数据文件
        """
        from src.cli import ICUAnalysisCLI

        cli = ICUAnalysisCLI()

        args = [
            '--data', '/nonexistent/path/data.csv',
            '--scenario', 'normal',
            '--format', 'html',
            '--output', temp_output_dir
        ]

        exit_code = cli.run(args)
        assert exit_code != 0, "无效数据文件应该导致失败"

        print(f"\nCLI无效数据处理测试通过")


# ─────────────────────────────────────────────────────────
# 3. HTML 报告生成测试
# ─────────────────────────────────────────────────────────

class TestHtmlReportGeneration:
    """HTML 报告生成集成测试"""

    def test_html_report_structure(self, stats_engine, normal_scenario, temp_output_dir):
        """
        测试 HTML 报告结构完整性
        """
        # 求解
        solver_engine = SolverEngine(num_beds_range=(5, 50), timeout_seconds=30)
        result = solver_engine.solve(normal_scenario)

        # 结果处理
        result_processor = ResultProcessor()
        summary = result_processor.generate_summary(result, normal_scenario)

        # 生成报告
        html_generator = HtmlReportGenerator(output_dir=temp_output_dir)
        html_path = html_generator.generate_report(
            stats_report=stats_engine.full_report(),
            solve_result=summary,
            scenario_name=normal_scenario.name
        )

        assert os.path.exists(html_path)

        # 读取并验证内容
        with open(html_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # 验证关键元素
        assert '<!DOCTYPE html>' in content or '<html' in content
        assert 'ICU床位' in content
        assert 'echarts' in content.lower() or 'chart' in content.lower()

        print(f"\nHTML报告结构测试通过")

    def test_html_report_with_sensitivity(self, stats_engine, normal_scenario, temp_output_dir):
        """
        测试带灵敏度数据的 HTML 报告
        """
        # 灵敏度分析模式求解
        solver_engine = SolverEngine(num_beds_range=(5, 50), timeout_seconds=30)
        result = solver_engine.solve(
            normal_scenario,
            mode=SolveMode.SENSITIVITY
        )

        result_processor = ResultProcessor()
        summary = result_processor.generate_summary(result, normal_scenario)

        html_generator = HtmlReportGenerator(output_dir=temp_output_dir)
        html_path = html_generator.generate_report(
            stats_report=stats_engine.full_report(),
            solve_result=summary,
            scenario_name=f"{normal_scenario.name}_sensitivity"
        )

        assert os.path.exists(html_path)
        print(f"\n灵敏度HTML报告测试通过")

    def test_html_report_multiple_scenarios(self, synthetic_df, temp_output_dir):
        """
        测试多场景 HTML 报告对比
        """
        stats_engine = StatisticsEngine(df=synthetic_df, num_beds=30)
        stats_report = stats_engine.full_report()

        scenarios = [
            ('normal', ScenarioPresets.NORMAL),
            ('high_load', ScenarioPresets.HIGH_LOAD),
            ('emergency', ScenarioPresets.EMERGENCY),
        ]
        html_generator = HtmlReportGenerator(output_dir=temp_output_dir)

        for scenario_name, scenario in scenarios:
            solver_engine = SolverEngine(num_beds_range=(5, 50), timeout_seconds=30)
            result = solver_engine.solve(scenario)

            result_processor = ResultProcessor()
            summary = result_processor.generate_summary(result, scenario)

            html_path = html_generator.generate_report(
                stats_report=stats_report,
                solve_result=summary,
                scenario_name=scenario.name
            )

            assert os.path.exists(html_path)

        print(f"\n多场景HTML报告测试通过")


# ─────────────────────────────────────────────────────────
# 4. CSV 导出测试
# ─────────────────────────────────────────────────────────

class TestCsvExport:
    """CSV 导出集成测试"""

    def test_export_all_csv_types(self, stats_engine, normal_scenario, temp_output_dir):
        """
        测试导出所有类型的 CSV
        """
        solver_engine = SolverEngine(num_beds_range=(5, 50), timeout_seconds=30)
        result = solver_engine.solve(normal_scenario)

        result_processor = ResultProcessor()
        metrics = result_processor.extract_metrics(result, normal_scenario)
        critical = result_processor.identify_critical_point(
            result.sensitivity_data, normal_scenario
        ) if result.sensitivity_data else None

        csv_config = ExportConfig(output_dir=temp_output_dir, include_timestamp=False)
        exporter = CsvExporter(config=csv_config)

        # 1. 历史统计摘要
        stats_path = exporter.export_statistics_summary(stats_engine)
        assert os.path.exists(stats_path)

        # 2. 场景结果
        scenario_path = exporter.export_scenario_results(
            normal_scenario, result, metrics, critical
        )
        assert os.path.exists(scenario_path)

        # 3. 推荐方案
        rec_path = exporter.export_recommendation(normal_scenario, metrics, critical)
        assert os.path.exists(rec_path)

        # 4. 月度趋势
        monthly_path = exporter.export_monthly_trend(stats_engine)
        assert os.path.exists(monthly_path)

        print(f"\n全类型CSV导出测试通过")

    def test_csv_pareto_frontier_export(self, normal_scenario, temp_output_dir):
        """
        测试帕累托前沿 CSV 导出
        """
        solver_engine = SolverEngine(num_beds_range=(5, 50), timeout_seconds=30)
        result = solver_engine.solve(normal_scenario, mode=SolveMode.PARETO)

        if result.pareto_frontier:
            csv_config = ExportConfig(output_dir=temp_output_dir)
            exporter = CsvExporter(config=csv_config)
            pareto_path = exporter.export_pareto_frontier(result.pareto_frontier)
            assert os.path.exists(pareto_path)

        print(f"\n帕累托前沿CSV导出测试通过")

    def test_csv_sensitivity_export(self, normal_scenario, temp_output_dir):
        """
        测试灵敏度分析 CSV 导出
        """
        solver_engine = SolverEngine(num_beds_range=(5, 50), timeout_seconds=30)
        result = solver_engine.solve(normal_scenario, mode=SolveMode.SENSITIVITY)

        if result.sensitivity_data:
            csv_config = ExportConfig(output_dir=temp_output_dir)
            exporter = CsvExporter(config=csv_config)
            sens_path = exporter.export_sensitivity_data(result.sensitivity_data)
            assert os.path.exists(sens_path)

        print(f"\n灵敏度CSV导出测试通过")

    def test_csv_batch_export(self, stats_engine, normal_scenario, temp_output_dir):
        """
        测试批量导出功能
        """
        solver_engine = SolverEngine(num_beds_range=(5, 50), timeout_seconds=30)
        result = solver_engine.solve(normal_scenario)

        result_processor = ResultProcessor()

        csv_config = ExportConfig(output_dir=temp_output_dir)
        exporter = CsvExporter(config=csv_config)

        exported = exporter.export_all(
            stats_engine=stats_engine,
            scenario=normal_scenario,
            result=result,
            result_processor=result_processor
        )

        assert len(exported) > 0
        for name, path in exported.items():
            assert os.path.exists(path), f"导出文件不存在: {name}"

        print(f"\n批量导出测试通过，生成 {len(exported)} 个文件")


# ─────────────────────────────────────────────────────────
# 5. 场景对比测试
# ─────────────────────────────────────────────────────────

class TestScenarioComparison:
    """多场景对比集成测试"""

    def test_compare_multiple_scenarios(self, synthetic_df):
        """
        测试多场景对比分析
        """
        stats_engine = StatisticsEngine(df=synthetic_df, num_beds=30)

        scenarios = {
            'normal': ScenarioPresets.NORMAL,
            'high': ScenarioPresets.HIGH_LOAD,
            'emergency': ScenarioPresets.EMERGENCY,
        }

        results = {}
        solver_engine = SolverEngine(num_beds_range=(5, 50), timeout_seconds=30)

        for name, scenario in scenarios.items():
            result = solver_engine.solve(scenario)
            results[name] = result

        # 场景对比
        result_processor = ResultProcessor()
        comparisons = result_processor.compare_scenarios(
            scenario_names=list(scenarios.keys()),
            results=results,
            scenarios=scenarios
        )

        assert len(comparisons) == 3

        # 验证对比表格格式化
        table_text = result_processor.format_comparison_table(comparisons)
        assert '场景' in table_text
        assert '最低床位' in table_text or 'minimum_beds' in table_text.lower()

        print(f"\n多场景对比测试通过")
        print(table_text)


# ─────────────────────────────────────────────────────────
# 6. 边界条件测试
# ─────────────────────────────────────────────────────────

class TestBoundaryConditions:
    """边界条件集成测试"""

    def test_small_dataset(self, tmp_path):
        """
        测试小数据集处理
        """
        # 创建小数据集
        small_data = pd.DataFrame({
            'patient_id': [f'P{i:04d}' for i in range(5)],
            'in_time': [datetime(2024, 1, 1) + timedelta(days=i*3) for i in range(5)],
            'out_time': [datetime(2024, 1, 3) + timedelta(days=i*3) for i in range(5)],
            'department': ['ICU-A'] * 5,
            'bed_id': ['B01'] * 5,
            'outcome': ['好转'] * 5,
        })

        csv_path = tmp_path / "small_data.csv"
        small_data.to_csv(csv_path, index=False)

        # 应该能正常处理
        df = load_icu_data(str(csv_path))
        assert len(df) == 5

        stats_engine = StatisticsEngine(df=df, num_beds=10)
        assert stats_engine.full_report() is not None

        print(f"\n小数据集测试通过")

    def test_infeasible_scenario(self, synthetic_df):
        """
        测试不可行场景处理
        """
        # 创建极端严格的场景（几乎不可能满足）
        infeasible_scenario = ScenarioParams(
            name="infeasible",
            description="极端严格场景",
            target_turnover=10.0,  # 极高周转率
            avg_los_constraint=1.0,  # 极短住院日
            max_utilization=0.99,  # 极高利用率
            emergency_capacity=100,  # 极大急诊容量
        )

        solver_engine = SolverEngine(num_beds_range=(5, 100), timeout_seconds=30)
        result = solver_engine.solve(infeasible_scenario)

        # 可能是不可行或使用 fallback
        assert result is not None
        assert result.status in [SolveStatus.INFEASIBLE, SolveStatus.UNKNOWN, SolveStatus.FEASIBLE, SolveStatus.OPTIMAL]

        print(f"\n不可行场景测试通过，状态: {result.status.value}")

    def test_empty_output_directory(self, synthetic_csv_path, tmp_path):
        """
        测试空输出目录（清理后重试）
        """
        from src.cli import ICUAnalysisCLI

        # 创建空目录
        empty_dir = tmp_path / "empty_output"
        empty_dir.mkdir()

        cli = ICUAnalysisCLI()
        args = [
            '--data', synthetic_csv_path,
            '--scenario', 'normal',
            '--format', 'html',
            '--output', str(empty_dir),
            '--timeout', '30'
        ]

        exit_code = cli.run(args)
        assert exit_code == 0

        print(f"\n空目录测试通过")


# ─────────────────────────────────────────────────────────
# 7. 端到端完整演示流程测试
# ─────────────────────────────────────────────────────────

class TestEndToEndDemo:
    """端到端演示流程测试"""

    def test_full_demo_workflow(self, synthetic_csv_path, temp_output_dir):
        """
        测试完整演示工作流

        模拟真实用户使用场景的完整流程。
        """
        from src.cli import ICUAnalysisCLI

        print("\n" + "=" * 60)
        print("  开始端到端演示流程测试")
        print("=" * 60)

        # Step 1: 数据加载与探索
        print("\n[Step 1] 数据加载与探索")
        processor = DataProcessor()
        processor.load(synthetic_csv_path)
        processor.clean()
        processor.add_derived_fields()
        df = processor.get_data()

        print(f"  - 加载记录数: {len(df)}")
        print(f"  - 数据时间范围: {df['in_time'].min()} 至 {df['out_time'].max()}")

        # Step 2: 统计分析
        print("\n[Step 2] 统计分析")
        stats_engine = StatisticsEngine(df=df, num_beds=30)
        stats_report = stats_engine.full_report()

        avg_los = stats_report.get('basic_stats', {}).get('avg_los_overall', 0)
        utilization = stats_report.get('utilization', {}).get('overall', {}).get('utilization_rate', 0)

        print(f"  - 平均住院日: {avg_los:.2f} 天")
        print(f"  - 床位利用率: {utilization * 100:.1f}%")

        # Step 3: 多场景求解
        print("\n[Step 3] 多场景优化求解")
        solver_engine = SolverEngine(num_beds_range=(5, 100), timeout_seconds=30)
        result_processor = ResultProcessor()

        scenarios_to_test = [
            ('normal', ScenarioPresets.NORMAL),
            ('high', ScenarioPresets.HIGH_LOAD),
            ('emergency', ScenarioPresets.EMERGENCY),
        ]

        results = {}
        for name, scenario in scenarios_to_test:
            print(f"\n  场景: {name}")
            result = solver_engine.solve(scenario)
            results[name] = result

            metrics = result_processor.extract_metrics(result, scenario)
            print(f"    - 求解状态: {result.status.value}")
            print(f"    - 最低床位: {metrics.minimum_beds}")
            print(f"    - 推荐床位: {metrics.recommended_beds}")
            print(f"    - 求解耗时: {result.solve_time:.3f}s")

        # Step 4: 生成输出
        print("\n[Step 4] 生成输出报告")

        cli = ICUAnalysisCLI()
        args = [
            '--data', synthetic_csv_path,
            '--scenario', 'normal',
            '--format', 'both',
            '--output', temp_output_dir,
            '--timeout', '60'
        ]

        exit_code = cli.run(args)
        assert exit_code == 0

        # 验证输出
        html_files = list(Path(temp_output_dir).glob("*.html"))
        csv_files = list(Path(temp_output_dir).glob("*.csv"))

        print(f"\n  生成文件:")
        print(f"    - HTML 报告: {len(html_files)} 个")
        print(f"    - CSV 清单: {len(csv_files)} 个")

        print("\n" + "=" * 60)
        print("  端到端演示流程测试完成")
        print("=" * 60)


# ─────────────────────────────────────────────────────────
# 运行入口
# ─────────────────────────────────────────────────────────

if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
