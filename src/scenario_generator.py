"""
ICU床位需求约束反演优化器 - 参数化场景生成器

支持多种场景参数化配置（正常/高负荷/应急/宽松/自定义模式）。

场景参数定义：
- 目标周转率
- 住院日上限
- 床位利用率上限
- 急诊入口容量
- 护患比

导出的 ScenarioGenerator 类供求解器模块调用。
"""

from dataclasses import dataclass
from typing import Dict, List, Any, Optional, Tuple
from enum import Enum
import json


class ScenarioType(Enum):
    """场景类型枚举"""

    NORMAL = "normal"
    HIGH_LOAD = "high_load"
    EMERGENCY = "emergency"
    RELAXED = "relaxed"
    CUSTOM = "custom"


@dataclass
class ScenarioParams:
    """
    参数化场景配置

    用于定义不同运营场景下的约束参数。
    """

    # 目标周转率（出院人数/平均占用床位）
    target_turnover: float = 2.5

    # 平均住院日约束上限（天）
    avg_los_constraint: float = 7.0

    # 最大住院日上限（天）
    max_los_constraint: float = 21.0

    # 床位利用率上限（0-1）
    max_utilization: float = 0.85

    # 急诊入口容量（人/天）
    emergency_capacity: int = 8

    # 护患比（1:0.4 表示每10张床需要4名护士）
    nurse_to_patient_ratio: float = 0.4

    # 场景名称
    name: str = "normal"

    # 场景描述
    description: str = "标准运营场景"

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "description": self.description,
            "target_turnover": self.target_turnover,
            "avg_los_constraint": self.avg_los_constraint,
            "max_los_constraint": self.max_los_constraint,
            "max_utilization": self.max_utilization,
            "emergency_capacity": self.emergency_capacity,
            "nurse_to_patient_ratio": self.nurse_to_patient_ratio,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScenarioParams":
        """从字典创建"""
        return cls(
            name=data.get("name", "custom"),
            description=data.get("description", "自定义场景"),
            target_turnover=data.get("target_turnover", 2.5),
            avg_los_constraint=data.get("avg_los_constraint", 7.0),
            max_los_constraint=data.get("max_los_constraint", 21.0),
            max_utilization=data.get("max_utilization", 0.85),
            emergency_capacity=data.get("emergency_capacity", 8),
            nurse_to_patient_ratio=data.get("nurse_to_patient_ratio", 0.4),
        )


class ScenarioPresets:
    """
    预定义场景参数集

    提供多种运营场景的预设参数：
    - 正常场景（standard operation）
    - 高负荷场景（high load）
    - 应急场景（emergency）
    - 宽松场景（relaxed, for optimization period）
    """

    # 正常场景（标准运营）
    # 适用于日常运营，追求效率与安全的平衡
    NORMAL = ScenarioParams(
        name="normal",
        description="标准运营场景 - 日常运营，追求效率与安全的平衡",
        target_turnover=2.5,
        avg_los_constraint=7.0,
        max_los_constraint=21.0,
        max_utilization=0.85,
        emergency_capacity=8,
        nurse_to_patient_ratio=0.4,
    )

    # 高负荷场景（接近满负荷运营）
    # 适用于季节性高峰或特殊时期
    HIGH_LOAD = ScenarioParams(
        name="high_load",
        description="高负荷场景 - 季节性高峰，接近满负荷运营",
        target_turnover=3.0,
        avg_los_constraint=5.0,
        max_los_constraint=14.0,
        max_utilization=0.90,
        emergency_capacity=10,
        nurse_to_patient_ratio=0.5,
    )

    # 应急场景（极限运营）
    # 适用于突发公共卫生事件或极端情况
    EMERGENCY = ScenarioParams(
        name="emergency",
        description="应急场景 - 突发情况，极限运营状态",
        target_turnover=3.5,
        avg_los_constraint=4.0,
        max_los_constraint=10.0,
        max_utilization=0.95,
        emergency_capacity=12,
        nurse_to_patient_ratio=0.6,
    )

    # 宽松场景（优化期）
    # 适用于资源充裕、可以进行优化调整的时期
    RELAXED = ScenarioParams(
        name="relaxed",
        description="宽松场景 - 资源充裕期，可用于优化调整",
        target_turnover=2.0,
        avg_los_constraint=10.0,
        max_los_constraint=30.0,
        max_utilization=0.75,
        emergency_capacity=6,
        nurse_to_patient_ratio=0.3,
    )

    @classmethod
    def get_preset(cls, scenario_type: ScenarioType) -> ScenarioParams:
        """获取预定义场景"""
        mapping = {
            ScenarioType.NORMAL: cls.NORMAL,
            ScenarioType.HIGH_LOAD: cls.HIGH_LOAD,
            ScenarioType.EMERGENCY: cls.EMERGENCY,
            ScenarioType.RELAXED: cls.RELAXED,
        }
        return mapping.get(scenario_type, cls.NORMAL)

    @classmethod
    def all_presets(cls) -> Dict[str, ScenarioParams]:
        """获取所有预定义场景"""
        return {
            "normal": cls.NORMAL,
            "high_load": cls.HIGH_LOAD,
            "high": cls.HIGH_LOAD,
            "emergency": cls.EMERGENCY,
            "relaxed": cls.RELAXED,
        }


class ScenarioGenerator:
    """
    参数化场景生成器

    管理和生成不同配置的分析场景，
    支持预设场景、自定义场景、场景对比等功能。
    """

    def __init__(self):
        """初始化场景生成器"""
        self._presets = ScenarioPresets()
        self._custom_scenarios: Dict[str, ScenarioParams] = {}

    def get_scenario(
        self, scenario_name: str = "normal", **overrides
    ) -> ScenarioParams:
        """
        获取指定场景

        Args:
            scenario_name: 场景名称（normal/high/emergency/relaxed/custom）
            **overrides: 自定义参数覆盖

        Returns:
            ScenarioParams 实例
        """
        scenario_name = scenario_name.lower()

        # 尝试从预设获取
        if scenario_name in ["normal", "high", "high_load", "emergency", "relaxed"]:
            scenario = self._presets.all_presets().get(
                scenario_name, self._presets.NORMAL
            )
            scenario = ScenarioParams(
                name=scenario.name,
                description=scenario.description,
                target_turnover=scenario.target_turnover,
                avg_los_constraint=scenario.avg_los_constraint,
                max_los_constraint=scenario.max_los_constraint,
                max_utilization=scenario.max_utilization,
                emergency_capacity=scenario.emergency_capacity,
                nurse_to_patient_ratio=scenario.nurse_to_patient_ratio,
            )
        # 尝试从自定义场景获取
        elif scenario_name in self._custom_scenarios:
            scenario = self._custom_scenarios[scenario_name]
        else:
            # 未知场景名，返回正常场景并记录警告
            scenario = self._presets.NORMAL

        # 应用覆盖参数
        if overrides:
            for key, value in overrides.items():
                if hasattr(scenario, key):
                    setattr(scenario, key, value)

        return scenario

    def create_custom_scenario(
        self,
        name: str,
        description: str = "",
        target_turnover: Optional[float] = None,
        avg_los_constraint: Optional[float] = None,
        max_los_constraint: Optional[float] = None,
        max_utilization: Optional[float] = None,
        emergency_capacity: Optional[int] = None,
        nurse_to_patient_ratio: Optional[float] = None,
    ) -> ScenarioParams:
        """
        创建自定义场景

        Args:
            name: 场景名称
            description: 场景描述
            target_turnover: 目标周转率
            avg_los_constraint: 平均住院日上限
            max_los_constraint: 最大住院日上限
            max_utilization: 床位利用率上限
            emergency_capacity: 急诊入口容量
            nurse_to_patient_ratio: 护患比

        Returns:
            创建的 ScenarioParams 实例
        """
        # 以正常场景为默认值
        base = self._presets.NORMAL

        scenario = ScenarioParams(
            name=name,
            description=description or f"自定义场景 - {name}",
            target_turnover=(
                target_turnover if target_turnover is not None else base.target_turnover
            ),
            avg_los_constraint=(
                avg_los_constraint
                if avg_los_constraint is not None
                else base.avg_los_constraint
            ),
            max_los_constraint=(
                max_los_constraint
                if max_los_constraint is not None
                else base.max_los_constraint
            ),
            max_utilization=(
                max_utilization if max_utilization is not None else base.max_utilization
            ),
            emergency_capacity=(
                emergency_capacity
                if emergency_capacity is not None
                else base.emergency_capacity
            ),
            nurse_to_patient_ratio=(
                nurse_to_patient_ratio
                if nurse_to_patient_ratio is not None
                else base.nurse_to_patient_ratio
            ),
        )

        self._custom_scenarios[name] = scenario
        return scenario

    def list_scenarios(self) -> List[Dict[str, Any]]:
        """列出所有可用场景"""
        result = []

        # 添加预设场景
        for name, scenario in self._presets.all_presets().items():
            result.append(scenario.to_dict())

        # 添加自定义场景
        for name, scenario in self._custom_scenarios.items():
            result.append(scenario.to_dict())

        return result

    def compare_scenarios(self, scenario_names: List[str]) -> List[ScenarioParams]:
        """
        获取多个场景进行对比

        Args:
            scenario_names: 场景名称列表

        Returns:
            ScenarioParams 列表
        """
        return [self.get_scenario(name) for name in scenario_names]

    def generate_scenario_sweep(
        self,
        param_name: str,
        start: float,
        end: float,
        step: float,
        base_scenario: str = "normal",
    ) -> List[ScenarioParams]:
        """
        生成参数扫描场景序列

        用于灵敏度分析，生成某个参数在范围内变化的场景序列。

        Args:
            param_name: 参数名称（target_turnover/avg_los_constraint/max_utilization等）
            start: 起始值
            end: 结束值
            step: 步长
            base_scenario: 基础场景名称

        Returns:
            ScenarioParams 列表
        """
        scenarios = []
        current = start

        base = self.get_scenario(base_scenario)

        while current <= end:
            scenario = ScenarioParams(
                name=f"{base.name}_sweep_{param_name}_{current:.2f}",
                description=f"{base.description} - {param_name}={current:.2f}",
                target_turnover=base.target_turnover,
                avg_los_constraint=base.avg_los_constraint,
                max_los_constraint=base.max_los_constraint,
                max_utilization=base.max_utilization,
                emergency_capacity=base.emergency_capacity,
                nurse_to_patient_ratio=base.nurse_to_patient_ratio,
            )

            # 设置扫描参数
            if hasattr(scenario, param_name):
                setattr(scenario, param_name, current)

            scenarios.append(scenario)
            current += step

        return scenarios

    def validate_scenario(self, scenario: ScenarioParams) -> Tuple[bool, List[str]]:
        """
        验证场景参数合理性

        Args:
            scenario: 待验证的场景参数

        Returns:
            (是否有效, 警告信息列表)
        """
        warnings = []

        # 周转率检查
        if scenario.target_turnover < 1.0:
            warnings.append(f"目标周转率 {scenario.target_turnover} 过低，可能无法满足")
        elif scenario.target_turnover > 5.0:
            warnings.append(f"目标周转率 {scenario.target_turnover} 过高，可能不切实际")

        # 住院日检查
        if scenario.avg_los_constraint < 2.0:
            warnings.append(f"平均住院日上限 {scenario.avg_los_constraint} 天过短")
        elif scenario.avg_los_constraint > 30.0:
            warnings.append(f"平均住院日上限 {scenario.avg_los_constraint} 天过长")

        if scenario.max_los_constraint < scenario.avg_los_constraint:
            warnings.append("最大住院日上限应大于等于平均住院日上限")

        # 利用率检查
        if scenario.max_utilization < 0.5:
            warnings.append(f"床位利用率上限 {scenario.max_utilization*100:.0f}% 过低")
        elif scenario.max_utilization > 1.0:
            warnings.append("床位利用率上限不能超过 100%")

        # 急诊容量检查
        if scenario.emergency_capacity < 1:
            warnings.append("急诊入口容量应至少为1人/天")

        # 护患比检查
        if scenario.nurse_to_patient_ratio < 0.2:
            warnings.append(
                f"护患比 {scenario.nurse_to_patient_ratio} 过低，护士人手不足"
            )
        elif scenario.nurse_to_patient_ratio > 1.0:
            warnings.append(f"护患比 {scenario.nurse_to_patient_ratio} 过低效")

        is_valid = len(warnings) == 0 or all("可能" in w for w in warnings)
        return is_valid, warnings

    def export_scenarios(self, file_path: str) -> None:
        """
        导出场景配置到JSON文件

        Args:
            file_path: 输出文件路径
        """
        scenarios_data = {
            "presets": {},
            "custom": {},
        }

        for name, scenario in self._presets.all_presets().items():
            scenarios_data["presets"][name] = scenario.to_dict()

        for name, scenario in self._custom_scenarios.items():
            scenarios_data["custom"][name] = scenario.to_dict()

        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(scenarios_data, f, ensure_ascii=False, indent=2)

    def import_scenarios(self, file_path: str) -> int:
        """
        从JSON文件导入自定义场景

        Args:
            file_path: 输入文件路径

        Returns:
            导入的场景数量
        """
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        count = 0

        # 导入自定义场景
        custom = data.get("custom", {})
        for name, scenario_data in custom.items():
            scenario_data["name"] = name
            scenario = ScenarioParams.from_dict(scenario_data)
            self._custom_scenarios[name] = scenario
            count += 1

        return count


def create_scenario_generator() -> ScenarioGenerator:
    """创建场景生成器的便捷函数"""
    return ScenarioGenerator()


def get_scenario_presets_summary() -> Dict[str, Dict[str, Any]]:
    """获取预定义场景摘要（用于CLI显示）"""
    presets = ScenarioPresets.all_presets()
    return {
        name: {
            "description": s.description,
            "target_turnover": s.target_turnover,
            "avg_los_constraint": s.avg_los_constraint,
            "max_utilization": f"{s.max_utilization*100:.0f}%",
        }
        for name, s in presets.items()
    }
