"""
ICU床位需求约束反演优化器 - 求解器模块

封装 OR-Tools CP-SAT 求解器和 PuLP 备用求解器，
实现灵敏度分析模式和帕累托前沿分析。

导出的 SolverEngine 类供 CLI 和报告模块调用。
"""

from ortools.sat.python.cp_model import CpSolver
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import time

# 可选导入 PuLP 作为备用求解器
try:
    from pulp import LpProblem, LpMinimize, LpVariable, LpInteger, value

    PULP_AVAILABLE = True
except ImportError:
    PULP_AVAILABLE = False

from .constraint_model import ConstraintModel, ObjectiveType
from .scenario_generator import ScenarioParams, ScenarioGenerator, ScenarioPresets


class SolveStatus(Enum):
    """求解状态枚举"""

    OPTIMAL = "optimal"  # 最优解
    FEASIBLE = "feasible"  # 可行解
    INFEASIBLE = "infeasible"  # 无可行解
    UNBOUNDED = "unbounded"  # 无界
    UNKNOWN = "unknown"  # 未知状态
    TIMEOUT = "timeout"  # 超时


class SolveMode(Enum):
    """求解模式枚举"""

    STANDARD = "standard"  # 标准求解
    SENSITIVITY = "sensitivity"  # 灵敏度分析
    PARETO = "pareto"  # 帕累托前沿分析


@dataclass
class SolveResult:
    """求解结果封装"""

    status: SolveStatus
    num_beds: Optional[int] = None
    avg_los: Optional[int] = None
    max_los: Optional[int] = None
    bed_utilization: Optional[int] = None
    objective_value: Optional[float] = None
    solve_time: float = 0.0
    solver_name: str = "CP-SAT"
    warnings: List[str] = field(default_factory=list)
    sensitivity_data: Optional[Dict[str, List]] = None
    pareto_frontier: Optional[List[Dict[str, Any]]] = None
    fallback_used: bool = False


@dataclass
class SensitivityResult:
    """灵敏度分析结果"""

    param_name: str
    param_values: List[float]
    objective_values: List[float]
    num_beds_values: List[int]
    avg_los_values: List[int]
    critical_point: Optional[Tuple[float, float]] = None
    marginal_values: Optional[List[float]] = None


@dataclass
class ConstraintMarginalValue:
    """约束边际值"""

    constraint_name: str  # 约束名称
    marginal_value: float  # 边际值（每增加1单位床位，约束松绑程度）
    at_beds: int  # 在该床位数下的边际值
    utilization_at_point: float  # 该点利用率
    is_binding: bool  # 是否为绑定约束


@dataclass
class LOSSensitivityResult:
    """住院日灵敏度分析结果"""

    los_constraint: float  # 住院日约束值
    required_beds: int  # 满足约束所需床位数
    utilization: float  # 对应利用率
    feasible: bool  # 是否可行


class SolverEngine:
    """
    ICU床位优化求解器引擎

    支持多种求解模式：
    - 标准求解：给定场景求最优床位数
    - 灵敏度分析：逐步改变参数观察目标变化
    - 帕累托前沿：探索床位数与周转率的权衡关系
    """

    def __init__(
        self,
        num_beds_range: Tuple[int, int] = (5, 200),
        los_upper_bound: int = 30,
        timeout_seconds: int = 60,
    ):
        """
        初始化求解器引擎

        Args:
            num_beds_range: 床位数搜索范围 [min, max]
            los_upper_bound: 住院时长上限（天）
            timeout_seconds: 默认求解超时时间（秒）
        """
        self.num_beds_range = num_beds_range
        self.los_upper_bound = los_upper_bound
        self.timeout_seconds = timeout_seconds
        self.scenario_generator = ScenarioGenerator()
        self._last_model: Optional[ConstraintModel] = None
        self._last_result: Optional[SolveResult] = None

    def solve(
        self,
        scenario: ScenarioParams,
        objective: ObjectiveType = ObjectiveType.MINIMIZE_BEDS,
        mode: SolveMode = SolveMode.STANDARD,
        enable_pulp_fallback: bool = True,
    ) -> SolveResult:
        """
        标准求解

        Args:
            scenario: 场景参数
            objective: 优化目标
            mode: 求解模式
            enable_pulp_fallback: 是否启用 PuLP 备用求解器

        Returns:
            SolveResult 求解结果
        """
        start_time = time.time()
        result = SolveResult(status=SolveStatus.UNKNOWN, solver_name="CP-SAT")

        try:
            # 构建模型
            model = ConstraintModel(
                num_beds_range=self.num_beds_range,
                los_upper_bound=self.los_upper_bound,
            )
            model.set_params(
                avg_los_constraint=scenario.avg_los_constraint,
                max_utilization=scenario.max_utilization,
                emergency_capacity=scenario.emergency_capacity,
                nurse_to_patient_ratio=scenario.nurse_to_patient_ratio,
                target_turnover=scenario.target_turnover,
            )
            cp_model = model.build_model(objective)
            self._last_model = model

            # CP-SAT 求解
            solver = CpSolver()
            solver.parameters.max_time_in_seconds = self.timeout_seconds
            solver.parameters.log_search_progress = False

            status = solver.solve(cp_model)

            # 解析状态
            result.status = self._map_cp_status(status)
            result.solve_time = time.time() - start_time

            if result.status in (SolveStatus.OPTIMAL, SolveStatus.FEASIBLE):
                result.num_beds = (
                    solver.value(model.num_beds) if model.num_beds is not None else None
                )
                result.avg_los = (
                    solver.value(model.avg_los) if model.avg_los is not None else None
                )
                result.max_los = (
                    solver.value(model.max_los) if model.max_los is not None else None
                )
                result.bed_utilization = (
                    solver.value(model.bed_utilization)
                    if model.bed_utilization is not None
                    else None
                )
                result.objective_value = solver.objective_value

        except Exception as e:
            result.status = SolveStatus.UNKNOWN
            result.warnings.append(f"CP-SAT 求解异常: {str(e)}")

            # PuLP 备用
            if enable_pulp_fallback and PULP_AVAILABLE:
                result = self._solve_with_pulp(scenario, objective, start_time)
            elif not PULP_AVAILABLE:
                result.warnings.append("PuLP 未安装，无法使用备用求解器")

        # 模式特定处理
        if mode == SolveMode.SENSITIVITY:
            result.sensitivity_data = self._run_sensitivity_analysis(
                scenario, objective
            )
        elif mode == SolveMode.PARETO:
            result.pareto_frontier = self._run_pareto_analysis(scenario)

        self._last_result = result
        return result

    def _solve_with_pulp(
        self,
        scenario: ScenarioParams,
        objective: ObjectiveType,
        start_time: float,
    ) -> SolveResult:
        """
        使用 PuLP 备用求解器

        Args:
            scenario: 场景参数
            objective: 优化目标
            start_time: 起始时间（用于计算求解时长）

        Returns:
            SolveResult 求解结果
        """
        result = SolveResult(
            status=SolveStatus.UNKNOWN,
            solver_name="PuLP",
            fallback_used=True,
        )
        result.warnings.append("CP-SAT 求解失败，切换到 PuLP 备用求解器")

        if not PULP_AVAILABLE:
            result.warnings.append("PuLP 不可用")
            return result

        try:
            # 创建 PuLP 问题
            prob = LpProblem("ICU_Beds", LpMinimize)

            # 决策变量
            num_beds = LpVariable(
                "num_beds",
                lowBound=self.num_beds_range[0],
                upBound=self.num_beds_range[1],
                cat=LpInteger,
            )
            avg_los = LpVariable(
                "avg_los", lowBound=1, upBound=self.los_upper_bound, cat=LpInteger
            )

            # 目标函数
            if objective == ObjectiveType.MINIMIZE_BEDS:
                prob += num_beds
            elif objective == ObjectiveType.MINIMIZE_LOS:
                prob += avg_los
            else:
                prob += num_beds * 10 + avg_los

            # 约束条件
            if scenario.avg_los_constraint:
                prob += avg_los <= scenario.avg_los_constraint

            if scenario.target_turnover and scenario.target_turnover > 0:
                max_los_for_turnover = 30.0 / scenario.target_turnover
                prob += avg_los <= max_los_for_turnover

            # 求解
            # 注意：PuLP 默认求解器可能需要安装 CBC
            try:
                prob.solve()
            except Exception as e:
                result.warnings.append(f"PuLP 求解失败: {str(e)}")
                return result

            result.status = self._map_lp_status(prob.status)
            result.solve_time = time.time() - start_time

            if result.status in (SolveStatus.OPTIMAL, SolveStatus.FEASIBLE):
                result.num_beds = (
                    int(value(num_beds)) if num_beds.varValue is not None else None
                )
                result.avg_los = (
                    int(value(avg_los)) if avg_los.varValue is not None else None
                )
                result.objective_value = value(prob.objective)

        except Exception as e:
            result.warnings.append(f"PuLP 求解异常: {str(e)}")

        return result

    def _map_cp_status(self, status: int) -> SolveStatus:
        """映射 CP-SAT 求解状态

        Note: CpSolverStatus has OPTIMAL, FEASIBLE, INFEASIBLE, MODEL_INVALID, UNKNOWN.
        UNBOUNDED is not a valid CpSolverStatus (CP-SAT doesn't produce UNBOUNDED).
        """
        # Import here to avoid issues with module-level imports
        from ortools.sat.python.cp_model import CpSolverStatus

        status_map = {
            CpSolverStatus.OPTIMAL: SolveStatus.OPTIMAL,
            CpSolverStatus.FEASIBLE: SolveStatus.FEASIBLE,
            CpSolverStatus.INFEASIBLE: SolveStatus.INFEASIBLE,
            CpSolverStatus.MODEL_INVALID: SolveStatus.UNKNOWN,
            CpSolverStatus.UNKNOWN: SolveStatus.UNKNOWN,
        }
        return status_map.get(status, SolveStatus.UNKNOWN)

    def _map_lp_status(self, status: str) -> SolveStatus:
        """映射 PuLP 求解状态"""
        status_map = {
            "Optimal": SolveStatus.OPTIMAL,
            "Feasible": SolveStatus.FEASIBLE,
            "Infeasible": SolveStatus.INFEASIBLE,
            "Unbounded": SolveStatus.UNBOUNDED,
            "Not Solved": SolveStatus.UNKNOWN,
        }
        return status_map.get(status, SolveStatus.UNKNOWN)

    def _run_sensitivity_analysis(
        self,
        scenario: ScenarioParams,
        objective: ObjectiveType,
    ) -> Dict[str, List]:
        """
        运行灵敏度分析

        逐步增加床位数（10-200，步长+5），观察各指标变化。

        Args:
            scenario: 场景参数
            objective: 优化目标

        Returns:
            灵敏度数据字典
        """
        sensitivity_data = {
            "num_beds": [],
            "avg_los": [],
            "utilization": [],
            "feasible": [],
        }

        # 固定 avg_los_constraint，改变床位数观察可行性
        base_avg_los = scenario.avg_los_constraint or 7.0

        # 床位数步进分析：10-200，每步+5
        for num_beds in range(10, min(201, self.num_beds_range[1] + 10), 5):
            sensitivity_data["num_beds"].append(num_beds)

            # 对于给定床位数，求解满足约束的最小 avg_los
            test_model = ConstraintModel(
                num_beds_range=(num_beds, num_beds),
                los_upper_bound=self.los_upper_bound,
            )
            test_model.set_params(
                avg_los_constraint=base_avg_los,
                max_utilization=scenario.max_utilization,
                emergency_capacity=scenario.emergency_capacity,
                target_turnover=scenario.target_turnover,
            )

            try:
                cp_model = test_model.build_model(objective)
                solver = CpSolver()
                solver.parameters.max_time_in_seconds = 10  # 短超时

                status = solver.solve(cp_model)
                feasible = status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

                sensitivity_data["feasible"].append(feasible)

                if feasible:
                    avg_los_val = (
                        solver.value(test_model.avg_los) if test_model.avg_los else None
                    )
                    utilization_val = (
                        solver.value(test_model.bed_utilization)
                        if test_model.bed_utilization
                        else None
                    )
                    sensitivity_data["avg_los"].append(
                        int(avg_los_val) if avg_los_val else None
                    )
                    sensitivity_data["utilization"].append(
                        int(utilization_val) if utilization_val else None
                    )
                else:
                    sensitivity_data["avg_los"].append(None)
                    sensitivity_data["utilization"].append(None)

            except Exception:
                sensitivity_data["feasible"].append(False)
                sensitivity_data["avg_los"].append(None)
                sensitivity_data["utilization"].append(None)

        return sensitivity_data

    def run_los_sensitivity_analysis(
        self,
        scenario: ScenarioParams,
        los_range: Tuple[float, float] = (3.0, 15.0),
        los_step: float = 0.5,
    ) -> List[LOSSensitivityResult]:
        """
        运行住院日上限灵敏度分析

        探索不同住院日上限对所需床位数的影响。

        Args:
            scenario: 场景参数
            los_range: 住院日上限范围 (min, max)
            los_step: 住院日步长

        Returns:
            LOSSensitivityResult 列表
        """
        results = []

        los_values = []
        current = los_range[0]
        while current <= los_range[1]:
            los_values.append(round(current, 1))
            current += los_step

        for los_constraint in los_values:
            test_scenario = ScenarioParams(
                name=f"los_sensitivity_{los_constraint}",
                target_turnover=scenario.target_turnover,
                avg_los_constraint=los_constraint,
                max_utilization=scenario.max_utilization,
                emergency_capacity=scenario.emergency_capacity,
                nurse_to_patient_ratio=scenario.nurse_to_patient_ratio,
            )

            result = self._quick_solve(test_scenario)

            los_result = LOSSensitivityResult(
                los_constraint=los_constraint,
                required_beds=(
                    result.num_beds
                    if result.status in (SolveStatus.OPTIMAL, SolveStatus.FEASIBLE)
                    else None
                ),
                utilization=(
                    float(result.bed_utilization) if result.bed_utilization else None
                ),
                feasible=result.status in (SolveStatus.OPTIMAL, SolveStatus.FEASIBLE),
            )
            results.append(los_result)

        return results

    def compute_constraint_marginal_values(
        self,
        scenario: ScenarioParams,
        num_beds_range: Tuple[int, int] = (10, 100),
    ) -> List[ConstraintMarginalValue]:
        """
        计算各约束条件的边际值

        边际值表示每增加1单位床位，约束松绑的程度。

        Args:
            scenario: 场景参数
            num_beds_range: 床位数分析范围

        Returns:
            ConstraintMarginalValue 列表
        """
        marginal_values = []

        # 使用 bed stepping 分析
        sensitivity_data = {
            "num_beds": [],
            "utilization": [],
            "feasible": [],
        }

        base_avg_los = scenario.avg_los_constraint or 7.0

        for num_beds in range(num_beds_range[0], min(num_beds_range[1] + 1, 101), 5):
            test_model = ConstraintModel(
                num_beds_range=(num_beds, num_beds),
                los_upper_bound=self.los_upper_bound,
            )
            test_model.set_params(
                avg_los_constraint=base_avg_los,
                max_utilization=scenario.max_utilization,
                emergency_capacity=scenario.emergency_capacity,
                target_turnover=scenario.target_turnover,
            )

            try:
                cp_model = test_model.build_model(ObjectiveType.MINIMIZE_BEDS)
                solver = CpSolver()
                solver.parameters.max_time_in_seconds = 10

                status = solver.solve(cp_model)
                feasible = status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

                sensitivity_data["num_beds"].append(num_beds)
                sensitivity_data["feasible"].append(feasible)

                if feasible:
                    utilization_val = (
                        solver.value(test_model.bed_utilization)
                        if test_model.bed_utilization
                        else None
                    )
                    sensitivity_data["utilization"].append(
                        int(utilization_val) if utilization_val else None
                    )
                else:
                    sensitivity_data["utilization"].append(None)

            except Exception:
                sensitivity_data["feasible"].append(False)
                sensitivity_data["utilization"].append(None)

        # 计算利用率边际改善
        prev_feasible_util = None
        for i in range(len(sensitivity_data["num_beds"])):
            beds = sensitivity_data["num_beds"][i]
            feasible = sensitivity_data["feasible"][i]
            util = sensitivity_data["utilization"][i]

            if feasible and util is not None:
                if prev_feasible_util is not None:
                    marginal_util_reduction = prev_feasible_util - util
                    beds_delta = beds - (sensitivity_data["num_beds"][i - 1])

                    if beds_delta > 0:
                        marginal_per_bed = marginal_util_reduction / beds_delta

                        marginal_values.append(
                            ConstraintMarginalValue(
                                constraint_name="床位利用率",
                                marginal_value=marginal_per_bed,
                                at_beds=beds,
                                utilization_at_point=util,
                                is_binding=marginal_per_bed
                                > 5,  # 利用率下降>5%视为绑定约束
                            )
                        )

                prev_feasible_util = util

        return marginal_values

    def run_full_sensitivity_analysis(
        self,
        scenario: ScenarioParams,
        bed_range: Tuple[int, int] = (10, 200),
        bed_step: int = 5,
    ) -> Dict[str, Any]:
        """
        运行完整灵敏度分析

        整合床位步进分析、LOS灵敏度和约束边际值计算。

        Args:
            scenario: 场景参数
            bed_range: 床位数范围
            bed_step: 步长

        Returns:
            完整的灵敏度分析结果字典
        """
        # 1. 床位步进灵敏度分析
        sensitivity_data = {
            "num_beds": [],
            "avg_los": [],
            "utilization": [],
            "feasible": [],
        }

        base_avg_los = scenario.avg_los_constraint or 7.0

        for num_beds in range(bed_range[0], min(bed_range[1] + 1, 201), bed_step):
            sensitivity_data["num_beds"].append(num_beds)

            test_model = ConstraintModel(
                num_beds_range=(num_beds, num_beds),
                los_upper_bound=self.los_upper_bound,
            )
            test_model.set_params(
                avg_los_constraint=base_avg_los,
                max_utilization=scenario.max_utilization,
                emergency_capacity=scenario.emergency_capacity,
                target_turnover=scenario.target_turnover,
            )

            try:
                cp_model = test_model.build_model(ObjectiveType.MINIMIZE_BEDS)
                solver = CpSolver()
                solver.parameters.max_time_in_seconds = 10

                status = solver.solve(cp_model)
                feasible = status in (cp_model.OPTIMAL, cp_model.FEASIBLE)

                sensitivity_data["feasible"].append(feasible)

                if feasible:
                    avg_los_val = (
                        solver.value(test_model.avg_los) if test_model.avg_los else None
                    )
                    utilization_val = (
                        solver.value(test_model.bed_utilization)
                        if test_model.bed_utilization
                        else None
                    )
                    sensitivity_data["avg_los"].append(
                        int(avg_los_val) if avg_los_val else None
                    )
                    sensitivity_data["utilization"].append(
                        int(utilization_val) if utilization_val else None
                    )
                else:
                    sensitivity_data["avg_los"].append(None)
                    sensitivity_data["utilization"].append(None)

            except Exception:
                sensitivity_data["feasible"].append(False)
                sensitivity_data["avg_los"].append(None)
                sensitivity_data["utilization"].append(None)

        # 2. 识别临界点
        critical_point = self._find_critical_point_in_data(sensitivity_data)

        # 3. 计算边际改善
        marginal_improvements = self._compute_marginal_improvements(sensitivity_data)

        # 4. LOS灵敏度分析
        los_sensitivity = self.run_los_sensitivity_analysis(scenario)

        return {
            "bed_sensitivity": sensitivity_data,
            "critical_point": critical_point,
            "marginal_improvements": marginal_improvements,
            "los_sensitivity": [
                {
                    "los_constraint": r.los_constraint,
                    "required_beds": r.required_beds,
                    "utilization": r.utilization,
                    "feasible": r.feasible,
                }
                for r in los_sensitivity
            ],
        }

    def _find_critical_point_in_data(
        self,
        sensitivity_data: Dict[str, List],
    ) -> Optional[Dict[str, Any]]:
        """从灵敏度数据中识别临界点"""
        num_beds = sensitivity_data.get("num_beds", [])
        feasible = sensitivity_data.get("feasible", [])
        utilization = sensitivity_data.get("utilization", [])

        if not num_beds:
            return None

        # 找到第一个可行点
        first_feasible_idx = None
        for i, f in enumerate(feasible):
            if f:
                first_feasible_idx = i
                break

        if first_feasible_idx is None:
            return {
                "beds": None,
                "message": "在给定约束下无可行解",
                "is_critical": False,
            }

        first_feasible_beds = num_beds[first_feasible_idx]

        # 找到边际改善最大的点
        max_marginal = 0.0
        critical_beds = first_feasible_beds

        for i in range(1, len(num_beds)):
            if feasible[i] and feasible[i - 1]:
                prev_util = utilization[i - 1]
                curr_util = utilization[i]
                if prev_util is not None and curr_util is not None:
                    marginal = prev_util - curr_util
                    beds_delta = num_beds[i] - num_beds[i - 1]
                    if beds_delta > 0 and marginal > max_marginal:
                        max_marginal = marginal
                        critical_beds = num_beds[i]

        is_critical = max_marginal > 10

        return {
            "beds": critical_beds,
            "utilization_improvement": max_marginal,
            "message": (
                f"临界床位数: {critical_beds}，边际改善: {max_marginal:.1f}%"
                if is_critical
                else f"最低需要 {first_feasible_beds} 张床位"
            ),
            "is_critical": is_critical,
        }

    def _compute_marginal_improvements(
        self,
        sensitivity_data: Dict[str, List],
    ) -> List[Dict[str, Any]]:
        """计算边际改善数据"""
        num_beds = sensitivity_data.get("num_beds", [])
        feasible = sensitivity_data.get("feasible", [])
        utilization = sensitivity_data.get("utilization", [])

        marginals = []

        for i in range(1, len(num_beds)):
            if feasible[i] and feasible[i - 1]:
                prev_util = utilization[i - 1]
                curr_util = utilization[i]
                if prev_util is not None and curr_util is not None:
                    marginal = prev_util - curr_util
                    beds_delta = num_beds[i] - num_beds[i - 1]

                    if beds_delta > 0:
                        marginals.append(
                            {
                                "from_beds": num_beds[i - 1],
                                "to_beds": num_beds[i],
                                "utilization_change": marginal,
                                "marginal_per_bed": marginal / beds_delta,
                            }
                        )

        return marginals

    def _run_pareto_analysis(
        self,
        scenario: ScenarioParams,
    ) -> List[Dict[str, Any]]:
        """
        运行帕累托前沿分析

        探索床位数与周转率之间的权衡关系。

        Args:
            scenario: 场景参数

        Returns:
            帕累托前沿数据列表
        """
        pareto_points = []

        # 目标周转率从低到高扫描
        target_turnovers = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0]

        for target_turnover in target_turnovers:
            test_scenario = self.scenario_generator.get_scenario(
                "normal",
                name=f"pareto_{target_turnover}",
                target_turnover=target_turnover,
                avg_los_constraint=scenario.avg_los_constraint,
                max_utilization=scenario.max_utilization,
                emergency_capacity=scenario.emergency_capacity,
                max_los_constraint=scenario.max_los_constraint,
            )

            result = self._quick_solve(test_scenario)

            if result.status in (SolveStatus.OPTIMAL, SolveStatus.FEASIBLE):
                pareto_points.append(
                    {
                        "target_turnover": target_turnover,
                        "required_beds": result.num_beds,
                        "avg_los": result.avg_los,
                        "utilization": result.bed_utilization,
                        "feasible": True,
                    }
                )
            else:
                pareto_points.append(
                    {
                        "target_turnover": target_turnover,
                        "required_beds": None,
                        "avg_los": None,
                        "utilization": None,
                        "feasible": False,
                    }
                )

        return pareto_points

    def _quick_solve(self, scenario: ScenarioParams) -> SolveResult:
        """
        快速求解（用于灵敏度分析和帕累托分析）

        Args:
            scenario: 场景参数

        Returns:
            SolveResult 求解结果
        """
        result = SolveResult(status=SolveStatus.UNKNOWN)

        model = ConstraintModel(
            num_beds_range=self.num_beds_range,
            los_upper_bound=self.los_upper_bound,
        )
        model.set_params(
            avg_los_constraint=scenario.avg_los_constraint,
            max_utilization=scenario.max_utilization,
            emergency_capacity=scenario.emergency_capacity,
            target_turnover=scenario.target_turnover,
        )

        try:
            cp_model = model.build_model(ObjectiveType.MINIMIZE_BEDS)
            solver = CpSolver()
            solver.parameters.max_time_in_seconds = 15
            status = solver.solve(cp_model)

            result.status = self._map_cp_status(status)

            if result.status in (SolveStatus.OPTIMAL, SolveStatus.FEASIBLE):
                result.num_beds = (
                    solver.value(model.num_beds) if model.num_beds is not None else None
                )
                result.avg_los = (
                    solver.value(model.avg_los) if model.avg_los is not None else None
                )
                result.bed_utilization = (
                    solver.value(model.bed_utilization)
                    if model.bed_utilization is not None
                    else None
                )

        except Exception as e:
            result.warnings.append(f"快速求解异常: {str(e)}")

        return result

    def find_critical_point(
        self,
        scenario: ScenarioParams,
    ) -> Optional[Dict[str, Any]]:
        """
        寻找临界点

        识别床位数小幅增加导致关键指标大幅改善的点。

        Args:
            scenario: 场景参数

        Returns:
            临界点信息字典
        """
        # 运行灵敏度分析获取数据
        sensitivity_data = self._run_sensitivity_analysis(
            scenario, ObjectiveType.MINIMIZE_BEDS
        )

        if not sensitivity_data or "num_beds" not in sensitivity_data:
            return None

        num_beds_list = sensitivity_data["num_beds"]
        feasible_list = sensitivity_data["feasible"]

        # 找到第一个可行点
        first_feasible_idx = None
        for i, feasible in enumerate(feasible_list):
            if feasible:
                first_feasible_idx = i
                break

        if first_feasible_idx is None:
            return {
                "critical_beds": None,
                "message": "在给定约束下无可行解",
                "suggestion": self._get_infeasibility_suggestion(scenario),
            }

        critical_beds = num_beds_list[first_feasible_idx]

        # 检查是否有临界改善点（床位增加导致利用率大幅下降）
        marginal_values = []
        for i in range(1, len(num_beds_list)):
            if sensitivity_data["feasible"][i] and sensitivity_data["feasible"][i - 1]:
                prev_util = sensitivity_data["utilization"][i - 1]
                curr_util = sensitivity_data["utilization"][i]
                if prev_util is not None and curr_util is not None:
                    marginal = prev_util - curr_util
                    marginal_values.append((num_beds_list[i], marginal))

        # 找到边际改善最大的点
        critical_point = None
        if marginal_values:
            max_marginal = max(marginal_values, key=lambda x: x[1])
            if max_marginal[1] > 10:  # 利用率改善超过10%视为临界点
                critical_point = {
                    "beds": max_marginal[0],
                    "utilization_improvement": max_marginal[1],
                }

        return {
            "critical_beds": critical_beds,
            "marginal_points": marginal_values,
            "critical_point": critical_point,
            "message": f"最低需要 {critical_beds} 张床位才能满足约束",
        }

    def _get_infeasibility_suggestion(self, scenario: ScenarioParams) -> str:
        """
        生成无解时的降级建议

        Args:
            scenario: 场景参数

        Returns:
            建议字符串
        """
        suggestions = []

        if scenario.avg_los_constraint and scenario.avg_los_constraint < 5.0:
            suggestions.append(
                f"平均住院日上限 {scenario.avg_los_constraint} 天过短，建议放宽至 5-7 天"
            )

        if scenario.target_turnover and scenario.target_turnover > 3.5:
            suggestions.append(
                f"目标周转率 {scenario.target_turnover} 过高，建议降低至 3.0-3.5"
            )

        if scenario.max_utilization and scenario.max_utilization < 0.80:
            suggestions.append(
                f"床位利用率上限 {scenario.max_utilization*100:.0f}% 过低，建议提高至 80-85%"
            )

        if scenario.emergency_capacity and scenario.emergency_capacity > 10:
            suggestions.append(
                f"急诊入口容量 {scenario.emergency_capacity} 人/天过高，建议降低"
            )

        if not suggestions:
            suggestions.append("请检查输入参数是否合理，或尝试放宽部分约束")

        return "; ".join(suggestions)

    def get_downgrade_suggestions(self, scenario: ScenarioParams) -> List[str]:
        """
        获取降级建议列表

        当标准场景无解时，提供多种降级方案。

        Args:
            scenario: 场景参数

        Returns:
            降级建议列表
        """
        suggestions = []

        # 方案1：放宽住院日约束
        if scenario.avg_los_constraint:
            relaxed_los = min(scenario.avg_los_constraint + 2, 15)
            suggestions.append(
                {
                    "type": "放宽住院日约束",
                    "change": f"{scenario.avg_los_constraint}天 → {relaxed_los}天",
                    "scenario": ScenarioParams(
                        name="relaxed_los",
                        avg_los_constraint=relaxed_los,
                        max_utilization=scenario.max_utilization,
                        target_turnover=scenario.target_turnover,
                        emergency_capacity=scenario.emergency_capacity,
                    ),
                }
            )

        # 方案2：降低周转率目标
        if scenario.target_turnover:
            relaxed_turnover = max(scenario.target_turnover - 0.5, 2.0)
            suggestions.append(
                {
                    "type": "降低周转率目标",
                    "change": f"{scenario.target_turnover} → {relaxed_turnover}",
                    "scenario": ScenarioParams(
                        name="relaxed_turnover",
                        avg_los_constraint=scenario.avg_los_constraint,
                        max_utilization=scenario.max_utilization,
                        target_turnover=relaxed_turnover,
                        emergency_capacity=scenario.emergency_capacity,
                    ),
                }
            )

        # 方案3：提高利用率上限
        if scenario.max_utilization:
            relaxed_util = min(scenario.max_utilization + 0.05, 0.95)
            suggestions.append(
                {
                    "type": "提高利用率上限",
                    "change": f"{scenario.max_utilization*100:.0f}% → {relaxed_util*100:.0f}%",
                    "scenario": ScenarioParams(
                        name="relaxed_util",
                        avg_los_constraint=scenario.avg_los_constraint,
                        max_utilization=relaxed_util,
                        target_turnover=scenario.target_turnover,
                        emergency_capacity=scenario.emergency_capacity,
                    ),
                }
            )

        # 方案4：使用宽松预设场景
        suggestions.append(
            {
                "type": "使用宽松预设场景",
                "change": "RELAXED 预设参数",
                "scenario": ScenarioPresets.RELAXED,
            }
        )

        return suggestions

    def solve_with_scenario_name(
        self,
        scenario_name: str = "normal",
        **overrides,
    ) -> SolveResult:
        """
        通过场景名称求解

        Args:
            scenario_name: 预定义场景名称
            **overrides: 参数覆盖

        Returns:
            SolveResult 求解结果
        """
        scenario = self.scenario_generator.get_scenario(scenario_name, **overrides)
        return self.solve(scenario)

    def benchmark(
        self,
        scenario: ScenarioParams,
        num_runs: int = 3,
    ) -> Dict[str, float]:
        """
        基准测试

        Args:
            scenario: 场景参数
            num_runs: 运行次数

        Returns:
            基准测试结果
        """
        times = []

        for _ in range(num_runs):
            result = self.solve(scenario, enable_pulp_fallback=False)
            if result.status in (SolveStatus.OPTIMAL, SolveStatus.FEASIBLE):
                times.append(result.solve_time)

        if not times:
            return {"mean": None, "min": None, "max": None, "runs": 0}

        return {
            "mean": sum(times) / len(times),
            "min": min(times),
            "max": max(times),
            "runs": len(times),
        }


def create_solver_engine(
    num_beds_range: Tuple[int, int] = (5, 200),
    timeout_seconds: int = 60,
) -> SolverEngine:
    """
    创建求解器引擎的便捷函数

    Args:
        num_beds_range: 床位数搜索范围
        timeout_seconds: 超时时间

    Returns:
        SolverEngine 实例
    """
    return SolverEngine(
        num_beds_range=num_beds_range,
        timeout_seconds=timeout_seconds,
    )


def quick_solve(
    scenario_name: str = "normal",
    num_beds_range: Tuple[int, int] = (5, 200),
) -> SolveResult:
    """
    快速求解的便捷函数

    Args:
        scenario_name: 场景名称
        num_beds_range: 床位数范围

    Returns:
        SolveResult 求解结果
    """
    engine = create_solver_engine(num_beds_range=num_beds_range)
    return engine.solve_with_scenario_name(scenario_name)
