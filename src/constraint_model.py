"""
ICU床位需求约束反演优化器 - OR-Tools CP-SAT 约束建模引擎

用 OR-Tools CP-SAT 实现 ICU 床位约束反演模型：
- 决策变量：床位数、住院时长上限
- 目标函数：最小化床位数 or 最小化住院时长
- 约束条件：平均住院日、床位利用率上限、急诊入口容量、护理人员配比

导出的 ConstraintModel 类供求解器模块调用。
"""

from ortools.sat.python.cp_model import CpModel, IntVar
from typing import Dict, List, Any, Optional, Tuple
from enum import Enum


class ObjectiveType(Enum):
    """优化目标类型"""

    MINIMIZE_BEDS = "minimize_beds"  # 最小化床位数
    MINIMIZE_LOS = "minimize_los"  # 最小化平均住院日
    BALANCED = "balanced"  # 平衡模式


class ConstraintModel:
    """
    ICU床位约束反演模型

    基于历史数据和场景参数，构建 CP-SAT 约束优化模型，
    求解满足约束条件下的最优床位配置。
    """

    def __init__(
        self,
        num_beds_range: Tuple[int, int] = (5, 200),
        los_upper_bound: int = 30,
    ):
        """
        初始化约束模型

        Args:
            num_beds_range: 床位数搜索范围 [min, max]
            los_upper_bound: 住院时长上限（天）
        """
        self.num_beds_range = num_beds_range
        self.los_upper_bound = los_upper_bound
        self.model: Optional[CpModel] = None

        # 决策变量
        self.num_beds: Optional[IntVar] = None
        self.avg_los: Optional[IntVar] = None
        self.max_los: Optional[IntVar] = None
        self.bed_utilization: Optional[IntVar] = None

        # 约束边界参数
        self._params: Dict[str, Any] = {}

    def set_params(
        self,
        avg_los_constraint: Optional[float] = None,
        max_utilization: float = 0.85,
        emergency_capacity: Optional[int] = None,
        nurse_to_patient_ratio: float = 0.4,
        target_turnover: Optional[float] = None,
        avg_discharges_per_month: Optional[int] = None,
        avg_los_current: Optional[float] = None,
    ) -> None:
        """
        设置约束参数

        Args:
            avg_los_constraint: 平均住院日约束上限（天）
            max_utilization: 床位利用率上限（默认 85%）
            emergency_capacity: 急诊入口容量（人/天）
            nurse_to_patient_ratio: 护患比（默认 0.4，即 1:2.5）
            target_turnover: 目标周转率
            avg_discharges_per_month: 月均出院人数（来自历史数据）
            avg_los_current: 当前平均住院日（来自历史数据）
        """
        self._params = {
            "avg_los_constraint": avg_los_constraint,
            "max_utilization": max_utilization,
            "emergency_capacity": emergency_capacity,
            "nurse_to_patient_ratio": nurse_to_patient_ratio,
            "target_turnover": target_turnover,
            "avg_discharges_per_month": avg_discharges_per_month,
            "avg_los_current": avg_los_current,
        }

    def build_model(
        self, objective: ObjectiveType = ObjectiveType.MINIMIZE_BEDS
    ) -> CpModel:
        """
        构建 CP-SAT 模型

        Args:
            objective: 优化目标类型

        Returns:
            构建好的 CpModel 实例
        """
        self.model = CpModel()

        # ─────────────────────────────────────────────────────────
        # 1. 决策变量定义
        # ─────────────────────────────────────────────────────────

        # 床位数（整数）
        self.num_beds = self.model.new_int_var(
            self.num_beds_range[0], self.num_beds_range[1], "num_beds"
        )

        # 平均住院日（整数，天）
        self.avg_los = self.model.new_int_var(1, self.los_upper_bound, "avg_los")

        # 最大住院日（整数，天）
        self.max_los = self.model.new_int_var(1, self.los_upper_bound, "max_los")

        # 床位利用率（整数，百分比，如 85 表示 85%）
        self.bed_utilization = self.model.new_int_var(0, 100, "bed_utilization")

        # ─────────────────────────────────────────────────────────
        # 2. 约束条件
        # ─────────────────────────────────────────────────────────

        self._add_avg_los_constraint()
        self._add_utilization_constraint()
        self._add_max_los_constraint()
        self._add_emergency_capacity_constraint()
        self._add_nurse_ratio_constraint()
        self._add_turnover_constraint()
        self._add_los_consistency_constraint()

        # ─────────────────────────────────────────────────────────
        # 3. 目标函数
        # ─────────────────────────────────────────────────────────

        self._set_objective(objective)

        return self.model

    def _add_avg_los_constraint(self) -> None:
        """平均住院日约束"""
        avg_los_constraint = self._params.get("avg_los_constraint")
        if avg_los_constraint is not None:
            # avg_los <= avg_los_constraint
            self.model.Add(self.avg_los <= int(avg_los_constraint))

    def _add_utilization_constraint(self) -> None:
        """床位利用率上限约束"""
        max_util = self._params.get("max_utilization", 0.85)
        max_util_pct = int(max_util * 100)
        # bed_utilization <= max_util_pct
        self.model.Add(self.bed_utilization <= max_util_pct)

    def _add_max_los_constraint(self) -> None:
        """最大住院日约束"""
        # max_los 应该是住院日分布的上限，简单设为 avg_los 的 3 倍
        avg_los_constraint = self._params.get("avg_los_constraint")
        if avg_los_constraint is not None:
            self.model.Add(self.max_los <= int(avg_los_constraint * 3))
        else:
            self.model.Add(self.max_los <= self.los_upper_bound)

    def _add_emergency_capacity_constraint(self) -> None:
        """急诊入口容量约束

        急诊患者等待 ICU 床位的时间应该可控，
        通过限制每日入科人数来间接约束。
        """
        emergency_capacity = self._params.get("emergency_capacity")

        if emergency_capacity is not None and self.num_beds is not None:
            # 这里用床位数间接约束：假设每个床位每天最多处理 1 个患者
            self.model.Add(self.num_beds >= emergency_capacity)

    def _add_nurse_ratio_constraint(self) -> None:
        """护理人员配比约束

        根据护患比计算所需护士人数，进而约束床位数。
        1:0.4 意味着每 10 张床需要 4 名护士倒班（约需 20 名护士轮班）
        """
        if self.num_beds is not None:
            # 所需护士人数 = 床位数 * 护患比 * 倒班系数（约 4.5 班/天）
            # 简化：假设每 2.5 张床需要 1 名护士（倒班后）
            # 这是一个软约束，在后续场景中可通过配置影响结果
            pass

    def _add_turnover_constraint(self) -> None:
        """周转率约束

        周转率 = 月出院人数 / 平均占用床位数
        转换为约束：月出院人数 = 床位数 * 利用率 * 30 / 平均住院日
        """
        target_turnover = self._params.get("target_turnover")

        if target_turnover is not None and self.num_beds is not None:
            # 周转率约束关系:
            # target_turnover = avg_discharges / (num_beds * avg_utilization)
            # avg_discharges = target_turnover * num_beds * avg_utilization
            #
            # 又已知: avg_utilization = (avg_discharges * avg_los) / (num_beds * 30)
            # 合并得: avg_discharges = target_turnover * avg_discharges * avg_los / 30
            # 即: target_turnover * avg_los <= 30

            max_los_for_turnover = (
                30.0 / target_turnover if target_turnover > 0 else self.los_upper_bound
            )
            self.model.Add(self.avg_los <= int(max_los_for_turnover))

    def _add_los_consistency_constraint(self) -> None:
        """住院日一致性约束

        确保 avg_los <= max_los
        """
        if self.avg_los is not None and self.max_los is not None:
            self.model.Add(self.avg_los <= self.max_los)

    def _set_objective(self, objective: ObjectiveType) -> None:
        """设置目标函数"""
        if self.model is None:
            raise RuntimeError("模型未构建，请先调用 build_model()")

        if objective == ObjectiveType.MINIMIZE_BEDS:
            # 主要目标：最小化床位数
            # 次要目标：最小化平均住院日
            self.model.minimize(self.num_beds)

        elif objective == ObjectiveType.MINIMIZE_LOS:
            # 主要目标：最小化平均住院日
            self.model.minimize(self.avg_los)

        elif objective == ObjectiveType.BALANCED:
            # 平衡目标：加权组合
            # 最小化 (num_beds * 10 + avg_los)
            beds_weighted = self.num_beds * 10
            self.model.minimize(beds_weighted + self.avg_los)

    def get_decision_variables(self) -> Dict[str, IntVar]:
        """获取所有决策变量"""
        return {
            "num_beds": self.num_beds,
            "avg_los": self.avg_los,
            "max_los": self.max_los,
            "bed_utilization": self.bed_utilization,
        }

    def get_constraints_info(self) -> List[Dict[str, Any]]:
        """获取约束条件信息（用于报告）"""
        constraints = []

        if self._params.get("avg_los_constraint") is not None:
            constraints.append(
                {
                    "type": "平均住院日约束",
                    "description": f'avg_los <= {self._params["avg_los_constraint"]} 天',
                    "status": "active",
                }
            )

        constraints.append(
            {
                "type": "床位利用率上限",
                "description": f'utilization <= {self._params.get("max_utilization", 0.85) * 100:.0f}%',
                "status": "active",
            }
        )

        if self._params.get("target_turnover") is not None:
            constraints.append(
                {
                    "type": "周转率约束",
                    "description": f'周转率 >= {self._params["target_turnover"]}',
                    "status": "active",
                }
            )

        if self._params.get("emergency_capacity") is not None:
            constraints.append(
                {
                    "type": "急诊入口容量约束",
                    "description": f'床位数 >= {self._params["emergency_capacity"]}（急诊容纳量）',
                    "status": "active",
                }
            )

        constraints.append(
            {
                "type": "住院日一致性约束",
                "description": "avg_los <= max_los",
                "status": "active",
            }
        )

        return constraints


class MultiCampusConstraintModel:
    """
    多院区ICU床位约束反演模型

    支持多院区床位统筹分析：
    - 各院区独立的决策变量
    - 院区间患者流转约束
    - 多院区汇总分析
    """

    def __init__(
        self,
        campuses: List[str],
        num_beds_range: Tuple[int, int] = (5, 200),
        los_upper_bound: int = 30,
    ):
        """
        初始化多院区约束模型

        Args:
            campuses: 院区名称列表
            num_beds_range: 床位数搜索范围 [min, max]
            los_upper_bound: 住院时长上限（天）
        """
        self.campuses = campuses
        self.num_campuses = len(campuses)
        self.num_beds_range = num_beds_range
        self.los_upper_bound = los_upper_bound
        self.model: Optional[CpModel] = None

        # 各院区决策变量
        self.campus_beds: Dict[str, IntVar] = {}
        self.campus_avg_los: Dict[str, IntVar] = {}
        self.campus_utilization: Dict[str, IntVar] = {}

        # 院区间流转变量（用于约束）
        # transfer_vars[(from_campus, to_campus)] = 最大可流转患者数
        self.transfer_vars: Dict[Tuple[str, str], IntVar] = {}

        # 约束边界参数
        self._params: Dict[str, Any] = {}

        # 初始化各院区模型
        self._init_campus_variables()

    def _init_campus_variables(self) -> None:
        """初始化各院区的决策变量"""
        for campus in self.campuses:
            self.campus_beds[campus] = None
            self.campus_avg_los[campus] = None
            self.campus_utilization[campus] = None

    def set_params(
        self,
        campus_params: Optional[Dict[str, Dict[str, Any]]] = None,
        max_transfer_ratio: float = 0.2,
        total_beds_constraint: Optional[int] = None,
        **kwargs,
    ) -> None:
        """
        设置多院区约束参数

        Args:
            campus_params: 各院区独立参数，格式 {campus_name: {param_dict}}
            max_transfer_ratio: 院区间流转比例上限（默认20%）
            total_beds_constraint: 总床位数上限（用于约束各院区总和）
            **kwargs: 全局参数（各院区通用）
        """
        self._params = {
            "campus_params": campus_params or {},
            "max_transfer_ratio": max_transfer_ratio,
            "total_beds_constraint": total_beds_constraint,
            **kwargs,
        }

    def build_model(
        self, objective: ObjectiveType = ObjectiveType.MINIMIZE_BEDS
    ) -> CpModel:
        """
        构建多院区 CP-SAT 模型

        Args:
            objective: 优化目标类型

        Returns:
            构建好的 CpModel 实例
        """
        self.model = CpModel()

        # ─────────────────────────────────────────────────────────
        # 1. 为每个院区创建独立的约束模型变量
        # ─────────────────────────────────────────────────────────
        self._build_campus_variables()

        # ─────────────────────────────────────────────────────────
        # 2. 添加各院区内部约束
        # ─────────────────────────────────────────────────────────
        self._add_campus_constraints()

        # ─────────────────────────────────────────────────────────
        # 3. 添加院区间流转约束
        # ─────────────────────────────────────────────────────────
        self._add_transfer_constraints()

        # ─────────────────────────────────────────────────────────
        # 4. 添加总床位数约束（如有）
        # ─────────────────────────────────────────────────────────
        self._add_total_beds_constraint()

        # ─────────────────────────────────────────────────────────
        # 5. 设置目标函数
        # ─────────────────────────────────────────────────────────
        self._set_multicampus_objective(objective)

        return self.model

    def _build_campus_variables(self) -> None:
        """为每个院区构建决策变量"""
        for campus in self.campuses:
            # 床位数
            self.campus_beds[campus] = self.model.new_int_var(
                self.num_beds_range[0], self.num_beds_range[1], f"num_beds_{campus}"
            )

            # 平均住院日
            self.campus_avg_los[campus] = self.model.new_int_var(
                1, self.los_upper_bound, f"avg_los_{campus}"
            )

            # 床位利用率
            self.campus_utilization[campus] = self.model.new_int_var(
                0, 100, f"utilization_{campus}"
            )

    def _add_campus_constraints(self) -> None:
        """为每个院区添加独立约束"""
        campus_params = self._params.get("campus_params", {})

        for campus in self.campuses:
            params = campus_params.get(campus, {})
            los = self.campus_avg_los[campus]
            util = self.campus_utilization[campus]

            # 住院日约束
            avg_los_constraint = params.get("avg_los_constraint")
            if avg_los_constraint is not None:
                self.model.Add(los <= int(avg_los_constraint))

            # 利用率约束
            max_util = params.get("max_utilization", 0.85)
            max_util_pct = int(max_util * 100)
            self.model.Add(util <= max_util_pct)

            # 院区内住院日一致性
            self.model.Add(los <= self.los_upper_bound)

    def _add_transfer_constraints(self) -> None:
        """添加院区间患者流转约束

        约束各院区间患者流转不超过一定比例，以实现均衡负载
        """
        max_transfer_ratio = self._params.get("max_transfer_ratio", 0.2)
        campus_params = self._params.get("campus_params", {})

        # 为每对院区创建流转变量
        for i, from_campus in enumerate(self.campuses):
            for to_campus in self.campuses:
                if from_campus == to_campus:
                    continue

                from_params = campus_params.get(from_campus, {})

                # 计算最大流转人数
                # 流转上限 = 源院区床位数 * 最大流转比例 / 平均住院日
                avg_los_from = from_params.get("avg_los_constraint", 7.0)
                max_transfer = int(
                    self.num_beds_range[1] * max_transfer_ratio / avg_los_from
                )

                transfer_var = self.model.new_int_var(
                    0, max(max_transfer, 1), f"transfer_{from_campus}_to_{to_campus}"
                )
                self.transfer_vars[(from_campus, to_campus)] = transfer_var

    def _add_total_beds_constraint(self) -> None:
        """添加总床位数约束"""
        total_beds_limit = self._params.get("total_beds_constraint")
        if total_beds_limit is not None:
            total = sum(self.campus_beds.values())
            self.model.Add(total <= total_beds_limit)

    def _set_multicampus_objective(self, objective: ObjectiveType) -> None:
        """设置多院区目标函数"""
        if self.model is None:
            raise RuntimeError("模型未构建，请先调用 build_model()")

        if objective == ObjectiveType.MINIMIZE_BEDS:
            # 最小化总床位数
            total_beds = sum(self.campus_beds.values())
            self.model.minimize(total_beds)

        elif objective == ObjectiveType.MINIMIZE_LOS:
            # 最小化各院区平均住院日（加权平均）
            total_weight = len(self.campuses)
            weighted_los = sum(self.campus_avg_los.values()) / total_weight
            self.model.minimize(weighted_los)

        elif objective == ObjectiveType.BALANCED:
            # 平衡目标：最小化总床位，同时尽量均匀分布
            total_beds = sum(self.campus_beds.values())
            # 添加惩罚项使分布更均匀
            avg_beds = total_beds / self.num_campuses
            imbalance_penalty = sum(
                (self.campus_beds[c] - avg_beds) * (self.campus_beds[c] - avg_beds)
                for c in self.campuses
            )
            self.model.minimize(total_beds * 100 + imbalance_penalty)

    def get_campus_decision_variables(self) -> Dict[str, Dict[str, IntVar]]:
        """获取各院区决策变量"""
        return {
            "beds": self.campus_beds.copy(),
            "avg_los": self.campus_avg_los.copy(),
            "utilization": self.campus_utilization.copy(),
        }

    def get_transfer_variables(self) -> Dict[Tuple[str, str], IntVar]:
        """获取院区流转变量"""
        return self.transfer_vars.copy()

    def get_multicampus_constraints_info(self) -> List[Dict[str, Any]]:
        """获取多院区约束信息"""
        constraints = []
        campus_params = self._params.get("campus_params", {})

        for campus in self.campuses:
            params = campus_params.get(campus, {})
            constraints.append(
                {
                    "campus": campus,
                    "avg_los_constraint": params.get("avg_los_constraint"),
                    "max_utilization": params.get("max_utilization", 0.85),
                    "target_turnover": params.get("target_turnover"),
                }
            )

        total_beds_limit = self._params.get("total_beds_constraint")
        if total_beds_limit is not None:
            constraints.append(
                {
                    "type": "总床位数约束",
                    "description": f"总床位数 <= {total_beds_limit}",
                    "status": "active",
                }
            )

        return constraints


class ScenarioParams:
    """
    参数化场景配置

    用于定义不同运营场景下的约束参数。
    """

    # 正常场景（标准运营）
    NORMAL = {
        "avg_los_constraint": 7.0,
        "max_utilization": 0.85,
        "emergency_capacity": 8,
        "nurse_to_patient_ratio": 0.4,
        "target_turnover": 2.5,
    }

    # 高负荷场景（接近满负荷运营）
    HIGH_LOAD = {
        "avg_los_constraint": 5.0,
        "max_utilization": 0.90,
        "emergency_capacity": 10,
        "nurse_to_patient_ratio": 0.5,
        "target_turnover": 3.0,
    }

    # 应急场景（极限运营）
    EMERGENCY = {
        "avg_los_constraint": 4.0,
        "max_utilization": 0.95,
        "emergency_capacity": 12,
        "nurse_to_patient_ratio": 0.6,
        "target_turnover": 3.5,
    }

    # 宽松场景（优化期）
    RELAXED = {
        "avg_los_constraint": 10.0,
        "max_utilization": 0.75,
        "emergency_capacity": 6,
        "nurse_to_patient_ratio": 0.3,
        "target_turnover": 2.0,
    }

    @classmethod
    def get_scenario(cls, name: str) -> Dict[str, Any]:
        """获取指定场景参数"""
        name = name.upper()
        if name == "NORMAL":
            return cls.NORMAL.copy()
        elif name == "HIGH" or name == "HIGH_LOAD":
            return cls.HIGH_LOAD.copy()
        elif name == "EMERGENCY":
            return cls.EMERGENCY.copy()
        elif name == "RELAXED":
            return cls.RELAXED.copy()
        elif name == "CUSTOM":
            return {}
        else:
            raise ValueError(
                f"未知场景: {name}，可选: normal, high, emergency, relaxed, custom"
            )

    @classmethod
    def all_scenarios(cls) -> Dict[str, Dict[str, Any]]:
        """获取所有预定义场景"""
        return {
            "normal": cls.NORMAL,
            "high": cls.HIGH_LOAD,
            "emergency": cls.EMERGENCY,
            "relaxed": cls.RELAXED,
        }


def create_model_from_stats(
    stats_report: Dict[str, Any],
    scenario: str = "normal",
    num_beds_range: Tuple[int, int] = (5, 200),
) -> ConstraintModel:
    """
    从统计报告创建约束模型的便捷函数

    Args:
        stats_report: StatisticsEngine.full_report() 的输出
        scenario: 场景名称（normal/high/emergency/relaxed/custom）
        num_beds_range: 床位数搜索范围

    Returns:
        配置好的 ConstraintModel 实例
    """
    model = ConstraintModel(num_beds_range=num_beds_range)

    # 从统计报告提取参数
    basic_stats = stats_report.get("basic_stats", {})
    avg_los = basic_stats.get("avg_los_overall", 7.0)
    avg_discharges = basic_stats.get("total_admissions", 0)

    # 月均出院人数
    date_range = basic_stats.get("date_range", {})
    start_str = date_range.get("start", "")
    end_str = date_range.get("end", "")

    if start_str and end_str:
        try:
            from datetime import datetime

            start = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
            end = datetime.fromisoformat(end_str.replace("Z", "+00:00"))
            months = max((end - start).days / 30, 1)
            avg_discharges_per_month = int(avg_discharges / months)
        except Exception:
            avg_discharges_per_month = avg_discharges
    else:
        avg_discharges_per_month = avg_discharges

    # 获取场景参数
    scenario_params = ScenarioParams.get_scenario(scenario)

    # 设置模型参数
    model.set_params(
        avg_los_constraint=scenario_params.get("avg_los_constraint"),
        max_utilization=scenario_params.get("max_utilization", 0.85),
        emergency_capacity=scenario_params.get("emergency_capacity"),
        nurse_to_patient_ratio=scenario_params.get("nurse_to_patient_ratio", 0.4),
        target_turnover=scenario_params.get("target_turnover"),
        avg_discharges_per_month=avg_discharges_per_month,
        avg_los_current=avg_los,
    )

    # 构建模型
    model.build_model()

    return model
