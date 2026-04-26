"""
ICU床位需求约束反演优化器 - HTML报告生成器

使用 Jinja2 模板生成完整的 HTML 分析报告，支持：
- 报告头部（项目名、数据时间范围）
- 关键发现摘要区块
- 床位-周转率曲线图嵌入
- 历史趋势图嵌入
- 各场景对比表格嵌入
- 建议区块（整改建议、下一步行动）

导出的 HtmlReportGenerator 类供 CLI 和主程序调用。

支持中文本地化输出。
"""

from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path
import os
import sys
import pandas as pd

from .visualizer import Visualizer
from .result_processor import ResultProcessor
from .emergency_queue import EmergencyQueueAnalyzer
from .i18n import t


@dataclass
class ReportData:
    """报告数据结构"""

    project_name: str = ""
    data_time_range: str = ""
    data_source: str = ""
    basic_stats: Dict[str, Any] = None
    key_findings: List[str] = None
    scenario_comparisons: List[Dict[str, Any]] = None
    recommendations: List[str] = None
    charts: Dict[str, str] = None  # chart_name -> echarts_option_json
    generated_by: str = ""
    generation_time: str = ""
    # 多院区支持
    has_multicampus: bool = False
    campus_reports: Dict[str, Any] = None  # 各院区报告
    campus_summary: Dict[str, Any] = None  # 院区汇总
    # 急诊-ICU联动分析支持
    has_emergency_queue: bool = False
    emergency_report: Dict[str, Any] = None  # 急诊队列分析报告

    def __post_init__(self):
        """初始化默认值（使用本地化字符串）"""
        if not self.project_name:
            self.project_name = t("app_name")
        if not self.generated_by:
            self.generated_by = f"{t('generated_by')} v1.0"
        if self.basic_stats is None:
            self.basic_stats = {}
        if self.key_findings is None:
            self.key_findings = []
        if self.scenario_comparisons is None:
            self.scenario_comparisons = []
        if self.recommendations is None:
            self.recommendations = []
        if self.charts is None:
            self.charts = {}
        if self.campus_reports is None:
            self.campus_reports = {}
        if self.campus_summary is None:
            self.campus_summary = {}
        if self.emergency_report is None:
            self.emergency_report = {}


class HtmlReportGenerator:
    """
    HTML报告生成器

    使用 Jinja2 模板生成完整的交互式 HTML 分析报告。
    """

    def __init__(
        self,
        template_dir: Optional[str] = None,
        output_dir: str = "output",
    ):
        """
        初始化报告生成器

        Args:
            template_dir: 模板目录路径，默认使用项目 templates/ 目录
            output_dir: 报告输出目录
        """
        if template_dir is None:
            # 默认为项目根目录的 templates/ 子目录
            current_dir = Path(__file__).parent.parent
            template_dir = str(current_dir / "templates")

        self.template_dir = template_dir
        self.output_dir = output_dir
        self.visualizer = Visualizer()
        self.result_processor = ResultProcessor()

        # 确保输出目录存在
        os.makedirs(output_dir, exist_ok=True)

    def generate_report(
        self,
        stats_report: Dict[str, Any],
        solve_result: Dict[str, Any],
        scenario_name: str = "normal",
        output_file: Optional[str] = None,
        icu_data: Optional[pd.DataFrame] = None,
        num_beds: int = 30,
    ) -> str:
        """
        生成完整 HTML 报告

        Args:
            stats_report: 统计数据报告（StatisticsEngine.full_report() 输出）
            solve_result: 求解结果（ResultProcessor.generate_summary() 输出）
            scenario_name: 场景名称
            output_file: 输出文件路径（可选，默认输出到 output/ 目录）
            icu_data: ICU原始数据DataFrame（用于急诊-ICU联动分析）
            num_beds: ICU床位数（用于急诊队列分析）

        Returns:
            生成的报告文件路径
        """
        # 准备报告数据
        report_data = self._prepare_report_data(
            stats_report, solve_result, scenario_name
        )

        # 急诊-ICU联动分析
        if icu_data is not None and not icu_data.empty:
            emergency_report = self._analyze_emergency_queue(icu_data, num_beds)
            if emergency_report:
                report_data.has_emergency_queue = True
                report_data.emergency_report = emergency_report

        # 渲染 HTML
        html_content = self._render_html(report_data)

        # 保存文件
        if output_file is None:
            from datetime import datetime

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = os.path.join(
                self.output_dir, f"icu_report_{scenario_name}_{timestamp}.html"
            )

        with open(output_file, "w", encoding="utf-8") as f:
            f.write(html_content)

        return output_file

    def _prepare_report_data(
        self,
        stats_report: Dict[str, Any],
        solve_result: Dict[str, Any],
        scenario_name: str,
    ) -> ReportData:
        """准备报告数据"""
        from datetime import datetime

        # 基本统计信息
        basic_stats = stats_report.get("basic_stats", {})
        date_range = basic_stats.get("date_range", {})

        # 数据时间范围
        start_date = date_range.get("start", t("na"))
        end_date = date_range.get("end", t("na"))
        if start_date and end_date:
            # 格式化日期
            try:
                start_str = start_date[:10] if len(start_date) > 10 else start_date
                end_str = end_date[:10] if len(end_date) > 10 else end_date
                data_time_range = f"{start_str} 至 {end_str}"
            except Exception:
                data_time_range = f"{start_date} 至 {end_date}"
        else:
            data_time_range = t("unknown")

        # 关键发现
        key_findings = self._extract_key_findings(stats_report, solve_result)

        # 场景对比
        scenario_comparisons = self._prepare_scenario_comparisons(solve_result)

        # 建议
        recommendations = self._generate_recommendations(solve_result, scenario_name)

        # 生成图表配置
        charts = self._generate_charts(stats_report, solve_result, scenario_name)

        report_data = ReportData(
            project_name=t("app_name"),
            data_time_range=data_time_range,
            data_source=stats_report.get("data_source", t("data_source")),
            basic_stats=basic_stats,
            key_findings=key_findings,
            scenario_comparisons=scenario_comparisons,
            recommendations=recommendations,
            charts=charts,
            generated_by=f"{t('generated_by')} v1.0",
            generation_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )

        return report_data

    def _extract_key_findings(
        self,
        stats_report: Dict[str, Any],
        solve_result: Dict[str, Any],
    ) -> List[str]:
        """提取关键发现"""
        findings = []

        # 基本统计发现
        basic_stats = stats_report.get("basic_stats", {})
        avg_los = basic_stats.get("avg_los_overall")
        if avg_los:
            findings.append(f"{t('metric.avg_los')}: {avg_los:.1f} {t('unit.days')}")

        # 周转率发现
        turnover_data = stats_report.get("turnover", {})
        turnover_overall = turnover_data.get("overall", {})
        turnover_rate = turnover_overall.get("turnover_rate")
        if turnover_rate:
            findings.append(f"{t('metric.turnover_rate')}: {turnover_rate:.2f}")

        # 利用率发现
        util_data = stats_report.get("utilization", {})
        util_overall = util_data.get("overall", {})
        util_rate = util_overall.get("utilization_rate")
        if util_rate:
            util_pct = util_rate * 100 if util_rate <= 1 else util_rate
            findings.append(f"{t('metric.utilization_rate')}: {util_pct:.1f}%")

        # 求解结果发现
        metrics = solve_result.get("metrics", {})
        recommended_beds = metrics.get("recommended_beds")
        if recommended_beds:
            safety_margin = metrics.get("safety_margin", 0)
            findings.append(
                f"{t('metric.recommended_beds')}: {recommended_beds} {t('unit.beds')}"
                + (
                    f" ({t('metric.safety_margin')}: {safety_margin})"
                    if safety_margin
                    else ""
                )
            )

        # 临界点发现
        critical_point = solve_result.get("critical_point")
        if critical_point and critical_point.get("is_critical"):
            beds = critical_point.get("beds")
            findings.append(
                f"{t('chart.critical_point')}: {t('metric.total_beds')} {beds} {t('unit.beds')}"
            )

        return findings

    def _prepare_scenario_comparisons(
        self,
        solve_result: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """准备场景对比数据"""
        comparisons = []

        # 从求解结果提取场景对比信息
        scenario_info = solve_result.get("scenario", {})
        metrics = solve_result.get("metrics", {})

        scenario_name = scenario_info.get("name", "normal")
        scenario_desc = t(f"scenario.description.{scenario_name}")

        comparisons.append(
            {
                "scenario_name": scenario_name,
                "scenario_desc": scenario_desc,
                "minimum_beds": metrics.get("minimum_beds", 0),
                "recommended_beds": metrics.get("recommended_beds", 0),
                "expected_utilization": metrics.get("expected_utilization", "0%"),
                "expected_turnover": metrics.get("expected_turnover", 0),
                "avg_los": metrics.get("avg_los", 0),
                "feasibility": solve_result.get("status") in ["optimal", "feasible"],
            }
        )

        return comparisons

    def _generate_recommendations(
        self,
        solve_result: Dict[str, Any],
        scenario_name: str,
    ) -> List[str]:
        """生成建议"""
        recommendations = []

        metrics = solve_result.get("metrics", {})
        recommended_beds = metrics.get("recommended_beds", 0)
        safety_margin = metrics.get("safety_margin", 0)

        if recommended_beds > 0:
            recommendations.append(
                t(
                    "recommend.bed_allocation",
                    beds=recommended_beds,
                    scenario=scenario_name,
                )
            )

            if safety_margin > 0:
                recommendations.append(
                    t("recommend.safety_margin", margin=safety_margin)
                )

            expected_util = metrics.get("expected_utilization", "0%")
            recommendations.append(
                t("recommend.utilization_control", util=expected_util)
            )

        # 基于状态的建议
        status = solve_result.get("status", "unknown")
        if status in ["infeasible", "unknown"]:
            recommendations.append(t("recommend.relax_constraints"))
            warnings = solve_result.get("warnings", [])
            if warnings:
                for warning in warnings[:2]:  # 只显示前两条警告
                    recommendations.append(f"警告: {warning}")

        return recommendations

    def _analyze_emergency_queue(
        self,
        icu_data: pd.DataFrame,
        num_beds: int = 30,
    ) -> Dict[str, Any]:
        """
        分析急诊-ICU联动

        Args:
            icu_data: ICU原始数据DataFrame
            num_beds: ICU床位数

        Returns:
            急诊队列分析报告
        """
        try:
            analyzer = EmergencyQueueAnalyzer(df=icu_data, num_beds=num_beds)
            analyzer.analyze()
            return analyzer.full_report()
        except Exception:
            return None

    def _generate_charts(
        self,
        stats_report: Dict[str, Any],
        solve_result: Dict[str, Any],
        scenario_name: str,
    ) -> Dict[str, str]:
        """生成图表配置"""
        charts = {}

        # 1. 床位-周转率曲线（来自灵敏度分析）
        sensitivity_data = solve_result.get("sensitivity_data")
        if sensitivity_data:
            critical_point = solve_result.get("critical_point")
            chart_option = self.visualizer.generate_bed_turnover_chart(
                sensitivity_data,
                scenario_name=scenario_name,
                critical_point=critical_point,
            )
            charts["bed_turnover"] = chart_option

        # 2. 历史趋势图 - 利用率时序
        util_by_month = stats_report.get("utilization", {}).get("by_month", {})
        if util_by_month:
            chart_option = self.visualizer.generate_utilization_trend_chart(
                util_by_month,
                scenario_name=f"{scenario_name}_utilization",
            )
            charts["utilization_trend"] = chart_option

        # 3. 住院日分布直方图
        los_dist = stats_report.get("avg_los", {}).get("distribution", {})
        if los_dist:
            chart_option = self.visualizer.generate_los_distribution_chart(
                los_dist,
                scenario_name=f"{scenario_name}_los",
            )
            charts["los_distribution"] = chart_option

        # 4. 入出科人数对比
        trend = stats_report.get("trend", {})
        monthly_stats = trend.get("monthly", [])
        if monthly_stats:
            chart_option = self.visualizer.generate_admissions_discharges_chart(
                monthly_stats,
                scenario_name=f"{scenario_name}_admissions",
            )
            charts["admissions_discharges"] = chart_option

        # 5. 季节性雷达图
        if len(monthly_stats) >= 4:
            chart_option = self.visualizer.generate_seasonality_radar_chart(
                monthly_stats,
                scenario_name=f"{scenario_name}_seasonality",
            )
            charts["seasonality"] = chart_option

        # 6. 帕累托前沿图
        pareto_data = solve_result.get("pareto_frontier")
        if pareto_data:
            chart_option = self.visualizer.generate_pareto_chart(
                pareto_data,
                scenario_name="pareto",
            )
            charts["pareto"] = chart_option

        # 7. 灵敏度分析图
        if sensitivity_data:
            chart_option = self.visualizer.generate_sensitivity_chart(
                sensitivity_data,
                scenario_name=f"{scenario_name}_sensitivity",
            )
            charts["sensitivity"] = chart_option

        # 8. 成本敏感性曲线
        if sensitivity_data:
            chart_option = self.visualizer.generate_cost_sensitivity_curve(
                sensitivity_data,
                scenario_name=f"{scenario_name}_cost",
            )
            charts["cost_sensitivity"] = chart_option

        # 9. 在院患者预测区间图
        if len(monthly_stats) >= 2:
            chart_option = self.visualizer.generate_inpatient_prediction_interval_chart(
                monthly_stats,
                scenario_name=f"{scenario_name}_prediction",
            )
            charts["prediction_interval"] = chart_option

        # 10. 多因素敏感性Tornado图
        # 构建灵敏度因素数据
        tornado_factors = self._build_tornado_factors(solve_result)
        if tornado_factors:
            chart_option = self.visualizer.generate_tornado_chart(
                tornado_factors,
                scenario_name=f"{scenario_name}_tornado",
            )
            charts["tornado"] = chart_option

        # 11. 约束边际值柱状图
        marginal_improvements = solve_result.get("marginal_improvements", [])
        if marginal_improvements:
            chart_option = self.visualizer.generate_marginal_improvement_chart(
                marginal_improvements,
                scenario_name=f"{scenario_name}_marginal",
            )
            charts["marginal_improvement"] = chart_option

        return charts

    def _build_tornado_factors(
        self,
        solve_result: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """
        构建Tornado图所需的多因素灵敏度数据

        Args:
            solve_result: 求解结果

        Returns:
            灵敏度因素列表
        """
        factors = []

        # 从full_sensitivity_data中提取LOS灵敏度信息
        full_sens = solve_result.get("full_sensitivity_data", {})
        if not full_sens:
            # 如果没有完整灵敏度数据，使用默认因素
            factors = [
                {
                    "factor_name": "平均住院日",
                    "base_value": 7.0,
                    "min_impact": 18,  # LOS=5天时所需床位
                    "max_impact": 32,  # LOS=10天时所需床位
                },
                {
                    "factor_name": "床位利用率上限",
                    "base_value": 0.85,
                    "min_impact": 20,  # 利用率上限90%时
                    "max_impact": 35,  # 利用率上限75%时
                },
                {
                    "factor_name": "目标周转率",
                    "base_value": 2.5,
                    "min_impact": 18,  # 周转率2.0
                    "max_impact": 30,  # 周转率3.5
                },
                {
                    "factor_name": "急诊入口容量",
                    "base_value": 5,
                    "min_impact": 22,  # 容量3
                    "max_impact": 28,  # 容量8
                },
                {
                    "factor_name": "医护比约束",
                    "base_value": 1.0,
                    "min_impact": 20,  # 宽松
                    "max_impact": 30,  # 严格
                },
            ]
        else:
            # 使用实际灵敏度数据
            los_sens = full_sens.get("los_sensitivity", [])
            if los_sens:
                feasible_los = [
                    item["los_constraint"] for item in los_sens if item.get("feasible")
                ]
                if feasible_los:
                    factors.append(
                        {
                            "factor_name": "平均住院日",
                            "base_value": 7.0,
                            "min_impact": min(feasible_los) * 3,  # 简化估算
                            "max_impact": max(feasible_los) * 4,
                        }
                    )

            # 从边际改善数据估算床位利用率影响
            marginals = full_sens.get("marginal_improvements", [])
            if marginals:
                max_improvement = max(
                    (m.get("utilization_change", 0) for m in marginals), default=0
                )
                if max_improvement > 0:
                    factors.append(
                        {
                            "factor_name": "床位利用率",
                            "base_value": 0.85,
                            "min_impact": 25 - int(max_improvement / 2),
                            "max_impact": 25 + int(max_improvement / 2),
                        }
                    )

            # 添加目标周转率因素（基于场景参数）
            scenario_info = solve_result.get("scenario", {})
            target_turnover = scenario_info.get("target_turnover", 2.5)
            factors.append(
                {
                    "factor_name": "目标周转率",
                    "base_value": target_turnover,
                    "min_impact": int(25 - (target_turnover - 2.0) * 10),
                    "max_impact": int(25 + (3.5 - target_turnover) * 10),
                }
            )

        # 如果仍然没有数据，使用默认值
        if not factors:
            factors = [
                {
                    "factor_name": "平均住院日",
                    "base_value": 7.0,
                    "min_impact": 18,
                    "max_impact": 32,
                },
                {
                    "factor_name": "床位利用率上限",
                    "base_value": 0.85,
                    "min_impact": 20,
                    "max_impact": 35,
                },
                {
                    "factor_name": "目标周转率",
                    "base_value": 2.5,
                    "min_impact": 18,
                    "max_impact": 30,
                },
            ]

        return factors

    def _render_html(self, report_data: ReportData) -> str:
        """渲染 HTML 报告"""
        try:
            from jinja2 import Environment, FileSystemLoader, select_autoescape

            env = Environment(
                loader=FileSystemLoader(self.template_dir),
                autoescape=select_autoescape(["html", "xml"]),
            )

            template = env.get_template("report.html")
            html_content = template.render(
                project_name=report_data.project_name,
                data_time_range=report_data.data_time_range,
                data_source=report_data.data_source,
                basic_stats=report_data.basic_stats,
                key_findings=report_data.key_findings,
                scenario_comparisons=report_data.scenario_comparisons,
                recommendations=report_data.recommendations,
                charts=report_data.charts,
                generated_by=report_data.generated_by,
                generation_time=report_data.generation_time,
            )

        except ImportError:
            # Jinja2 未安装，使用内置简单模板
            html_content = self._render_html_fallback(report_data)

        return html_content

    def _render_html_fallback(self, report_data: ReportData) -> str:
        """Jinja2 不可用时的后备渲染"""
        charts_html = ""
        for chart_name, chart_option in (report_data.charts or {}).items():
            charts_html += f"""
        <div class="chart-section">
            <h3>{chart_name}</h3>
            <div id="chart_{chart_name}" style="width:100%;height:400px;"></div>
            <script>
                var chart_{chart_name} = echarts.init(document.getElementById('chart_{chart_name}'));
                chart_{chart_name}.setOption({chart_option});
            </script>
        </div>
        """

        findings_html = ""
        for finding in report_data.key_findings or []:
            findings_html += f"<li>{finding}</li>"

        recommendations_html = ""
        for rec in report_data.recommendations or []:
            recommendations_html += f"<li>{rec}</li>"

        comparisons_html = ""
        for comp in report_data.scenario_comparisons or []:
            status = (
                f"✓ {t('report.feasible')}"
                if comp.get("feasibility")
                else f"✗ {t('report.infeasible')}"
            )
            comparisons_html += f"""
            <tr>
                <td>{comp.get('scenario_name', '')}</td>
                <td>{comp.get('minimum_beds', 0)}</td>
                <td>{comp.get('recommended_beds', 0)}</td>
                <td>{comp.get('expected_utilization', '0%')}</td>
                <td>{comp.get('expected_turnover', 0)}</td>
                <td>{status}</td>
            </tr>
            """

        basic = report_data.basic_stats or {}

        # 多院区对比 section
        campus_section_html = ""
        if report_data.has_multicampus and report_data.campus_summary:
            campus_section_html = _render_campus_comparison_section(
                report_data.campus_summary
            )

        # 急诊-ICU联动分析 section
        emergency_section_html = ""
        if report_data.has_emergency_queue and report_data.emergency_report:
            emergency_section_html = _render_emergency_queue_section(
                report_data.emergency_report
            )

        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{report_data.project_name} - {t('report.title')}</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; line-height: 1.6; color: #333; background: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #5470c6 0%, #91cc75 100%); color: white; padding: 40px; border-radius: 10px; margin-bottom: 30px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }}
        .header h1 {{ font-size: 2em; margin-bottom: 10px; }}
        .header .meta {{ opacity: 0.9; font-size: 0.9em; }}
        .card {{ background: white; border-radius: 8px; padding: 25px; margin-bottom: 20px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .card h2 {{ color: #5470c6; border-bottom: 2px solid #5470c6; padding-bottom: 10px; margin-bottom: 20px; font-size: 1.3em; }}
        .card h3 {{ color: #333; margin: 15px 0 10px; font-size: 1.1em; }}
        .info-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin: 20px 0; }}
        .info-item {{ background: #f8f9fa; padding: 15px; border-radius: 5px; border-left: 4px solid #5470c6; }}
        .info-item .label {{ color: #666; font-size: 0.85em; margin-bottom: 5px; }}
        .info-item .value {{ font-size: 1.4em; font-weight: bold; color: #333; }}
        ul {{ padding-left: 25px; }}
        li {{ margin: 8px 0; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th {{ background: #5470c6; color: white; padding: 12px; text-align: left; }}
        td {{ padding: 10px 12px; border-bottom: 1px solid #eee; }}
        tr:hover {{ background: #f8f9fa; }}
        .chart-section {{ margin: 30px 0; }}
        .chart-section h3 {{ color: #5470c6; margin-bottom: 15px; }}
        .chart-container {{ border: 1px solid #eee; border-radius: 8px; padding: 15px; background: white; }}
        .recommendations {{ background: #fff8e1; border-left: 4px solid #fac858; padding: 15px; margin: 15px 0; border-radius: 0 5px 5px 0; }}
        .recommendations li {{ color: #666; }}
        .footer {{ text-align: center; padding: 20px; color: #999; font-size: 0.85em; margin-top: 30px; }}
        .status-optimal {{ color: #91cc75; font-weight: bold; }}
        .status-infeasible {{ color: #ee6666; font-weight: bold; }}
        @media (max-width: 768px) {{ .info-grid {{ grid-template-columns: 1fr; }} }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{report_data.project_name}</h1>
            <div class="meta">
                <p>{t('data_time_range')}: {report_data.data_time_range}</p>
                <p>{t('data_source')}: {report_data.data_source}</p>
                <p>{t('generation_time')}: {report_data.generation_time}</p>
            </div>
        </div>

        <div class="card">
            <h2>📊 {t('report.key_metrics')}</h2>
            <div class="info-grid">
                <div class="info-item">
                    <div class="label">{t('metric.total_admissions')}</div>
                    <div class="value">{basic.get('total_admissions', t('na'))}</div>
                </div>
                <div class="info-item">
                    <div class="label">{t('metric.total_beds')}</div>
                    <div class="value">{basic.get('total_beds', t('na'))}</div>
                </div>
                <div class="info-item">
                    <div class="label">{t('metric.avg_los')}</div>
                    <div class="value">{basic.get('avg_los_overall', t('na'))} {t('unit.days')}</div>
                </div>
                <div class="info-item">
                    <div class="label">{t('metric.max_los')}</div>
                    <div class="value">{basic.get('max_los', t('na'))} {t('unit.days')}</div>
                </div>
            </div>
        </div>

        <div class="card">
            <h2>🔍 {t('report.key_findings')}</h2>
            <ul>
                {findings_html or f'<li>{t("none")}</li>'}
            </ul>
        </div>

        <div class="card">
            <h2>📈 {t('report.scenario_analysis')}</h2>
            <table>
                <thead>
                    <tr>
                        <th>{t('table.scenario')}</th>
                        <th>{t('table.minimum_beds')}</th>
                        <th>{t('table.recommended_beds')}</th>
                        <th>{t('table.expected_utilization')}</th>
                        <th>{t('table.expected_turnover')}</th>
                        <th>{t('table.status')}</th>
                    </tr>
                </thead>
                <tbody>
                    {comparisons_html or f'<tr><td colspan="6">{t("none")}</td></tr>'}
                </tbody>
            </table>
        </div>

        {campus_section_html}

        {emergency_section_html}

        <div class="card">
            <h2>💡 {t('report.recommendations')}</h2>
            <div class="recommendations">
                <ul>
                    {recommendations_html or f'<li>{t("none")}</li>'}
                </ul>
            </div>
        </div>

        <div class="card">
            <h2>📉 {t('report.analysis_charts')}</h2>
            {charts_html or f'<p>{t("none")}</p>'}
        </div>

        <div class="footer">
            <p>{report_data.generated_by}</p>
            <p>本报告由系统自动生成，仅供决策参考</p>
        </div>
    </div>
</body>
</html>"""

        return html

    def export_to_pdf(
        self,
        html_file: str,
        output_file: Optional[str] = None,
    ) -> str:
        """
        将 HTML 报告导出为 PDF

        Args:
            html_file: HTML 报告文件路径
            output_file: 输出 PDF 文件路径（可选，默认输出到 output/ 目录）

        Returns:
            生成的 PDF 文件路径
        """
        try:
            from weasyprint import HTML, CSS
        except ImportError:
            raise ImportError(
                "weasyprint 未安装。请运行: pip install weasyprint>=60.0\n"
                "注意：weasyprint 需要系统依赖（cairo、pango、gdk-pixbuf），"
                "在 Windows 上建议使用预编译包或 Docker 环境。"
            )

        if output_file is None:
            from datetime import datetime

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            # 替换 HTML 文件扩展名为 .pdf
            base_name = os.path.splitext(os.path.basename(html_file))[0]
            output_file = os.path.join(self.output_dir, f"{base_name}_{timestamp}.pdf")

        try:
            # 定义中文支持的 CSS
            chinese_css = CSS(string="""
                @page {
                    size: A4;
                    margin: 2cm;
                    @top-center {
                        content: "ICU床位需求分析报告";
                        font-size: 9pt;
                        color: #666;
                    }
                    @bottom-center {
                        content: "第 " counter(page) " 页，共 " counter(pages) " 页";
                        font-size: 9pt;
                        color: #999;
                    }
                }
                body {
                    font-family: "Microsoft YaHei", "PingFang SC", "Hiragino Sans GB",
                                 "Heiti SC", "Segoe UI", sans-serif;
                    font-size: 10pt;
                    line-height: 1.6;
                    color: #333;
                }
                .header {
                    background: linear-gradient(135deg, #5470c6 0%, #91cc75 100%);
                    color: white;
                    padding: 30px;
                    border-radius: 8px;
                    margin-bottom: 20px;
                }
                .header h1 {
                    font-size: 1.8em;
                    margin-bottom: 8px;
                }
                .header .meta {
                    opacity: 0.9;
                    font-size: 0.85em;
                }
                .card {
                    background: white;
                    border-radius: 6px;
                    padding: 18px;
                    margin-bottom: 15px;
                    box-shadow: 0 1px 3px rgba(0,0,0,0.1);
                    page-break-inside: avoid;
                }
                .card h2 {
                    color: #5470c6;
                    border-bottom: 2px solid #5470c6;
                    padding-bottom: 8px;
                    margin-bottom: 15px;
                    font-size: 1.2em;
                }
                .info-grid {
                    display: grid;
                    grid-template-columns: repeat(4, 1fr);
                    gap: 12px;
                    margin: 12px 0;
                }
                .info-item {
                    background: #f8f9fa;
                    padding: 12px;
                    border-radius: 4px;
                    border-left: 3px solid #5470c6;
                }
                .info-item .label {
                    color: #666;
                    font-size: 0.8em;
                    margin-bottom: 4px;
                }
                .info-item .value {
                    font-size: 1.3em;
                    font-weight: bold;
                    color: #333;
                }
                table {
                    width: 100%;
                    border-collapse: collapse;
                    margin: 12px 0;
                    font-size: 9pt;
                }
                th {
                    background: #5470c6;
                    color: white;
                    padding: 10px 8px;
                    text-align: left;
                }
                td {
                    padding: 8px 10px;
                    border-bottom: 1px solid #eee;
                }
                .chart-section {
                    page-break-inside: avoid;
                    margin: 20px 0;
                }
                .recommendations {
                    background: #fff8e1;
                    border-left: 4px solid #fac858;
                    padding: 12px;
                    margin: 12px 0;
                    border-radius: 0 4px 4px 0;
                }
                .footer {
                    text-align: center;
                    padding: 15px;
                    color: #999;
                    font-size: 0.8em;
                    margin-top: 20px;
                }
            """)

            # 转换 HTML 为 PDF
            html_doc = HTML(filename=html_file)
            html_doc.write_pdf(
                output_file,
                stylesheets=[chinese_css],
                optimize_images=True,
            )

            return output_file

        except Exception as e:
            raise RuntimeError(f"PDF 导出失败: {str(e)}")

    def generate_report_and_pdf(
        self,
        stats_report: Dict[str, Any],
        solve_result: Dict[str, Any],
        scenario_name: str = "normal",
        output_file: Optional[str] = None,
        icu_data: Optional[pd.DataFrame] = None,
        num_beds: int = 30,
    ) -> Tuple[str, Optional[str]]:
        """
        同时生成 HTML 报告和 PDF 文件

        Args:
            stats_report: 统计数据报告
            solve_result: 求解结果
            scenario_name: 场景名称
            output_file: 输出文件路径（可选）
            icu_data: ICU原始数据DataFrame
            num_beds: ICU床位数

        Returns:
            (HTML文件路径, PDF文件路径) 元组
        """
        from datetime import datetime

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        if output_file is None:
            output_file = os.path.join(
                self.output_dir, f"icu_report_{scenario_name}_{timestamp}.html"
            )

        # 生成 HTML 报告
        html_path = self.generate_report(
            stats_report=stats_report,
            solve_result=solve_result,
            scenario_name=scenario_name,
            output_file=output_file,
            icu_data=icu_data,
            num_beds=num_beds,
        )

        # 导出 PDF
        pdf_path = None
        try:
            pdf_path = self.export_to_pdf(html_path)
        except ImportError as e:
            print(f"警告: PDF 导出跳过 - {e}", file=sys.stderr)
        except Exception as e:
            print(f"警告: PDF 导出失败 - {e}", file=sys.stderr)

        return html_path, pdf_path

    def generate_from_analysis_result(
        self,
        stats_report: Dict[str, Any],
        solve_result: Dict[str, Any],
        scenario_name: str = "normal",
    ) -> str:
        """
        从分析结果生成报告的便捷方法

        Args:
            stats_report: 统计报告
            solve_result: 求解结果
            scenario_name: 场景名称

        Returns:
            报告文件路径
        """
        return self.generate_report(
            stats_report=stats_report,
            solve_result=solve_result,
            scenario_name=scenario_name,
        )

    def generate_multicampus_report(
        self,
        stats_report: Dict[str, Any],
        solve_result: Dict[str, Any],
        campus_reports: Dict[str, Any],
        campus_summary: Dict[str, Any],
        scenario_name: str = "normal",
        output_file: Optional[str] = None,
    ) -> str:
        """
        生成多院区 HTML 报告

        Args:
            stats_report: 总体统计数据报告
            solve_result: 求解结果
            campus_reports: 各院区报告字典 {campus_name: report}
            campus_summary: 院区汇总信息
            scenario_name: 场景名称
            output_file: 输出文件路径

        Returns:
            生成的报告文件路径
        """
        # 准备报告数据
        report_data = self._prepare_report_data(
            stats_report, solve_result, scenario_name
        )

        # 添加多院区数据
        report_data.has_multicampus = True
        report_data.campus_reports = campus_reports
        report_data.campus_summary = campus_summary

        # 渲染 HTML
        html_content = self._render_html(report_data)

        # 保存文件
        if output_file is None:
            from datetime import datetime

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = os.path.join(
                self.output_dir,
                f"icu_report_multicampus_{scenario_name}_{timestamp}.html",
            )

        with open(output_file, "w", encoding="utf-8") as f:
            f.write(html_content)

        return output_file


def create_html_report_generator(
    template_dir: Optional[str] = None,
    output_dir: str = "output",
) -> HtmlReportGenerator:
    """
    创建 HTML 报告生成器的便捷函数

    Args:
        template_dir: 模板目录
        output_dir: 输出目录

    Returns:
        HtmlReportGenerator 实例
    """
    return HtmlReportGenerator(
        template_dir=template_dir,
        output_dir=output_dir,
    )


def quick_generate_report(
    stats_report: Dict[str, Any],
    solve_result: Dict[str, Any],
    scenario_name: str = "normal",
    output_dir: str = "output",
) -> str:
    """
    快速生成报告的便捷函数

    Args:
        stats_report: 统计报告
        solve_result: 求解结果
        scenario_name: 场景名称
        output_dir: 输出目录

    Returns:
        报告文件路径
    """
    generator = create_html_report_generator(output_dir=output_dir)
    return generator.generate_from_analysis_result(
        stats_report=stats_report,
        solve_result=solve_result,
        scenario_name=scenario_name,
    )


def _render_campus_comparison_section(campus_summary: Dict[str, Any]) -> str:
    """
    渲染多院区对比 section HTML

    Args:
        campus_summary: 院区汇总信息

    Returns:
        HTML 字符串
    """
    # Import t here to avoid circular import issues
    from .i18n import t

    if not campus_summary:
        return ""

    campuses = campus_summary.get("campuses", [])
    if not campuses:
        return ""

    avg_los_by_campus = campus_summary.get("avg_los_overall", {})
    util_by_campus = campus_summary.get("utilization_by_campus", {})
    turnover_by_campus = campus_summary.get("turnover_by_campus", {})

    rows_html = ""
    for campus in campuses:
        avg_los = avg_los_by_campus.get(campus, t("na"))
        util = util_by_campus.get(campus, 0)
        turnover = turnover_by_campus.get(campus, 0)
        util_pct = util * 100 if isinstance(util, float) and util <= 1 else util

        rows_html += f"""
            <tr>
                <td>{campus}</td>
                <td>{avg_los if isinstance(avg_los, str) else f'{avg_los:.2f}'} {t('unit.days')}</td>
                <td>{util_pct:.1f}%</td>
                <td>{turnover:.2f}</td>
            </tr>
        """

    html = f"""
        <div class="card">
            <h2>🏥 {t('multicampus.title')}</h2>
            <table>
                <thead>
                    <tr>
                        <th>{t('table.campus')}</th>
                        <th>{t('metric.avg_los')}</th>
                        <th>{t('metric.utilization_rate')}</th>
                        <th>{t('metric.turnover_rate')}</th>
                    </tr>
                </thead>
                <tbody>
                    {rows_html}
                </tbody>
            </table>
            <div class="info-grid" style="margin-top: 20px;">
                <div class="info-item">
                    <div class="label">{t('metric.total_admissions')}</div>
                    <div class="value">{campus_summary.get('total_admissions', t('na'))}</div>
                </div>
                <div class="info-item">
                    <div class="label">{t('metric.total_beds')}</div>
                    <div class="value">{campus_summary.get('total_beds', t('na'))}</div>
                </div>
                <div class="info-item">
                    <div class="label">{t('multicampus.campus_count')}</div>
                    <div class="value">{campus_summary.get('campus_count', t('na'))}</div>
                </div>
            </div>
        </div>
    """
    return html


def _render_emergency_queue_section(emergency_report: Dict[str, Any]) -> str:
    """
    渲染急诊-ICU联动分析 section HTML

    Args:
        emergency_report: 急诊队列分析报告

    Returns:
        HTML 字符串
    """
    # Import t here to avoid circular import issues
    from .i18n import t

    if not emergency_report:
        return ""

    waiting_stats = emergency_report.get("waiting_time_stats", {})
    patient_stats = emergency_report.get("patient_stats", {})
    queue_stats = emergency_report.get("queue_stats", {})

    # 等待时间统计
    avg_waiting = waiting_stats.get("avg_waiting_time_hours", 0)
    median_waiting = waiting_stats.get("median_waiting_time_hours", 0)
    max_waiting = waiting_stats.get("max_waiting_time_hours", 0)
    p90_waiting = waiting_stats.get("p90_waiting_time_hours", 0)

    # 患者统计
    total_emergency = patient_stats.get("total_emergency_patients", 0)
    admitted = patient_stats.get("admitted_patients", 0)
    denied = patient_stats.get("denied_patients", 0)
    admission_rate = patient_stats.get("admission_rate", 0) * 100

    # 队列统计
    queue_occupancy = queue_stats.get("queue_occupancy_rate", 0) * 100
    daily_avg_queue = queue_stats.get("daily_avg_queue_size", 0)

    # 等待时间分布
    waiting_dist = emergency_report.get("waiting_time_distribution", {})
    dist_rows_html = ""
    for label, count in waiting_dist.items():
        dist_rows_html += f"""
            <tr>
                <td>{label}</td>
                <td>{count}</td>
            </tr>
        """

    html = f"""
        <div class="card">
            <h2>🚨 {t('emergency.title')}</h2>
            <div class="info-grid">
                <div class="info-item">
                    <div class="label">{t('emergency.avg_waiting_time')}</div>
                    <div class="value">{avg_waiting:.1f} {t('unit.hours')}</div>
                </div>
                <div class="info-item">
                    <div class="label">{t('emergency.median_waiting_time')}</div>
                    <div class="value">{median_waiting:.1f} {t('unit.hours')}</div>
                </div>
                <div class="info-item">
                    <div class="label">{t('emergency.max_waiting_time')}</div>
                    <div class="value">{max_waiting:.1f} {t('unit.hours')}</div>
                </div>
                <div class="info-item">
                    <div class="label">{t('emergency.p90_waiting_time')}</div>
                    <div class="value">{p90_waiting:.1f} {t('unit.hours')}</div>
                </div>
            </div>

            <h3 style="margin-top: 20px;">{t('emergency.patient_count')}</h3>
            <div class="info-grid">
                <div class="info-item">
                    <div class="label">{t('emergency.total_emergency_patients')}</div>
                    <div class="value">{total_emergency}</div>
                </div>
                <div class="info-item">
                    <div class="label">{t('emergency.admitted_patients')}</div>
                    <div class="value">{admitted}</div>
                </div>
                <div class="info-item">
                    <div class="label">{t('emergency.denied_patients')}</div>
                    <div class="value" style="color: {'#ee6666' if denied > 0 else '#333'}">{denied}</div>
                </div>
                <div class="info-item">
                    <div class="label">{t('emergency.admission_rate')}</div>
                    <div class="value" style="color: {'#91cc75' if admission_rate >= 80 else '#fac858'}">{admission_rate:.1f}%</div>
                </div>
            </div>

            <h3 style="margin-top: 20px;">{t('emergency.queue_occupancy')}</h3>
            <div class="info-grid">
                <div class="info-item">
                    <div class="label">{t('emergency.queue_occupancy')}</div>
                    <div class="value">{queue_occupancy:.1f}%</div>
                </div>
                <div class="info-item">
                    <div class="label">{t('emergency.daily_avg_queue')}</div>
                    <div class="value">{daily_avg_queue:.1f} {t('unit.person')}/{t('unit.day')}</div>
                </div>
            </div>

            <h3 style="margin-top: 20px;">{t('emergency.waiting_time_distribution')}</h3>
            <table>
                <thead>
                    <tr>
                        <th>{t('emergency.waiting_duration')}</th>
                        <th>{t('emergency.patient_count')}</th>
                    </tr>
                </thead>
                <tbody>
                    {dist_rows_html or f'<tr><td colspan="2">{t("none")}</td></tr>'}
                </tbody>
            </table>
        </div>
    """
    return html
