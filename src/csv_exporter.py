"""
ICU床位需求约束反演优化器 - CSV清单导出器

导出关键指标和场景分析结果为 CSV 格式，支持：
- 历史统计摘要 CSV 导出
- 场景分析结果 CSV 导出
- 帕累托前沿数据 CSV 导出
- 推荐方案 CSV 导出（含指标、假设、风险）

导出的 CsvExporter 类供 CLI 和报告模块调用。
"""

import csv
import os
from typing import Dict, List, Any, Optional
from dataclasses import dataclass

from .result_processor import (
    ResultProcessor,
    KeyMetrics,
    CriticalPoint,
    ScenarioComparison,
)
from .scenario_generator import ScenarioParams
from .solver import SolveResult
from .stats import StatisticsEngine


@dataclass
class ExportConfig:
    """导出配置"""

    output_dir: str = "output"
    include_timestamp: bool = True
    encoding: str = "utf-8-sig"  # UTF-8 with BOM for Excel compatibility


class CsvExporter:
    """
    CSV 清单导出器

    负责将分析结果导出为 CSV 格式，便于医院管理人员
    进行二次分析、归档和上报。
    """

    def __init__(self, config: Optional[ExportConfig] = None):
        """
        初始化 CSV 导出器

        Args:
            config: 导出配置，默认使用 ExportConfig()
        """
        self.config = config or ExportConfig()
        self._ensure_output_dir()

    def _ensure_output_dir(self) -> None:
        """确保输出目录存在"""
        os.makedirs(self.config.output_dir, exist_ok=True)

    def _get_filepath(self, filename: str) -> str:
        """
        生成输出文件路径

        Args:
            filename: 文件名

        Returns:
            完整文件路径
        """
        self._ensure_output_dir()
        if self.config.include_timestamp:
            from datetime import datetime

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            name, ext = os.path.splitext(filename)
            filename = f"{name}_{timestamp}{ext}"
        return os.path.join(self.config.output_dir, filename)

    def _write_csv(
        self,
        filepath: str,
        rows: List[Dict[str, Any]],
        fieldnames: Optional[List[str]] = None,
    ) -> str:
        """
        通用 CSV 写入方法

        Args:
            filepath: 文件路径
            rows: 行数据列表
            fieldnames: 字段名列表（可选，从第一行推断）

        Returns:
            写入的文件路径
        """
        if not rows:
            # 写入空文件（仅含表头）
            with open(filepath, "w", newline="", encoding=self.config.encoding) as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames or [])
                writer.writeheader()
            return filepath

        # 自动推断字段名
        if fieldnames is None:
            fieldnames = list(rows[0].keys())

        with open(filepath, "w", newline="", encoding=self.config.encoding) as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

        return filepath

    # ─────────────────────────────────────────────────────────
    # 1. 历史统计摘要 CSV 导出
    # ─────────────────────────────────────────────────────────

    def export_statistics_summary(
        self,
        stats_engine: StatisticsEngine,
        filepath: Optional[str] = None,
    ) -> str:
        """
        导出历史统计摘要 CSV

        包含：总入院人数、床位利用率、平均住院日、周转率等核心指标。

        Args:
            stats_engine: 统计引擎实例
            filepath: 输出文件路径（可选，自动生成）

        Returns:
            写入的文件路径
        """
        if filepath is None:
            filepath = self._get_filepath("statistics_summary.csv")

        full_report = stats_engine.full_report()

        rows = []

        # 基础统计
        basic = full_report.get("basic_stats", {})
        rows.append(
            {
                "指标类别": "基础统计",
                "指标名称": "总入院人数",
                "数值": basic.get("total_admissions", ""),
                "单位": "人",
                "备注": "",
            }
        )
        rows.append(
            {
                "指标类别": "基础统计",
                "指标名称": "ICU总床位数",
                "数值": basic.get("total_beds", ""),
                "单位": "张",
                "备注": "",
            }
        )
        rows.append(
            {
                "指标类别": "基础统计",
                "指标名称": "数据时间范围起始",
                "数值": str(basic.get("date_range", {}).get("start", "")),
                "单位": "",
                "备注": "",
            }
        )
        rows.append(
            {
                "指标类别": "基础统计",
                "指标名称": "数据时间范围结束",
                "数值": str(basic.get("date_range", {}).get("end", "")),
                "单位": "",
                "备注": "",
            }
        )

        # 住院日统计
        avg_los = full_report.get("avg_los", {})
        overall_los = avg_los.get("overall", {})
        if overall_los:
            rows.append(
                {
                    "指标类别": "平均住院日",
                    "指标名称": "总体平均住院日",
                    "数值": overall_los.get("overall", ""),
                    "单位": "天",
                    "备注": "",
                }
            )

        median_los = avg_los.get("median", {})
        if median_los:
            rows.append(
                {
                    "指标类别": "平均住院日",
                    "指标名称": "住院日中位数",
                    "数值": median_los.get("median", ""),
                    "单位": "天",
                    "备注": "",
                }
            )
            rows.append(
                {
                    "指标类别": "平均住院日",
                    "指标名称": "住院日P25",
                    "数值": median_los.get("p25", ""),
                    "单位": "天",
                    "备注": "",
                }
            )
            rows.append(
                {
                    "指标类别": "平均住院日",
                    "指标名称": "住院日P75",
                    "数值": median_los.get("p75", ""),
                    "单位": "天",
                    "备注": "",
                }
            )
            rows.append(
                {
                    "指标类别": "平均住院日",
                    "指标名称": "住院日P90",
                    "数值": median_los.get("p90", ""),
                    "单位": "天",
                    "备注": "",
                }
            )

        # 住院日分布
        los_dist = avg_los.get("distribution", {})
        for label, count in los_dist.items():
            rows.append(
                {
                    "指标类别": "住院日分布",
                    "指标名称": label,
                    "数值": count,
                    "单位": "人",
                    "备注": "",
                }
            )

        # 床位利用率
        util = full_report.get("utilization", {})
        overall_util = util.get("overall", {})
        if overall_util:
            util_rate = overall_util.get("utilization_rate", 0)
            rows.append(
                {
                    "指标类别": "床位利用率",
                    "指标名称": "总体床位利用率",
                    "数值": f"{util_rate * 100:.2f}" if util_rate else "",
                    "单位": "%",
                    "备注": "",
                }
            )

        monthly_util = util.get("by_month", {})
        for month, rate in monthly_util.items():
            rows.append(
                {
                    "指标类别": "床位利用率",
                    "指标名称": f"{month}床位利用率",
                    "数值": f"{rate * 100:.2f}" if rate else "",
                    "单位": "%",
                    "备注": "",
                }
            )

        # 周转率
        turnover = full_report.get("turnover", {})
        overall_turn = turnover.get("overall", {})
        if overall_turn:
            rows.append(
                {
                    "指标类别": "周转率",
                    "指标名称": "总体床位周转率",
                    "数值": overall_turn.get("turnover_rate", ""),
                    "单位": "次/床",
                    "备注": "",
                }
            )

        monthly_turn = turnover.get("by_month", {})
        for month, rate in monthly_turn.items():
            rows.append(
                {
                    "指标类别": "周转率",
                    "指标名称": f"{month}床位周转率",
                    "数值": rate if rate else "",
                    "单位": "次/床",
                    "备注": "",
                }
            )

        # 峰值统计
        peak = full_report.get("peak", {})
        if peak:
            rows.append(
                {
                    "指标类别": "峰值统计",
                    "指标名称": "单日最高在院人数",
                    "数值": peak.get("peak_count", ""),
                    "单位": "人",
                    "备注": f"峰值日期: {peak.get('peak_date', '')}",
                }
            )
            rows.append(
                {
                    "指标类别": "峰值统计",
                    "指标名称": "日均在院人数",
                    "数值": peak.get("avg_daily", ""),
                    "单位": "人",
                    "备注": "",
                }
            )

        # 趋势摘要
        trend = full_report.get("trend", {})
        summary = trend.get("summary", {})
        if summary:
            rows.append(
                {
                    "指标类别": "趋势摘要",
                    "指标名称": "平均住院日趋势",
                    "数值": summary.get("avg_los_overall", ""),
                    "单位": "天",
                    "备注": f"趋势: {summary.get('los_trend', '')}",
                }
            )
            rows.append(
                {
                    "指标类别": "趋势摘要",
                    "指标名称": "平均利用率趋势值",
                    "数值": (
                        f"{summary.get('avg_utilization', 0) * 100:.2f}"
                        if summary.get("avg_utilization")
                        else ""
                    ),
                    "单位": "%",
                    "备注": f"趋势: {summary.get('util_trend', '')}",
                }
            )
            rows.append(
                {
                    "指标类别": "趋势摘要",
                    "指标名称": "平均周转率趋势值",
                    "数值": summary.get("avg_turnover", ""),
                    "单位": "次/床",
                    "备注": f"趋势: {summary.get('turnover_trend', '')}",
                }
            )

        self._write_csv(
            filepath, rows, fieldnames=["指标类别", "指标名称", "数值", "单位", "备注"]
        )
        return filepath

    # ─────────────────────────────────────────────────────────
    # 2. 场景分析结果 CSV 导出
    # ─────────────────────────────────────────────────────────

    def export_scenario_results(
        self,
        scenario: ScenarioParams,
        result: SolveResult,
        metrics: KeyMetrics,
        critical_point: Optional[CriticalPoint],
        filepath: Optional[str] = None,
    ) -> str:
        """
        导出单个场景分析结果 CSV

        Args:
            scenario: 场景参数
            result: 求解结果
            metrics: 关键指标
            critical_point: 临界点信息（可选）
            filepath: 输出文件路径（可选）

        Returns:
            写入的文件路径
        """
        if filepath is None:
            safe_name = scenario.name.replace(" ", "_").replace("/", "_")
            filepath = self._get_filepath(f"scenario_{safe_name}_result.csv")

        rows = []

        # 场景参数区块
        rows.append(
            {
                "类别": "场景参数",
                "项目": "场景名称",
                "值": scenario.name,
                "说明": scenario.description,
            }
        )
        rows.append(
            {
                "类别": "场景参数",
                "项目": "目标周转率",
                "值": scenario.target_turnover,
                "说明": "次/床",
            }
        )
        rows.append(
            {
                "类别": "场景参数",
                "项目": "平均住院日上限",
                "值": scenario.avg_los_constraint,
                "说明": "天",
            }
        )
        rows.append(
            {
                "类别": "场景参数",
                "项目": "最大住院日上限",
                "值": scenario.max_los_constraint,
                "说明": "天",
            }
        )
        rows.append(
            {
                "类别": "场景参数",
                "项目": "床位利用率上限",
                "值": f"{scenario.max_utilization * 100:.1f}%",
                "说明": "",
            }
        )
        rows.append(
            {
                "类别": "场景参数",
                "项目": "急诊入口容量",
                "值": scenario.emergency_capacity,
                "说明": "人/天",
            }
        )
        rows.append(
            {
                "类别": "场景参数",
                "项目": "护患比",
                "值": scenario.nurse_to_patient_ratio,
                "说明": "1:X",
            }
        )

        # 求解结果区块
        rows.append(
            {
                "类别": "求解结果",
                "项目": "求解状态",
                "值": result.status.value if result.status else "unknown",
                "说明": "",
            }
        )
        rows.append(
            {"类别": "求解结果", "项目": "求解器", "值": result.solver_name, "说明": ""}
        )
        rows.append(
            {
                "类别": "求解结果",
                "项目": "求解耗时",
                "值": f"{result.solve_time:.3f}",
                "说明": "秒",
            }
        )
        rows.append(
            {
                "类别": "求解结果",
                "项目": "是否使用备用求解器",
                "值": "是" if result.fallback_used else "否",
                "说明": "",
            }
        )

        # 关键指标区块
        rows.append(
            {
                "类别": "关键指标",
                "项目": "最低所需床位",
                "值": metrics.minimum_beds,
                "说明": "张",
            }
        )
        rows.append(
            {
                "类别": "关键指标",
                "项目": "推荐配置床位",
                "值": metrics.recommended_beds,
                "说明": "张（含安全余量）",
            }
        )
        rows.append(
            {
                "类别": "关键指标",
                "项目": "安全余量床位",
                "值": metrics.safety_margin,
                "说明": "张",
            }
        )
        rows.append(
            {
                "类别": "关键指标",
                "项目": "安全余量比例",
                "值": f"{metrics.safety_margin_pct * 100:.1f}%",
                "说明": "",
            }
        )
        rows.append(
            {
                "类别": "关键指标",
                "项目": "预期利用率",
                "值": f"{metrics.expected_utilization * 100:.1f}%",
                "说明": "",
            }
        )
        rows.append(
            {
                "类别": "关键指标",
                "项目": "预期周转率",
                "值": metrics.expected_turnover,
                "说明": "次/床",
            }
        )
        rows.append(
            {
                "类别": "关键指标",
                "项目": "平均住院日",
                "值": metrics.avg_los,
                "说明": "天",
            }
        )
        rows.append(
            {
                "类别": "关键指标",
                "项目": "最大住院日",
                "值": metrics.max_los,
                "说明": "天",
            }
        )

        # 临界点区块
        if critical_point:
            rows.append(
                {
                    "类别": "临界点",
                    "项目": "临界床位数",
                    "值": critical_point.beds,
                    "说明": "张",
                }
            )
            rows.append(
                {
                    "类别": "临界点",
                    "项目": "利用率改善幅度",
                    "值": f"{critical_point.utilization_improvement:.1f}%",
                    "说明": "",
                }
            )
            rows.append(
                {
                    "类别": "临界点",
                    "项目": "是否为显著临界点",
                    "值": "是" if critical_point.is_critical else "否",
                    "说明": "",
                }
            )
            rows.append(
                {
                    "类别": "临界点",
                    "项目": "说明",
                    "值": critical_point.message,
                    "说明": "",
                }
            )

        # 警告信息
        if result.warnings:
            for i, warning in enumerate(result.warnings):
                rows.append(
                    {"类别": "警告", "项目": f"警告{i + 1}", "值": warning, "说明": ""}
                )

        self._write_csv(filepath, rows, fieldnames=["类别", "项目", "值", "说明"])
        return filepath

    def export_scenario_comparison(
        self,
        comparisons: List[ScenarioComparison],
        filepath: Optional[str] = None,
    ) -> str:
        """
        导出多场景对比 CSV

        Args:
            comparisons: 场景对比列表
            filepath: 输出文件路径（可选）

        Returns:
            写入的文件路径
        """
        if filepath is None:
            filepath = self._get_filepath("scenario_comparison.csv")

        rows = []
        for comp in comparisons:
            rows.append(
                {
                    "场景名称": comp.scenario_name,
                    "场景描述": comp.scenario_description,
                    "最低所需床位": comp.minimum_beds,
                    "推荐配置床位": comp.recommended_beds,
                    "预期利用率": f"{comp.expected_utilization * 100:.1f}%",
                    "预期周转率": comp.expected_turnover,
                    "可行性": "可行" if comp.feasibility else "不可行",
                    "推荐等级": comp.recommendation.value,
                    "警告信息": "; ".join(comp.warnings) if comp.warnings else "",
                }
            )

        self._write_csv(filepath, rows)
        return filepath

    # ─────────────────────────────────────────────────────────
    # 3. 帕累托前沿数据 CSV 导出
    # ─────────────────────────────────────────────────────────

    def export_pareto_frontier(
        self,
        pareto_data: List[Dict[str, Any]],
        filepath: Optional[str] = None,
    ) -> str:
        """
        导出帕累托前沿数据 CSV

        Args:
            pareto_data: 帕累托前沿数据列表
            filepath: 输出文件路径（可选）

        Returns:
            写入的文件路径
        """
        if filepath is None:
            filepath = self._get_filepath("pareto_frontier.csv")

        rows = []
        for point in pareto_data:
            rows.append(
                {
                    "目标周转率": point.get("target_turnover", ""),
                    "所需床位数": point.get("required_beds", ""),
                    "平均住院日": point.get("avg_los", ""),
                    "床位利用率": (
                        f"{point.get('utilization', 0) / 100:.2f}%"
                        if point.get("utilization")
                        else ""
                    ),
                    "是否可行": "是" if point.get("feasible") else "否",
                }
            )

        self._write_csv(filepath, rows)
        return filepath

    def export_sensitivity_data(
        self,
        sensitivity_data: Dict[str, List],
        filepath: Optional[str] = None,
    ) -> str:
        """
        导出灵敏度分析数据 CSV

        Args:
            sensitivity_data: 灵敏度原始数据
            filepath: 输出文件路径（可选）

        Returns:
            写入的文件路径
        """
        if filepath is None:
            filepath = self._get_filepath("sensitivity_analysis.csv")

        rows = []
        num_beds_list = sensitivity_data.get("num_beds", [])
        avg_los_list = sensitivity_data.get("avg_los", [])
        utilization_list = sensitivity_data.get("utilization", [])
        feasible_list = sensitivity_data.get("feasible", [])

        for i, beds in enumerate(num_beds_list):
            rows.append(
                {
                    "床位数": beds,
                    "平均住院日": avg_los_list[i] if i < len(avg_los_list) else "",
                    "床位利用率": (
                        f"{utilization_list[i] / 100:.2f}%"
                        if i < len(utilization_list) and utilization_list[i] is not None
                        else ""
                    ),
                    "利用率数值": (
                        utilization_list[i] if i < len(utilization_list) else ""
                    ),
                    "是否可行": (
                        "是" if i < len(feasible_list) and feasible_list[i] else "否"
                    ),
                }
            )

        self._write_csv(filepath, rows)
        return filepath

    def export_los_sensitivity_data(
        self,
        los_sensitivity_data: List[Dict[str, Any]],
        filepath: Optional[str] = None,
    ) -> str:
        """
        导出住院日灵敏度分析数据 CSV

        Args:
            los_sensitivity_data: LOS灵敏度分析数据
            filepath: 输出文件路径（可选）

        Returns:
            写入的文件路径
        """
        if filepath is None:
            filepath = self._get_filepath("los_sensitivity_analysis.csv")

        rows = []
        for item in los_sensitivity_data:
            rows.append(
                {
                    "住院日上限": item.get("los_constraint", ""),
                    "所需床位数": item.get("required_beds", ""),
                    "利用率": (
                        f"{item.get('utilization', 0) / 100:.2f}%"
                        if item.get("utilization")
                        else ""
                    ),
                    "利用率数值": item.get("utilization", ""),
                    "是否可行": "是" if item.get("feasible") else "否",
                }
            )

        self._write_csv(filepath, rows)
        return filepath

    def export_full_sensitivity_data(
        self,
        full_sensitivity_data: Dict[str, Any],
        scenario: ScenarioParams,
        filepath: Optional[str] = None,
    ) -> str:
        """
        导出完整灵敏度分析数据 CSV（包含床位灵敏度、LOS灵敏度、边际改善）

        Args:
            full_sensitivity_data: 完整灵敏度分析结果
            scenario: 场景参数
            filepath: 输出文件路径（可选）

        Returns:
            写入的文件路径
        """
        if filepath is None:
            safe_name = scenario.name.replace(" ", "_").replace("/", "_")
            filepath = self._get_filepath(f"full_sensitivity_{safe_name}.csv")

        rows = []

        # 1. 床位灵敏度数据
        rows.append(
            {
                "类型": "床位灵敏度",
                "参数1": "床位数",
                "参数2": "平均住院日",
                "利用率": "",
                "是否可行": "",
                "备注": "",
            }
        )

        bed_sens = full_sensitivity_data.get("bed_sensitivity", {})
        if bed_sens:
            num_beds_list = bed_sens.get("num_beds", [])
            avg_los_list = bed_sens.get("avg_los", [])
            utilization_list = bed_sens.get("utilization", [])
            feasible_list = bed_sens.get("feasible", [])

            for i, beds in enumerate(num_beds_list):
                rows.append(
                    {
                        "类型": "床位灵敏度",
                        "参数1": beds,
                        "参数2": avg_los_list[i] if i < len(avg_los_list) else "",
                        "利用率": (
                            f"{utilization_list[i] / 100:.2f}%"
                            if i < len(utilization_list)
                            and utilization_list[i] is not None
                            else ""
                        ),
                        "是否可行": (
                            "是"
                            if i < len(feasible_list) and feasible_list[i]
                            else "否"
                        ),
                        "备注": "",
                    }
                )

        # 2. LOS灵敏度数据
        rows.append(
            {
                "类型": "LOS灵敏度",
                "参数1": "住院日上限",
                "参数2": "所需床位数",
                "利用率": "",
                "是否可行": "",
                "备注": "",
            }
        )

        los_sens = full_sensitivity_data.get("los_sensitivity", [])
        for item in los_sens:
            rows.append(
                {
                    "类型": "LOS灵敏度",
                    "参数1": item.get("los_constraint", ""),
                    "参数2": item.get("required_beds", ""),
                    "利用率": (
                        f"{item.get('utilization', 0) / 100:.2f}%"
                        if item.get("utilization")
                        else ""
                    ),
                    "是否可行": "是" if item.get("feasible") else "否",
                    "备注": "",
                }
            )

        # 3. 边际改善数据
        rows.append(
            {
                "类型": "边际改善",
                "参数1": "起始床位",
                "参数2": "目标床位",
                "利用率变化": "",
                "是否可行": "",
                "备注": "",
            }
        )

        marginals = full_sensitivity_data.get("marginal_improvements", [])
        for m in marginals:
            rows.append(
                {
                    "类型": "边际改善",
                    "参数1": m.get("from_beds", ""),
                    "参数2": m.get("to_beds", ""),
                    "利用率变化": f"{m.get('utilization_change', 0):.2f}%",
                    "是否可行": "是",
                    "备注": f"每床改善: {m.get('marginal_per_bed', 0):.2f}%",
                }
            )

        # 4. 临界点信息
        critical = full_sensitivity_data.get("critical_point", {})
        if critical:
            rows.append(
                {
                    "类型": "临界点",
                    "参数1": "床位数",
                    "参数2": "",
                    "利用率变化": "",
                    "是否可行": "",
                    "备注": critical.get("message", ""),
                }
            )

        self._write_csv(filepath, rows)
        return filepath

    # ─────────────────────────────────────────────────────────
    # 4. 推荐方案 CSV 导出（含指标、假设、风险）
    # ─────────────────────────────────────────────────────────

    def export_recommendation(
        self,
        scenario: ScenarioParams,
        metrics: KeyMetrics,
        critical_point: Optional[CriticalPoint],
        filepath: Optional[str] = None,
    ) -> str:
        """
        导出推荐方案 CSV（含指标、假设、风险）

        适合提交给科主任或医务科进行决策参考。

        Args:
            scenario: 场景参数
            metrics: 关键指标
            critical_point: 临界点信息
            filepath: 输出文件路径（可选）

        Returns:
            写入的文件路径
        """
        if filepath is None:
            safe_name = scenario.name.replace(" ", "_").replace("/", "_")
            filepath = self._get_filepath(f"recommendation_{safe_name}.csv")

        rows = []

        # 推荐结论
        rows.append(
            {
                "维度": "推荐结论",
                "项目": "推荐床位数",
                "值": f"{metrics.recommended_beds} 张",
                "依据": f"最低{metrics.minimum_beds}张 + {metrics.safety_margin}张({metrics.safety_margin_pct*100:.0f}%)安全余量",
            }
        )
        rows.append(
            {
                "维度": "推荐结论",
                "项目": "最低床位数",
                "值": f"{metrics.minimum_beds} 张",
                "依据": "满足当前约束的最低要求",
            }
        )

        # 预期指标
        rows.append(
            {
                "维度": "预期指标",
                "项目": "床位利用率",
                "值": f"{metrics.expected_utilization * 100:.1f}%",
                "依据": f"目标上限{scenario.max_utilization * 100:.0f}%",
            }
        )
        rows.append(
            {
                "维度": "预期指标",
                "项目": "床位周转率",
                "值": f"{metrics.expected_turnover:.2f} 次/床",
                "依据": f"目标{scenario.target_turnover}次/床",
            }
        )
        rows.append(
            {
                "维度": "预期指标",
                "项目": "平均住院日",
                "值": f"{metrics.avg_los} 天",
                "依据": f"约束上限{scenario.avg_los_constraint}天",
            }
        )

        # 假设条件
        rows.append(
            {
                "维度": "假设条件",
                "项目": "数据时间范围",
                "值": "",
                "依据": "基于历史数据推算",
            }
        )
        rows.append(
            {
                "维度": "假设条件",
                "项目": "床位利用率上限",
                "值": f"{scenario.max_utilization * 100:.0f}%",
                "依据": "《重症医学科建设与管理指南》",
            }
        )
        rows.append(
            {
                "维度": "假设条件",
                "项目": "护患比",
                "值": f"1:{scenario.nurse_to_patient_ratio}",
                "依据": "当前配置标准",
            }
        )

        # 风险提示
        if metrics.safety_margin_pct < 0.10:
            risk_level = "高"
            risk_desc = "安全余量不足，建议增加床位"
        elif metrics.safety_margin_pct < 0.15:
            risk_level = "中"
            risk_desc = "安全余量偏低，建议关注"
        else:
            risk_level = "低"
            risk_desc = "安全余量充足"

        rows.append(
            {
                "维度": "风险提示",
                "项目": "风险等级",
                "值": risk_level,
                "依据": risk_desc,
            }
        )

        if critical_point and critical_point.is_critical:
            rows.append(
                {
                    "维度": "风险提示",
                    "项目": "临界床位预警",
                    "值": f"{critical_point.beds} 张",
                    "依据": critical_point.message,
                }
            )

        # 下一步行动
        rows.append(
            {
                "维度": "下一步行动",
                "项目": "短期",
                "值": "监测利用率变化",
                "依据": "建议1个月内复评",
            }
        )
        rows.append(
            {
                "维度": "下一步行动",
                "项目": "中期",
                "值": "根据季节性波动调整",
                "依据": "冬季/流感季可能需要增加床位",
            }
        )

        self._write_csv(filepath, rows, fieldnames=["维度", "项目", "值", "依据"])
        return filepath

    # ─────────────────────────────────────────────────────────
    # 5. 月度趋势对比 CSV 导出
    # ─────────────────────────────────────────────────────────

    def export_monthly_trend(
        self,
        stats_engine: StatisticsEngine,
        filepath: Optional[str] = None,
    ) -> str:
        """
        导出月度趋势对比 CSV

        Args:
            stats_engine: 统计引擎实例
            filepath: 输出文件路径（可选）

        Returns:
            写入的文件路径
        """
        if filepath is None:
            filepath = self._get_filepath("monthly_trend.csv")

        trend = stats_engine.trend_analysis()
        monthly_stats = trend.get("monthly", [])

        rows = []
        for stat in monthly_stats:
            rows.append(
                {
                    "月份": stat.get("year_month", ""),
                    "入科人数": stat.get("admissions", ""),
                    "出科人数": stat.get("discharges", ""),
                    "平均住院日": stat.get("avg_los", ""),
                    "床位利用率": f"{stat.get('utilization_rate', 0) * 100:.2f}%",
                    "床位周转率": stat.get("turnover_rate", ""),
                    "入科人数环比变化": (
                        f"{stat.get('admissions_mom_change', 0) * 100:.2f}%"
                        if stat.get("admissions_mom_change") is not None
                        else ""
                    ),
                    "出科人数环比变化": (
                        f"{stat.get('discharges_mom_change', 0) * 100:.2f}%"
                        if stat.get("discharges_mom_change") is not None
                        else ""
                    ),
                    "平均住院日环比变化": (
                        f"{stat.get('avg_los_mom_change', 0) * 100:.2f}%"
                        if stat.get("avg_los_mom_change") is not None
                        else ""
                    ),
                    "利用率环比变化": (
                        f"{stat.get('utilization_rate_mom_change', 0) * 100:.2f}%"
                        if stat.get("utilization_rate_mom_change") is not None
                        else ""
                    ),
                    "周转率环比变化": (
                        f"{stat.get('turnover_rate_mom_change', 0) * 100:.2f}%"
                        if stat.get("turnover_rate_mom_change") is not None
                        else ""
                    ),
                }
            )

        self._write_csv(filepath, rows)
        return filepath

    # ─────────────────────────────────────────────────────────
    # 6. 批量导出
    # ─────────────────────────────────────────────────────────

    def export_all(
        self,
        stats_engine: StatisticsEngine,
        scenario: ScenarioParams,
        result: SolveResult,
        result_processor: ResultProcessor,
        prefix: Optional[str] = None,
    ) -> Dict[str, str]:
        """
        批量导出所有 CSV

        Args:
            stats_engine: 统计引擎实例
            scenario: 场景参数
            result: 求解结果
            result_processor: 结果后处理器
            prefix: 文件名前缀（可选）

        Returns:
            文件名 -> 路径 的字典
        """
        exported = {}

        # 历史统计摘要
        stats_file = self.export_statistics_summary(stats_engine)
        if prefix:
            # 重命名为带前缀
            import shutil

            new_path = self._get_filepath(f"{prefix}_statistics_summary.csv")
            shutil.move(stats_file, new_path)
            stats_file = new_path
        exported["statistics_summary"] = stats_file

        # 月度趋势
        trend_file = self.export_monthly_trend(stats_engine)
        exported["monthly_trend"] = trend_file

        # 关键指标
        metrics = result_processor.extract_metrics(result, scenario)
        critical = None
        if result.sensitivity_data:
            critical = result_processor.identify_critical_point(
                result.sensitivity_data, scenario
            )

        metrics_file = self.export_scenario_results(scenario, result, metrics, critical)
        exported["scenario_result"] = metrics_file

        # 推荐方案
        rec_file = self.export_recommendation(scenario, metrics, critical)
        exported["recommendation"] = rec_file

        # 帕累托前沿
        if result.pareto_frontier:
            pareto_file = self.export_pareto_frontier(result.pareto_frontier)
            exported["pareto_frontier"] = pareto_file

        # 灵敏度分析
        if result.sensitivity_data:
            sens_file = self.export_sensitivity_data(result.sensitivity_data)
            exported["sensitivity"] = sens_file

        return exported


def create_csv_exporter(
    output_dir: str = "output",
    include_timestamp: bool = True,
) -> CsvExporter:
    """
    创建 CSV 导出器的便捷函数

    Args:
        output_dir: 输出目录
        include_timestamp: 是否在文件名中加入时间戳

    Returns:
        CsvExporter 实例
    """
    config = ExportConfig(
        output_dir=output_dir,
        include_timestamp=include_timestamp,
    )
    return CsvExporter(config)
