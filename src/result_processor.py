"""
ICU床位需求约束反演优化器 - 结果后处理器

对求解结果进行统计分析，提取关键指标，生成场景对比表。

导出的 ResultProcessor 类供 CLI 和报告模块调用。
"""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from enum import Enum

from .solver import SolveResult, SolveStatus
from .scenario_generator import ScenarioParams


class RecommendationLevel(Enum):
    """推荐等级枚举"""

    OPTIMAL = "optimal"  # 最优推荐
    RECOMMENDED = "recommended"  # 推荐
    ACCEPTABLE = "acceptable"  # 可接受
    NOT_RECOMMENDED = "not_recommended"  # 不推荐


@dataclass
class KeyMetrics:
    """关键指标封装"""

    minimum_beds: int  # 最低所需床位
    recommended_beds: int  # 推荐床位（含安全余量）
    safety_margin: int  # 安全余量床位
    safety_margin_pct: float  # 安全余量百分比
    expected_utilization: float  # 预期利用率
    expected_turnover: float  # 预期周转率
    avg_los: int  # 平均住院日
    max_los: int  # 最大住院日


@dataclass
class CriticalPoint:
    """临界点信息"""

    beds: int  # 临界床位数
    utilization_improvement: float  # 利用率改善幅度
    message: str  # 说明信息
    is_critical: bool  # 是否为显著临界点


@dataclass
class ScenarioComparison:
    """场景对比结果"""

    scenario_name: str
    scenario_description: str
    minimum_beds: int
    recommended_beds: int
    expected_utilization: float
    expected_turnover: float
    feasibility: bool
    warnings: List[str] = field(default_factory=list)
    recommendation: RecommendationLevel = RecommendationLevel.RECOMMENDED


class ResultProcessor:
    """
    求解结果后处理器

    负责：
    - 提取关键指标
    - 解析灵敏度分析结果
    - 提取帕累托前沿数据
    - 生成场景对比表格
    - 识别临界点
    """

    # 安全余量默认值（推荐床位 = 最低床位 * (1 + safety_margin_pct)）
    DEFAULT_SAFETY_MARGIN_PCT = 0.15  # 15% 安全余量

    def __init__(
        self,
        safety_margin_pct: float = DEFAULT_SAFETY_MARGIN_PCT,
        min_safety_beds: int = 2,  # 最少安全余量床位
    ):
        """
        初始化结果后处理器

        Args:
            safety_margin_pct: 安全余量百分比（默认15%）
            min_safety_beds: 最少安全余量床位数（默认2）
        """
        self.safety_margin_pct = safety_margin_pct
        self.min_safety_beds = min_safety_beds
        self._last_metrics: Optional[KeyMetrics] = None
        self._last_critical_point: Optional[CriticalPoint] = None

    def extract_metrics(
        self,
        result: SolveResult,
        scenario: ScenarioParams,
    ) -> KeyMetrics:
        """
        从求解结果提取关键指标

        Args:
            result: 求解结果
            scenario: 场景参数

        Returns:
            KeyMetrics 关键指标对象
        """
        if result.status not in (SolveStatus.OPTIMAL, SolveStatus.FEASIBLE):
            # 无解或不可行
            return KeyMetrics(
                minimum_beds=0,
                recommended_beds=0,
                safety_margin=0,
                safety_margin_pct=0.0,
                expected_utilization=0.0,
                expected_turnover=scenario.target_turnover,
                avg_los=(
                    int(scenario.avg_los_constraint)
                    if scenario.avg_los_constraint
                    else 0
                ),
                max_los=(
                    int(scenario.max_los_constraint)
                    if scenario.max_los_constraint
                    else 0
                ),
            )

        # 最低所需床位
        minimum_beds = result.num_beds or 0

        # 计算安全余量
        safety_margin = max(
            int(minimum_beds * self.safety_margin_pct), self.min_safety_beds
        )

        # 推荐床位
        recommended_beds = minimum_beds + safety_margin

        # 预期利用率
        expected_utilization = (
            result.bed_utilization / 100.0
            if result.bed_utilization
            else scenario.max_utilization
        )

        # 预期周转率（基于推荐床位计算）
        if recommended_beds > 0 and expected_utilization > 0:
            # 周转率 = 30 * 利用率 * 推荐床位 / 平均住院日 / 推荐床位
            # 简化为：目标周转率 * (最低床位 / 推荐床位)
            expected_turnover = scenario.target_turnover * (
                minimum_beds / recommended_beds
            )
        else:
            expected_turnover = scenario.target_turnover

        metrics = KeyMetrics(
            minimum_beds=minimum_beds,
            recommended_beds=recommended_beds,
            safety_margin=safety_margin,
            safety_margin_pct=(
                safety_margin / recommended_beds if recommended_beds > 0 else 0.0
            ),
            expected_utilization=expected_utilization,
            expected_turnover=round(expected_turnover, 2),
            avg_los=result.avg_los or int(scenario.avg_los_constraint),
            max_los=result.max_los or int(scenario.max_los_constraint),
        )

        self._last_metrics = metrics
        return metrics

    def parse_sensitivity_results(
        self,
        sensitivity_data: Dict[str, List],
    ) -> List[Dict[str, Any]]:
        """
        解析灵敏度分析结果

        Args:
            sensitivity_data: 灵敏度原始数据

        Returns:
            解析后的灵敏度分析列表
        """
        if not sensitivity_data or "num_beds" not in sensitivity_data:
            return []

        parsed = []
        num_beds_list = sensitivity_data.get("num_beds", [])
        avg_los_list = sensitivity_data.get("avg_los", [])
        utilization_list = sensitivity_data.get("utilization", [])
        feasible_list = sensitivity_data.get("feasible", [])

        for i, beds in enumerate(num_beds_list):
            avg_los = avg_los_list[i] if i < len(avg_los_list) else None
            utilization = utilization_list[i] if i < len(utilization_list) else None
            feasible = feasible_list[i] if i < len(feasible_list) else False

            parsed.append(
                {
                    "num_beds": beds,
                    "avg_los": avg_los,
                    "utilization": utilization,
                    "feasible": feasible,
                    "utilization_pct": (
                        f"{utilization/100:.1f}%" if utilization is not None else None
                    ),
                }
            )

        return parsed

    def parse_los_sensitivity(
        self,
        los_data: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        解析住院日灵敏度分析结果

        Args:
            los_data: LOS灵敏度原始数据

        Returns:
            解析后的LOS灵敏度分析列表
        """
        if not los_data:
            return []

        parsed = []
        for item in los_data:
            parsed.append(
                {
                    "los_constraint": item.get("los_constraint"),
                    "required_beds": item.get("required_beds"),
                    "utilization": item.get("utilization"),
                    "feasible": item.get("feasible"),
                    "feasibility": "可行" if item.get("feasible") else "不可行",
                }
            )

        return parsed

    def compute_los_marginal_values(
        self,
        los_data: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        计算住院日约束的边际值

        每增加1天住院日上限，所需床位数的变化。

        Args:
            los_data: LOS灵敏度数据

        Returns:
            边际值列表
        """
        if not los_data:
            return []

        marginals = []
        sorted_data = sorted(los_data, key=lambda x: x.get("los_constraint", 0))

        for i in range(1, len(sorted_data)):
            prev = sorted_data[i - 1]
            curr = sorted_data[i]

            if prev.get("feasible") and curr.get("feasible"):
                prev_beds = prev.get("required_beds")
                curr_beds = curr.get("required_beds")
                prev_los = prev.get("los_constraint")
                curr_los = curr.get("los_constraint")

                if all(
                    v is not None for v in [prev_beds, curr_beds, prev_los, curr_los]
                ):
                    beds_delta = curr_beds - prev_beds
                    los_delta = curr_los - prev_los

                    if los_delta > 0:
                        marginal_per_day = beds_delta / los_delta

                        marginals.append(
                            {
                                "from_los": prev_los,
                                "to_los": curr_los,
                                "beds_delta": beds_delta,
                                "marginal_per_day": marginal_per_day,
                                "description": f"住院日从 {prev_los} 天放宽到 {curr_los} 天，床位减少 {abs(beds_delta)} 张（每天 {marginal_per_day:.2f} 张）",
                            }
                        )

        return marginals

    def extract_full_sensitivity_summary(
        self,
        full_sensitivity_data: Dict[str, Any],
        scenario: ScenarioParams,
    ) -> Dict[str, Any]:
        """
        提取完整灵敏度分析摘要

        Args:
            full_sensitivity_data: 完整灵敏度分析结果
            scenario: 场景参数

        Returns:
            摘要字典
        """
        summary = {
            "scenario": scenario.name,
            "bed_sensitivity": {},
            "los_sensitivity": {},
            "critical_point": None,
            "binding_constraints": [],
        }

        # 床位灵敏度摘要
        bed_sens = full_sensitivity_data.get("bed_sensitivity", {})
        if bed_sens and "num_beds" in bed_sens:
            num_beds = bed_sens["num_beds"]
            feasible = bed_sens.get("feasible", [])

            # 找到可行范围
            feasible_beds = [b for b, f in zip(num_beds, feasible) if f]
            if feasible_beds:
                summary["bed_sensitivity"] = {
                    "min_beds": min(feasible_beds),
                    "max_beds": max(feasible_beds),
                    "range": f"{min(feasible_beds)}-{max(feasible_beds)}",
                    "feasible_count": len(feasible_beds),
                    "total_points": len(num_beds),
                }

        # LOS灵敏度摘要
        los_sens = full_sensitivity_data.get("los_sensitivity", [])
        if los_sens:
            feasible_los = [
                item["los_constraint"] for item in los_sens if item.get("feasible")
            ]
            if feasible_los:
                summary["los_sensitivity"] = {
                    "min_los": min(feasible_los),
                    "max_los": max(feasible_los),
                    "feasible_count": len(feasible_los),
                }

        # 临界点
        critical = full_sensitivity_data.get("critical_point")
        if critical:
            summary["critical_point"] = critical

        # 边际改善摘要
        marginals = full_sensitivity_data.get("marginal_improvements", [])
        if marginals:
            # 找到最大的边际改善
            max_marginal = max(
                marginals, key=lambda x: x.get("utilization_change", 0), default=None
            )
            if max_marginal:
                summary["binding_constraints"].append(
                    {
                        "type": "床位利用率",
                        "description": f"从 {max_marginal['from_beds']} 床到 {max_marginal['to_beds']} 床，利用率改善 {max_marginal['utilization_change']:.1f}%",
                        "marginal_per_bed": max_marginal.get("marginal_per_bed", 0),
                    }
                )

        return summary

    def format_sensitivity_report(
        self,
        full_sensitivity_data: Dict[str, Any],
        scenario: ScenarioParams,
    ) -> str:
        """
        格式化灵敏度分析报告（用于终端输出）

        Args:
            full_sensitivity_data: 完整灵敏度分析结果
            scenario: 场景参数

        Returns:
            格式化的报告字符串
        """
        lines = []

        lines.append(f"=== 灵敏度分析报告（{scenario.name}场景）===")
        lines.append("")

        # 床位灵敏度摘要
        bed_sens = full_sensitivity_data.get("bed_sensitivity", {})
        if bed_sens and "num_beds" in bed_sens:
            num_beds = bed_sens["num_beds"]
            feasible = bed_sens.get("feasible", [])

            feasible_beds = [b for b, f in zip(num_beds, feasible) if f]
            if feasible_beds:
                lines.append("📊 床位灵敏度：")
                lines.append(
                    f"   可行床位范围: {min(feasible_beds)}-{max(feasible_beds)} 张"
                )
                lines.append(f"   可行数据点: {len(feasible_beds)}/{len(num_beds)}")
                lines.append("")

        # 临界点
        critical = full_sensitivity_data.get("critical_point")
        if critical:
            lines.append("🔍 临界点识别：")
            lines.append(f"   {critical.get('message', '无')}")
            lines.append("")

        # 边际改善
        marginals = full_sensitivity_data.get("marginal_improvements", [])
        if marginals:
            # 找到利用率改善最大的区间
            max_improvement = max(
                marginals, key=lambda x: x.get("utilization_change", 0), default=None
            )
            if max_improvement:
                lines.append("📈 最大边际改善区间：")
                lines.append(
                    f"   从 {max_improvement['from_beds']} 床增加到 "
                    f"{max_improvement['to_beds']} 床，"
                    f"利用率改善 {max_improvement['utilization_change']:.1f}%"
                )
                lines.append("")

        # LOS灵敏度
        los_sens = full_sensitivity_data.get("los_sensitivity", [])
        if los_sens:
            feasible_los = [
                item["los_constraint"] for item in los_sens if item.get("feasible")
            ]
            if feasible_los:
                lines.append("📉 住院日灵敏度：")
                lines.append(
                    f"   可行住院日范围: {min(feasible_los)}-{max(feasible_los)} 天"
                )
                lines.append("")

        return "\n".join(lines)

    def extract_pareto_frontier(
        self,
        pareto_data: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        提取帕累托前沿数据

        Args:
            pareto_data: 帕累托原始数据

        Returns:
            过滤后的帕累托前沿（仅可行点）
        """
        if not pareto_data:
            return []

        feasible_points = [
            point for point in pareto_data if point.get("feasible", False)
        ]

        # 按目标周转率排序
        feasible_points.sort(key=lambda x: x.get("target_turnover", 0))

        # 提取有效前沿（床位数随周转率增加而增加或持平）
        pareto_frontier = []
        min_beds = 0

        for point in feasible_points:
            beds = point.get("required_beds")
            if beds is not None and beds >= min_beds:
                pareto_frontier.append(point)
                min_beds = beds

        return pareto_frontier

    def identify_critical_point(
        self,
        sensitivity_data: Dict[str, List],
        scenario: ScenarioParams,
    ) -> CriticalPoint:
        """
        识别临界点（床位数小幅增加导致指标大幅改善的点）

        Args:
            sensitivity_data: 灵敏度分析数据
            scenario: 场景参数

        Returns:
            CriticalPoint 临界点信息
        """
        parsed = self.parse_sensitivity_results(sensitivity_data)

        if not parsed:
            return CriticalPoint(
                beds=0,
                utilization_improvement=0.0,
                message="无法识别临界点：缺少灵敏度数据",
                is_critical=False,
            )

        # 找到第一个可行点
        first_feasible = None
        for point in parsed:
            if point["feasible"]:
                first_feasible = point
                break

        if first_feasible is None:
            return CriticalPoint(
                beds=0,
                utilization_improvement=0.0,
                message="在给定约束条件下无可行解",
                is_critical=False,
            )

        critical_beds = first_feasible["num_beds"]

        # 计算边际改善
        marginal_values = []
        for i in range(1, len(parsed)):
            prev = parsed[i - 1]
            curr = parsed[i]

            if prev["feasible"] and curr["feasible"]:
                prev_util = prev["utilization"]
                curr_util = curr["utilization"]
                if prev_util is not None and curr_util is not None:
                    marginal = prev_util - curr_util
                    beds_delta = curr["num_beds"] - prev["num_beds"]
                    if beds_delta > 0:
                        marginal_per_bed = marginal / beds_delta
                        marginal_values.append(
                            {
                                "from_beds": prev["num_beds"],
                                "to_beds": curr["num_beds"],
                                "utilization_improvement": marginal,
                                "marginal_per_bed": marginal_per_bed,
                            }
                        )

        # 找到边际改善最大的点
        critical_point_info = None
        max_marginal = 0.0

        for mv in marginal_values:
            if mv["utilization_improvement"] > max_marginal:
                max_marginal = mv["utilization_improvement"]
                critical_point_info = mv

        is_critical = max_marginal > 10  # 利用率改善超过10%视为显著临界点

        if critical_point_info and is_critical:
            message = (
                f"临界点识别：从 {critical_point_info['from_beds']} 床位增加到 "
                f"{critical_point_info['to_beds']} 床位，利用率改善 "
                f"{critical_point_info['utilization_improvement']:.1f}%"
            )
        else:
            message = f"最低需要 {critical_beds} 张床位才能满足约束"

        critical = CriticalPoint(
            beds=critical_beds,
            utilization_improvement=max_marginal,
            message=message,
            is_critical=is_critical,
        )

        self._last_critical_point = critical
        return critical

    def compare_scenarios(
        self,
        scenario_names: List[str],
        results: Dict[str, SolveResult],
        scenarios: Dict[str, ScenarioParams],
    ) -> List[ScenarioComparison]:
        """
        生成多场景对比表格

        Args:
            scenario_names: 场景名称列表
            results: 场景名称 -> 求解结果 的字典
            scenarios: 场景名称 -> 场景参数 的字典

        Returns:
            ScenarioComparison 列表
        """
        comparisons = []

        for name in scenario_names:
            result = results.get(name)
            scenario = scenarios.get(name)

            if result is None or scenario is None:
                continue

            # 提取指标
            metrics = self.extract_metrics(result, scenario)

            # 判断可行性
            feasible = result.status in (SolveStatus.OPTIMAL, SolveStatus.FEASIBLE)

            # 生成警告
            warnings = []
            if not feasible:
                warnings.append("当前参数组合无可行解")
            elif metrics.safety_margin < self.min_safety_beds:
                warnings.append("安全余量不足，建议增加床位")

            # 推荐等级
            if not feasible:
                recommendation = RecommendationLevel.NOT_RECOMMENDED
            elif metrics.safety_margin_pct >= 0.20:
                recommendation = RecommendationLevel.OPTIMAL
            elif metrics.safety_margin_pct >= 0.10:
                recommendation = RecommendationLevel.RECOMMENDED
            else:
                recommendation = RecommendationLevel.ACCEPTABLE

            comparison = ScenarioComparison(
                scenario_name=name,
                scenario_description=(
                    scenario.description if hasattr(scenario, "description") else ""
                ),
                minimum_beds=metrics.minimum_beds,
                recommended_beds=metrics.recommended_beds,
                expected_utilization=metrics.expected_utilization,
                expected_turnover=metrics.expected_turnover,
                feasibility=feasible,
                warnings=warnings,
                recommendation=recommendation,
            )

            comparisons.append(comparison)

        return comparisons

    def generate_summary(
        self,
        result: SolveResult,
        scenario: ScenarioParams,
    ) -> Dict[str, Any]:
        """
        生成求解结果摘要

        Args:
            result: 求解结果
            scenario: 场景参数

        Returns:
            结果摘要字典
        """
        metrics = self.extract_metrics(result, scenario)

        summary = {
            "status": result.status.value if result.status else "unknown",
            "solve_time": round(result.solve_time, 3),
            "solver": result.solver_name,
            "scenario": {
                "name": scenario.name,
                "description": scenario.description,
                "target_turnover": scenario.target_turnover,
                "avg_los_constraint": scenario.avg_los_constraint,
                "max_utilization": scenario.max_utilization,
            },
            "metrics": {
                "minimum_beds": metrics.minimum_beds,
                "recommended_beds": metrics.recommended_beds,
                "safety_margin": metrics.safety_margin,
                "safety_margin_pct": f"{metrics.safety_margin_pct*100:.1f}%",
                "expected_utilization": f"{metrics.expected_utilization*100:.1f}%",
                "expected_turnover": metrics.expected_turnover,
                "avg_los": metrics.avg_los,
                "max_los": metrics.max_los,
            },
            "warnings": result.warnings if result.warnings else [],
            "fallback_used": result.fallback_used,
        }

        # 添加临界点信息
        if result.sensitivity_data:
            critical = self.identify_critical_point(result.sensitivity_data, scenario)
            summary["critical_point"] = {
                "beds": critical.beds,
                "utilization_improvement": critical.utilization_improvement,
                "message": critical.message,
                "is_critical": critical.is_critical,
            }

        # 添加帕累托前沿摘要
        if result.pareto_frontier:
            pareto = self.extract_pareto_frontier(result.pareto_frontier)
            if pareto:
                summary["pareto_summary"] = {
                    "num_points": len(pareto),
                    "min_beds": min(
                        p.get("required_beds", 0)
                        for p in pareto
                        if p.get("required_beds")
                    ),
                    "max_beds": max(
                        p.get("required_beds", 0)
                        for p in pareto
                        if p.get("required_beds")
                    ),
                }

        return summary

    def format_comparison_table(
        self,
        comparisons: List[ScenarioComparison],
    ) -> str:
        """
        格式化场景对比表格（用于终端输出）

        Args:
            comparisons: 场景对比列表

        Returns:
            格式化的表格字符串
        """
        if not comparisons:
            return "无对比数据"

        # 表头
        header = (
            f"{'场景':<12} {'最低床位':<8} {'推荐床位':<8} "
            f"{'预期利用率':<10} {'预期周转率':<10} {'状态':<8} {'推荐':<12}"
        )
        separator = "-" * len(header)

        rows = [header, separator]

        for comp in comparisons:
            status = "✓ 可行" if comp.feasibility else "✗ 不可行"
            rec = comp.recommendation.value
            row = (
                f"{comp.scenario_name:<12} {comp.minimum_beds:<8} {comp.recommended_beds:<8} "
                f"{comp.expected_utilization*100:.1f}%{'':<5} {comp.expected_turnover:<10.2f} "
                f"{status:<8} {rec:<12}"
            )
            rows.append(row)

        return "\n".join(rows)

    def get_recommendation_text(
        self,
        metrics: KeyMetrics,
        scenario: ScenarioParams,
    ) -> str:
        """
        生成推荐建议文本

        Args:
            metrics: 关键指标
            scenario: 场景参数

        Returns:
            建议文本
        """
        lines = []

        lines.append(f"=== ICU床位配置建议（{scenario.name}场景）===")
        lines.append("")

        if metrics.minimum_beds == 0:
            lines.append("⚠️ 当前参数组合无可行解，请调整约束条件")
            return "\n".join(lines)

        lines.append(f"📊 最低所需床位: {metrics.minimum_beds} 张")
        lines.append(
            f"✅ 推荐配置床位: {metrics.recommended_beds} 张（含 {metrics.safety_margin} 张安全余量）"
        )
        lines.append(f"   安全余量比例: {metrics.safety_margin_pct*100:.1f}%")
        lines.append("")
        lines.append("📈 预期指标:")
        lines.append(f"   - 床位利用率: {metrics.expected_utilization*100:.1f}%")
        lines.append(f"   - 周转率: {metrics.expected_turnover:.2f}")
        lines.append(f"   - 平均住院日: {metrics.avg_los} 天")
        lines.append(f"   - 最大住院日: {metrics.max_los} 天")
        lines.append("")

        # 风险提示
        if metrics.safety_margin_pct < 0.10:
            lines.append("⚠️ 安全余量较低，建议适当增加床位以应对突发情况")
        elif metrics.safety_margin_pct >= 0.20:
            lines.append("💡 安全余量充足，资源配置较为稳健")

        return "\n".join(lines)


def create_result_processor(
    safety_margin_pct: float = 0.15,
    min_safety_beds: int = 2,
) -> ResultProcessor:
    """
    创建结果后处理器的便捷函数

    Args:
        safety_margin_pct: 安全余量百分比
        min_safety_beds: 最少安全余量床位数

    Returns:
        ResultProcessor 实例
    """
    return ResultProcessor(
        safety_margin_pct=safety_margin_pct,
        min_safety_beds=min_safety_beds,
    )


def quick_process(
    result: SolveResult,
    scenario: ScenarioParams,
) -> Dict[str, Any]:
    """
    快速处理求解结果的便捷函数

    Args:
        result: 求解结果
        scenario: 场景参数

    Returns:
        处理后的摘要字典
    """
    processor = ResultProcessor()
    return processor.generate_summary(result, scenario)
