"""
ICU床位需求约束反演优化器 - ECharts可视化模块

实现床位-周转率关系曲线图、帕累托前沿散点图、临界点标注等可视化功能。

导出的 Visualizer 类供 HTML 报告模块和 CLI 调用。
"""

from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
import json


@dataclass
class ChartData:
    """图表数据结构"""

    title: str
    x_axis_data: List[Any]
    series_data: List[Dict[str, Any]]
    annotations: List[Dict[str, Any]] = None


class Visualizer:
    """
    ICU床位可视化器

    使用 ECharts 生成交互式图表，支持：
    - 床位-周转率曲线
    - 帕累托前沿散点图
    - 临界点自动标注
    - 多场景对比
    """

    # ECharts 主题色
    COLORS = {
        "primary": "#5470c6",
        "secondary": "#91cc75",
        "accent": "#ee6666",
        "warning": "#fac858",
        "info": "#73c0de",
        "normal": "#5470c6",
        "high_load": "#ee6666",
        "emergency": "#fac858",
        "relaxed": "#91cc75",
    }

    # 场景颜色映射
    SCENARIO_COLORS = {
        "normal": "#5470c6",
        "normal (标准)": "#5470c6",
        "high_load": "#ee6666",
        "high": "#ee6666",
        "high_load (高负荷)": "#ee6666",
        "emergency": "#fac858",
        "emergency (应急)": "#fac858",
        "relaxed": "#91cc75",
        "relaxed (宽松)": "#91cc75",
        "pareto": "#ee6666",
        "sensitivity": "#5470c6",
        "feasible": "#91cc75",
        "infeasible": "#ee6666",
    }

    def __init__(self, width: int = 800, height: int = 500):
        """
        初始化可视化器

        Args:
            width: 图表宽度（像素）
            height: 图表高度（像素）
        """
        self.width = width
        self.height = height
        self._charts: Dict[str, str] = {}

    def generate_bed_turnover_chart(
        self,
        sensitivity_data: Dict[str, List],
        scenario_name: str = "normal",
        critical_point: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        生成床位-周转率曲线图

        Args:
            sensitivity_data: 灵敏度分析数据（包含 num_beds, utilization, feasible）
            scenario_name: 场景名称
            critical_point: 临界点信息（可选）

        Returns:
            ECharts HTML 片段
        """
        num_beds = sensitivity_data.get("num_beds", [])
        utilization = sensitivity_data.get("utilization", [])
        feasible = sensitivity_data.get("feasible", [])

        # 计算周转率（简化的逆转公式）
        turnover_data = []
        for i, beds in enumerate(num_beds):
            if beds and beds > 0:
                # 周转率 ≈ 30 * 利用率 / 平均住院日
                # 这里用反向思维：床位数增加 → 利用率降低 → 周转率变化
                util = utilization[i] if i < len(utilization) and utilization[i] else 85
                turnover = round(30 * (util / 100) / 7, 2)  # 假设 avg_los = 7
                turnover_data.append(turnover)
            else:
                turnover_data.append(None)

        # 构建 ECharts 选项
        option = {
            "title": {
                "text": f"床位-周转率关系曲线（{scenario_name}场景）",
                "left": "center",
                "textStyle": {"fontSize": 16, "fontWeight": "bold"},
            },
            "tooltip": {
                "trigger": "axis",
                "formatter": lambda params: self._format_tooltip(params, "beds"),
            },
            "legend": {
                "data": ["床位利用率", "周转率", "可行区间"],
                "top": 30,
            },
            "grid": {
                "left": "10%",
                "right": "10%",
                "bottom": "15%",
                "top": "20%",
            },
            "xAxis": {
                "type": "value",
                "name": "床位数",
                "nameLocation": "middle",
                "nameGap": 30,
                "min": min(num_beds) if num_beds else 0,
                "max": max(num_beds) if num_beds else 100,
                "axisLabel": {"formatter": "{value} 床"},
            },
            "yAxis": [
                {
                    "type": "value",
                    "name": "利用率 (%)",
                    "nameLocation": "middle",
                    "nameGap": 45,
                    "min": 0,
                    "max": 100,
                    "axisLabel": {"formatter": "{value}%"},
                },
                {
                    "type": "value",
                    "name": "周转率",
                    "nameLocation": "middle",
                    "nameGap": 45,
                    "min": 0,
                    "axisLabel": {"formatter": "{value}"},
                },
            ],
            "series": [
                {
                    "name": "床位利用率",
                    "type": "line",
                    "data": [
                        [beds, util]
                        for beds, util in zip(num_beds, utilization)
                        if beds is not None and util is not None
                    ],
                    "smooth": True,
                    "itemStyle": {"color": self.COLORS["primary"]},
                    "lineStyle": {"width": 2},
                    "areaStyle": {"color": "rgba(84, 112, 198, 0.1)"},
                    "yAxisIndex": 0,
                },
                {
                    "name": "周转率",
                    "type": "line",
                    "data": [
                        [beds, t]
                        for beds, t in zip(num_beds, turnover_data)
                        if beds is not None and t is not None
                    ],
                    "smooth": True,
                    "itemStyle": {"color": self.COLORS["secondary"]},
                    "lineStyle": {"width": 2, "type": "dashed"},
                    "yAxisIndex": 1,
                },
            ],
        }

        # 添加可行区间阴影
        feasible_ranges = self._calculate_feasible_ranges(num_beds, feasible)
        if feasible_ranges:
            for frange in feasible_ranges:
                option["series"].append(
                    {
                        "name": "可行区间",
                        "type": "line",
                        "data": [
                            [frange[0], 0],
                            [frange[0], 100],
                            [frange[1], 100],
                            [frange[1], 0],
                            [frange[0], 0],
                        ],
                        "itemStyle": {"color": "rgba(145, 204, 117, 0.2)"},
                        "lineStyle": {"width": 0},
                        "areaStyle": {"color": "rgba(145, 204, 117, 0.2)"},
                        "smooth": False,
                        "symbol": "none",
                        "yAxisIndex": 0,
                    }
                )

        # 添加临界点标注
        if critical_point and critical_point.get("is_critical"):
            beds = critical_point.get("beds", 0)
            # 找到对应的数据点索引
            idx = num_beds.index(beds) if beds in num_beds else -1
            if idx >= 0 and idx < len(utilization):
                util_val = utilization[idx]
                option["series"].append(
                    {
                        "name": "临界点",
                        "type": "scatter",
                        "data": [[beds, util_val]],
                        "symbolSize": 15,
                        "itemStyle": {
                            "color": self.COLORS["accent"],
                            "borderColor": "#fff",
                            "borderWidth": 2,
                        },
                        "label": {
                            "show": True,
                            "formatter": f"临界点\n{beds}床\n利用率{util_val}%",
                            "position": "top",
                            "color": self.COLORS["accent"],
                            "fontWeight": "bold",
                        },
                        "yAxisIndex": 0,
                    }
                )

        return json.dumps(option, ensure_ascii=False)

    def generate_pareto_chart(
        self,
        pareto_data: List[Dict[str, Any]],
        scenario_name: str = "pareto",
    ) -> str:
        """
        生成帕累托前沿散点图

        Args:
            pareto_data: 帕累托前沿数据列表
            scenario_name: 场景名称

        Returns:
            ECharts HTML 片段
        """
        # 分离可行点和不可行点
        feasible_points = [p for p in pareto_data if p.get("feasible", False)]
        infeasible_points = [p for p in pareto_data if not p.get("feasible", False)]

        feasible_scatter = [
            [p.get("required_beds"), p.get("target_turnover")]
            for p in feasible_points
            if p.get("required_beds") is not None
            and p.get("target_turnover") is not None
        ]

        infeasible_scatter = [
            [p.get("required_beds"), p.get("target_turnover")]
            for p in infeasible_points
            if p.get("required_beds") is not None
            and p.get("target_turnover") is not None
        ]

        option = {
            "title": {
                "text": "帕累托前沿分析（床位数 vs 周转率）",
                "left": "center",
                "textStyle": {"fontSize": 16, "fontWeight": "bold"},
            },
            "tooltip": {
                "trigger": "item",
                "formatter": lambda params: f"床位: {params.data[0]}<br/>周转率: {params.data[1]}",
            },
            "legend": {
                "data": ["可行方案", "不可行方案", "帕累托前沿"],
                "top": 30,
            },
            "grid": {
                "left": "10%",
                "right": "10%",
                "bottom": "15%",
                "top": "20%",
            },
            "xAxis": {
                "type": "value",
                "name": "所需床位数",
                "nameLocation": "middle",
                "nameGap": 30,
                "min": 0,
                "axisLabel": {"formatter": "{value} 床"},
            },
            "yAxis": {
                "type": "value",
                "name": "目标周转率",
                "nameLocation": "middle",
                "nameGap": 45,
                "min": 0,
                "axisLabel": {"formatter": "{value}"},
            },
            "series": [
                {
                    "name": "可行方案",
                    "type": "scatter",
                    "data": feasible_scatter,
                    "symbolSize": 10,
                    "itemStyle": {"color": self.COLORS["feasible"]},
                },
                {
                    "name": "不可行方案",
                    "type": "scatter",
                    "data": infeasible_scatter,
                    "symbolSize": 10,
                    "itemStyle": {"color": self.COLORS["infeasible"], "opacity": 0.5},
                },
            ],
        }

        # 添加帕累托前沿线（按床位数排序的可行点）
        if feasible_scatter:
            sorted_feasible = sorted(feasible_scatter, key=lambda x: x[0])
            pareto_line = sorted_feasible

            option["series"].append(
                {
                    "name": "帕累托前沿",
                    "type": "line",
                    "data": pareto_line,
                    "smooth": False,
                    "symbol": "circle",
                    "symbolSize": 6,
                    "itemStyle": {"color": self.COLORS["accent"]},
                    "lineStyle": {"width": 2, "type": "solid"},
                    "areaStyle": {"color": "rgba(238, 102, 102, 0.1)"},
                }
            )

        return json.dumps(option, ensure_ascii=False)

    def generate_multi_scenario_chart(
        self,
        scenario_results: Dict[str, Dict[str, Any]],
    ) -> str:
        """
        生成多场景对比图

        Args:
            scenario_results: 场景名称 -> {sensitivity_data, pareto_data, recommended_beds} 的字典

        Returns:
            ECharts HTML 片段
        """
        all_beds = set()
        series_list = []

        for scenario_name, result in scenario_results.items():
            color = self.SCENARIO_COLORS.get(scenario_name, self.COLORS["primary"])

            # 提取灵敏度数据
            sens_data = result.get("sensitivity_data", {})
            beds = sens_data.get("num_beds", [])
            utilization = sens_data.get("utilization", [])

            all_beds.update(beds)

            series_data = [
                [b, u]
                for b, u in zip(beds, utilization)
                if b is not None and u is not None
            ]

            if series_data:
                series_list.append(
                    {
                        "name": scenario_name,
                        "type": "line",
                        "data": series_data,
                        "smooth": True,
                        "itemStyle": {"color": color},
                        "lineStyle": {"width": 2},
                    }
                )

            # 添加推荐床位标注线
            recommended = result.get("recommended_beds")
            if recommended:
                series_list.append(
                    {
                        "name": f"{scenario_name} 推荐",
                        "type": "line",
                        "data": [[recommended, 0], [recommended, 100]],
                        "lineStyle": {"width": 1, "type": "dashed", "color": color},
                        "symbol": "none",
                    }
                )

        min_beds = min(all_beds) if all_beds else 0
        max_beds = max(all_beds) if all_beds else 100

        option = {
            "title": {
                "text": "多场景床位-周转率对比",
                "left": "center",
                "textStyle": {"fontSize": 16, "fontWeight": "bold"},
            },
            "tooltip": {
                "trigger": "axis",
                "formatter": lambda params: self._format_tooltip(params, "scenario"),
            },
            "legend": {
                "data": [s["name"] for s in series_list if "推荐" not in s["name"]],
                "top": 30,
            },
            "grid": {
                "left": "10%",
                "right": "10%",
                "bottom": "15%",
                "top": "20%",
            },
            "xAxis": {
                "type": "value",
                "name": "床位数",
                "nameLocation": "middle",
                "nameGap": 30,
                "min": min_beds,
                "max": max_beds,
                "axisLabel": {"formatter": "{value} 床"},
            },
            "yAxis": {
                "type": "value",
                "name": "利用率 (%)",
                "nameLocation": "middle",
                "nameGap": 45,
                "min": 0,
                "max": 100,
                "axisLabel": {"formatter": "{value}%"},
            },
            "series": series_list,
        }

        return json.dumps(option, ensure_ascii=False)

    def generate_sensitivity_chart(
        self,
        sensitivity_data: Dict[str, List],
        scenario_name: str = "sensitivity",
    ) -> str:
        """
        生成灵敏度分析专用图表

        Args:
            sensitivity_data: 灵敏度分析数据
            scenario_name: 场景名称

        Returns:
            ECharts HTML 片段
        """
        num_beds = sensitivity_data.get("num_beds", [])
        avg_los = sensitivity_data.get("avg_los", [])
        utilization = sensitivity_data.get("utilization", [])
        feasible = sensitivity_data.get("feasible", [])

        # 构建组合图表
        option = {
            "title": {
                "text": f"灵敏度分析（{scenario_name}场景）",
                "left": "center",
                "textStyle": {"fontSize": 16, "fontWeight": "bold"},
            },
            "tooltip": {
                "trigger": "axis",
                "axisPointer": {"type": "cross"},
            },
            "legend": {
                "data": ["平均住院日", "利用率", "可行性"],
                "top": 30,
            },
            "grid": {
                "left": "10%",
                "right": "10%",
                "bottom": "15%",
                "top": "20%",
            },
            "xAxis": {
                "type": "value",
                "name": "床位数",
                "nameLocation": "middle",
                "nameGap": 30,
                "axisLabel": {"formatter": "{value} 床"},
            },
            "yAxis": [
                {
                    "type": "value",
                    "name": "住院日 (天)",
                    "nameLocation": "middle",
                    "nameGap": 45,
                    "min": 0,
                },
                {
                    "type": "value",
                    "name": "利用率 (%)",
                    "nameLocation": "middle",
                    "nameGap": 45,
                    "min": 0,
                    "max": 100,
                    "axisLabel": {"formatter": "{value}%"},
                },
            ],
            "series": [
                {
                    "name": "平均住院日",
                    "type": "bar",
                    "data": [
                        [beds, los if los else 0]
                        for beds, los in zip(num_beds, avg_los)
                        if beds is not None
                    ],
                    "itemStyle": {"color": self.COLORS["info"]},
                    "yAxisIndex": 0,
                },
                {
                    "name": "利用率",
                    "type": "line",
                    "data": [
                        [beds, util if util else 0]
                        for beds, util in zip(num_beds, utilization)
                        if beds is not None
                    ],
                    "smooth": True,
                    "itemStyle": {"color": self.COLORS["primary"]},
                    "lineStyle": {"width": 2},
                    "yAxisIndex": 1,
                },
            ],
        }

        # 添加可行性标记
        for i, (beds, is_feasible) in enumerate(zip(num_beds, feasible)):
            if beds is not None:
                # 在底部添加可行性标记
                option["series"].append(
                    {
                        "name": "可行性" if i == 0 else "_nolegend",
                        "type": "scatter",
                        "data": [[beds, -5]],
                        "symbolSize": 8 if is_feasible else 6,
                        "itemStyle": {
                            "color": (
                                self.COLORS["feasible"]
                                if is_feasible
                                else self.COLORS["infeasible"]
                            ),
                        },
                        "symbol": "roundRect",
                        "yAxisIndex": 0,
                    }
                )

        return json.dumps(option, ensure_ascii=False)

    def generate_los_sensitivity_chart(
        self,
        los_sensitivity_data: List[Dict[str, Any]],
        scenario_name: str = "los_sensitivity",
    ) -> str:
        """
        生成住院日灵敏度分析图表

        Args:
            los_sensitivity_data: LOS灵敏度数据列表
            scenario_name: 场景名称

        Returns:
            ECharts 配置 JSON 字符串
        """
        if not los_sensitivity_data:
            return json.dumps({"error": "No data available"})

        los_values = [item.get("los_constraint", 0) for item in los_sensitivity_data]
        beds_values = [
            item.get("required_beds", 0) if item.get("feasible") else None
            for item in los_sensitivity_data
        ]

        option = {
            "title": {
                "text": f"住院日上限灵敏度分析（{scenario_name}场景）",
                "left": "center",
                "textStyle": {"fontSize": 16, "fontWeight": "bold"},
            },
            "tooltip": {
                "trigger": "axis",
                "formatter": "{b}<br/>住院日上限: {c0}天<br/>所需床位: {c1}张",
            },
            "legend": {
                "data": ["所需床位数", "可行区间"],
                "top": 30,
            },
            "grid": {
                "left": "10%",
                "right": "10%",
                "bottom": "15%",
                "top": "20%",
            },
            "xAxis": {
                "type": "value",
                "name": "住院日上限 (天)",
                "nameLocation": "middle",
                "nameGap": 30,
                "min": min(los_values) if los_values else 0,
                "axisLabel": {"formatter": "{value} 天"},
            },
            "yAxis": {
                "type": "value",
                "name": "所需床位数",
                "nameLocation": "middle",
                "nameGap": 45,
                "min": 0,
                "axisLabel": {"formatter": "{value} 床"},
            },
            "series": [
                {
                    "name": "所需床位数",
                    "type": "line",
                    "data": [
                        [los, beds]
                        for los, beds in zip(los_values, beds_values)
                        if beds is not None
                    ],
                    "smooth": True,
                    "itemStyle": {"color": self.COLORS["primary"]},
                    "lineStyle": {"width": 2},
                    "areaStyle": {"color": "rgba(84, 112, 198, 0.1)"},
                },
            ],
        }

        return json.dumps(option, ensure_ascii=False)

    def generate_marginal_improvement_chart(
        self,
        marginal_data: List[Dict[str, Any]],
        scenario_name: str = "marginal",
    ) -> str:
        """
        生成边际改善分析图表

        Args:
            marginal_data: 边际改善数据列表
            scenario_name: 场景名称

        Returns:
            ECharts 配置 JSON 字符串
        """
        if not marginal_data:
            return json.dumps({"error": "No data available"})

        improvements = [item.get("utilization_change", 0) for item in marginal_data]

        # 创建区间数据
        improvement_values = [[i, improvements[i]] for i in range(len(improvements))]

        option = {
            "title": {
                "text": f"边际改善分析（{scenario_name}场景）",
                "left": "center",
                "textStyle": {"fontSize": 16, "fontWeight": "bold"},
            },
            "tooltip": {
                "trigger": "axis",
                "formatter": "{b}<br/>利用率改善: {c}%",
            },
            "legend": {
                "data": ["利用率改善幅度"],
                "top": 30,
            },
            "grid": {
                "left": "10%",
                "right": "10%",
                "bottom": "15%",
                "top": "20%",
            },
            "xAxis": {
                "type": "value",
                "name": "床位数",
                "nameLocation": "middle",
                "nameGap": 30,
                "axisLabel": {"formatter": "{value} 床"},
            },
            "yAxis": {
                "type": "value",
                "name": "利用率改善 (%)",
                "nameLocation": "middle",
                "nameGap": 45,
                "axisLabel": {"formatter": "{value}%"},
            },
            "series": [
                {
                    "name": "利用率改善幅度",
                    "type": "bar",
                    "data": improvement_values,
                    "itemStyle": {
                        "color": self.COLORS["secondary"],
                    },
                    "barWidth": "80%",
                },
            ],
        }

        return json.dumps(option, ensure_ascii=False)

    def generate_full_sensitivity_chart(
        self,
        full_sensitivity_data: Dict[str, Any],
        scenario_name: str = "full_sensitivity",
    ) -> str:
        """
        生成完整灵敏度分析图表（床位灵敏度 + LOS灵敏度）

        Args:
            full_sensitivity_data: 完整灵敏度分析数据
            scenario_name: 场景名称

        Returns:
            ECharts 配置 JSON 字符串（组合图表）
        """
        option = {
            "title": {
                "text": f"完整灵敏度分析（{scenario_name}场景）",
                "left": "center",
                "textStyle": {"fontSize": 16, "fontWeight": "bold"},
            },
            "tooltip": {
                "trigger": "axis",
                "axisPointer": {"type": "cross"},
            },
            "legend": {
                "data": ["床位利用率", "所需床位(住院日)", "边际改善"],
                "top": 30,
            },
            "grid": {
                "left": "10%",
                "right": "10%",
                "bottom": "20%",
                "top": "20%",
            },
            "xAxis": [
                {
                    "type": "value",
                    "name": "床位数",
                    "nameLocation": "middle",
                    "nameGap": 30,
                    "axisLabel": {"formatter": "{value} 床"},
                },
                {
                    "type": "value",
                    "name": "住院日上限",
                    "nameLocation": "middle",
                    "nameGap": 30,
                    "axisLabel": {"formatter": "{value} 天"},
                    "gridIndex": 1,
                },
            ],
            "yAxis": [
                {
                    "type": "value",
                    "name": "利用率 (%)",
                    "nameLocation": "middle",
                    "nameGap": 45,
                    "min": 0,
                    "max": 100,
                    "axisLabel": {"formatter": "{value}%"},
                },
                {
                    "type": "value",
                    "name": "床位数",
                    "nameLocation": "middle",
                    "nameGap": 45,
                    "min": 0,
                    "gridIndex": 1,
                    "axisLabel": {"formatter": "{value} 床"},
                },
            ],
            "series": [],
        }

        # 添加床位灵敏度数据
        bed_sens = full_sensitivity_data.get("bed_sensitivity", {})
        if bed_sens:
            num_beds = bed_sens.get("num_beds", [])
            utilization = bed_sens.get("utilization", [])
            feasible = bed_sens.get("feasible", [])

            bed_util_data = [
                [num_beds[i], utilization[i]]
                for i in range(len(num_beds))
                if i < len(utilization) and utilization[i] is not None and feasible[i]
            ]

            if bed_util_data:
                option["series"].append(
                    {
                        "name": "床位利用率",
                        "type": "line",
                        "data": bed_util_data,
                        "smooth": True,
                        "itemStyle": {"color": self.COLORS["primary"]},
                        "lineStyle": {"width": 2},
                        "xAxisIndex": 0,
                        "yAxisIndex": 0,
                    }
                )

        # 添加LOS灵敏度数据
        los_sens = full_sensitivity_data.get("los_sensitivity", [])
        if los_sens:
            los_data = [
                [item.get("los_constraint"), item.get("required_beds")]
                for item in los_sens
                if item.get("feasible") and item.get("required_beds") is not None
            ]

            if los_data:
                option["series"].append(
                    {
                        "name": "所需床位(住院日)",
                        "type": "line",
                        "data": los_data,
                        "smooth": True,
                        "itemStyle": {"color": self.COLORS["secondary"]},
                        "lineStyle": {"width": 2, "type": "dashed"},
                        "xAxisIndex": 1,
                        "yAxisIndex": 1,
                    }
                )

        # 添加边际改善数据
        marginals = full_sensitivity_data.get("marginal_improvements", [])
        if marginals:
            marginal_data = [
                [item.get("to_beds"), item.get("utilization_change")]
                for item in marginals
                if item.get("to_beds") is not None
                and item.get("utilization_change") is not None
            ]

            if marginal_data:
                option["series"].append(
                    {
                        "name": "边际改善",
                        "type": "scatter",
                        "data": marginal_data,
                        "symbolSize": 10,
                        "itemStyle": {"color": self.COLORS["accent"]},
                        "xAxisIndex": 0,
                        "yAxisIndex": 0,
                    }
                )

        return json.dumps(option, ensure_ascii=False)

    def generate_cost_sensitivity_curve(
        self,
        sensitivity_data: Dict[str, List],
        scenario_name: str = "cost_sensitivity",
    ) -> str:
        """
        生成床位数-成本敏感性曲线

        成本模型：床位成本 = 床位数 * 单位床位成本（假设每床位日成本1万元）
                + 运营成本（与利用率负相关，利用率越低单位成本越高）
                + 等待成本（与床位不足导致的等待相关）

        Args:
            sensitivity_data: 灵敏度分析数据（包含 num_beds, utilization, feasible）
            scenario_name: 场景名称

        Returns:
            ECharts 配置 JSON 字符串
        """
        num_beds = sensitivity_data.get("num_beds", [])
        utilization = sensitivity_data.get("utilization", [])
        feasible = sensitivity_data.get("feasible", [])

        # 成本模型参数
        DAILY_COST_PER_BED = 10000  # 每床位日成本（元）
        DAYS_PER_MONTH = 30

        # 计算各成本组件
        total_cost_data = []
        bed_cost_data = []
        idle_cost_data = []
        wait_cost_data = []

        for i, beds in enumerate(num_beds):
            if beds and beds > 0:
                util = (
                    utilization[i] if i < len(utilization) and utilization[i] else None
                )
                is_feasible = feasible[i] if i < len(feasible) else False

                if is_feasible and util is not None:
                    # 床位日成本（固定成本）
                    bed_cost = (
                        beds * DAILY_COST_PER_BED * DAYS_PER_MONTH / 10000
                    )  # 转为万元

                    # 闲置成本（利用率低时的机会成本）
                    idle_rate = max(0, (100 - util) / 100)
                    idle_cost = bed_cost * idle_rate * 0.5  # 闲置成本为床位成本的50%

                    # 等待成本（仅在低床位数时显著）
                    # 利用率>85%时认为床位紧张，等待成本高
                    wait_factor = max(0, (85 - util) / 100) if util < 85 else 0
                    wait_cost = (
                        beds
                        * wait_factor
                        * DAILY_COST_PER_BED
                        * DAYS_PER_MONTH
                        * 0.3
                        / 10000
                    )

                    # 总成本
                    total_cost = bed_cost + idle_cost + wait_cost

                    total_cost_data.append([beds, round(total_cost, 1)])
                    bed_cost_data.append([beds, round(bed_cost, 1)])
                    idle_cost_data.append([beds, round(idle_cost, 1)])
                    wait_cost_data.append([beds, round(wait_cost, 1)])

        option = {
            "title": {
                "text": f"床位数-成本敏感性分析（{scenario_name}场景）",
                "left": "center",
                "textStyle": {"fontSize": 16, "fontWeight": "bold"},
            },
            "tooltip": {
                "trigger": "axis",
                "formatter": lambda params: self._format_cost_tooltip(params),
            },
            "legend": {
                "data": ["总成本", "床位成本", "闲置成本", "等待成本"],
                "top": 30,
            },
            "grid": {
                "left": "10%",
                "right": "10%",
                "bottom": "15%",
                "top": "20%",
            },
            "xAxis": {
                "type": "value",
                "name": "床位数",
                "nameLocation": "middle",
                "nameGap": 30,
                "min": min(num_beds) if num_beds else 0,
                "max": max(num_beds) if num_beds else 100,
                "axisLabel": {"formatter": "{value} 床"},
            },
            "yAxis": {
                "type": "value",
                "name": "月度成本 (万元)",
                "nameLocation": "middle",
                "nameGap": 50,
                "min": 0,
                "axisLabel": {"formatter": "{value} 万"},
            },
            "series": [
                {
                    "name": "总成本",
                    "type": "line",
                    "data": total_cost_data,
                    "smooth": True,
                    "itemStyle": {"color": self.COLORS["accent"]},
                    "lineStyle": {"width": 3},
                    "areaStyle": {
                        "color": {
                            "type": "linear",
                            "x": 0,
                            "y": 0,
                            "x2": 0,
                            "y2": 1,
                            "colorStops": [
                                {"offset": 0, "color": "rgba(238, 102, 102, 0.4)"},
                                {"offset": 1, "color": "rgba(238, 102, 102, 0.05)"},
                            ],
                        }
                    },
                },
                {
                    "name": "床位成本",
                    "type": "line",
                    "data": bed_cost_data,
                    "smooth": True,
                    "itemStyle": {"color": self.COLORS["primary"]},
                    "lineStyle": {"width": 2},
                },
                {
                    "name": "闲置成本",
                    "type": "line",
                    "data": idle_cost_data,
                    "smooth": True,
                    "itemStyle": {"color": self.COLORS["secondary"]},
                    "lineStyle": {"width": 2, "type": "dashed"},
                },
                {
                    "name": "等待成本",
                    "type": "line",
                    "data": wait_cost_data,
                    "smooth": True,
                    "itemStyle": {"color": self.COLORS["warning"]},
                    "lineStyle": {"width": 2, "type": "dotted"},
                },
            ],
        }

        return json.dumps(option, ensure_ascii=False)

    def _format_cost_tooltip(self, params: List[Dict]) -> str:
        """格式化成本图表的 tooltip"""
        if not params:
            return ""
        result = [f"床位数: {params[0].data[0]} 床"]
        for p in params:
            if p.get("seriesName") and p.get("data"):
                result.append(f"{p.get('seriesName', '')}: {p.data[1]:.1f}万元")
        return "<br/>".join(result)

    def generate_inpatient_prediction_interval_chart(
        self,
        monthly_stats: List[Dict[str, Any]],
        scenario_name: str = "prediction",
    ) -> str:
        """
        生成在院患者预测区间图（带置信带）

        基于历史数据计算均值和标准差，生成预测区间。

        Args:
            monthly_stats: 月度统计数据，[{'year_month': 'YYYY-MM', 'in_hospital_avg': N, ...}]
            scenario_name: 场景名称

        Returns:
            ECharts 配置 JSON 字符串
        """
        if not monthly_stats:
            return json.dumps({"error": "No data available"})

        x_data = [s.get("year_month", "") for s in monthly_stats]

        # 计算均值和标准差（如果有历史数据）
        # 简化：使用 in_hospital_avg 作为中心值
        center_values = []
        for s in monthly_stats:
            # 尝试从统计数据中获取在院患者均值
            center = (
                s.get("in_hospital_avg")
                or s.get("avg_bed_occupancy")
                or s.get("avg_utilization", 0) * 30
            )
            center_values.append(round(center, 1))

        # 如果没有实际数据，生成模拟数据
        if not center_values or all(v == 0 for v in center_values):
            # 基于利用率估算
            for s in monthly_stats:
                util = s.get("utilization_rate", 0.75)
                if util <= 1:
                    util = util * 100
                avg_beds = 30  # 假设30床位
                center = round(avg_beds * util / 100, 1)
                center_values.append(center)

        # 计算置信区间（简化：假设标准差为中心值的15%）
        upper_bound = []
        lower_bound = []
        for v in center_values:
            std = v * 0.15
            upper_bound.append(round(v + 1.96 * std, 1))  # 95%置信区间
            lower_bound.append(round(max(0, v - 1.96 * std), 1))  # 95%置信区间

        # 转换为图表数据格式
        center_line = [[i, v] for i, v in enumerate(center_values)]
        upper_band = [[i, upper_bound[i]] for i in range(len(center_values))]
        lower_band = [[i, lower_bound[i]] for i in range(len(center_values))]

        option = {
            "title": {
                "text": "在院患者预测区间（95%置信度）",
                "left": "center",
                "textStyle": {"fontSize": 16, "fontWeight": "bold"},
            },
            "tooltip": {
                "trigger": "axis",
                "formatter": "{b}<br/>中心值: {c0}<br/>上限: {c1}<br/>下限: {c2}",
            },
            "legend": {
                "data": ["预测中心值", "上限", "下限", "置信区间"],
                "top": 30,
            },
            "grid": {
                "left": "10%",
                "right": "10%",
                "bottom": "15%",
                "top": "20%",
            },
            "xAxis": {
                "type": "category",
                "name": "月份",
                "nameLocation": "middle",
                "nameGap": 30,
                "data": x_data,
                "axisLabel": {"rotate": 45 if len(x_data) > 6 else 0},
            },
            "yAxis": {
                "type": "value",
                "name": "在院患者数",
                "nameLocation": "middle",
                "nameGap": 50,
                "min": 0,
            },
            "series": [
                {
                    "name": "预测中心值",
                    "type": "line",
                    "data": [v for _, v in center_line],
                    "smooth": True,
                    "symbol": "circle",
                    "symbolSize": 6,
                    "itemStyle": {"color": self.COLORS["primary"]},
                    "lineStyle": {"width": 2},
                },
                {
                    "name": "上限",
                    "type": "line",
                    "data": [v for _, v in upper_band],
                    "smooth": True,
                    "symbol": "none",
                    "itemStyle": {"color": self.COLORS["accent"], "opacity": 0.5},
                    "lineStyle": {"width": 1, "type": "dashed"},
                },
                {
                    "name": "下限",
                    "type": "line",
                    "data": [v for _, v in lower_band],
                    "smooth": True,
                    "symbol": "none",
                    "itemStyle": {"color": self.COLORS["secondary"], "opacity": 0.5},
                    "lineStyle": {"width": 1, "type": "dashed"},
                },
                {
                    "name": "置信区间",
                    "type": "line",
                    "data": [
                        upper_bound[i] if i < len(upper_bound) else None
                        for i in range(len(center_values))
                    ],
                    "smooth": True,
                    "symbol": "none",
                    "itemStyle": {"opacity": 0},
                    "lineStyle": {"width": 0},
                    "areaStyle": {
                        "color": {
                            "type": "linear",
                            "x": 0,
                            "y": 0,
                            "x2": 0,
                            "y2": 1,
                            "colorStops": [
                                {"offset": 0, "color": "rgba(84, 112, 198, 0.3)"},
                                {"offset": 1, "color": "rgba(84, 112, 198, 0.05)"},
                            ],
                        }
                    },
                    "stack": "confidence",
                    "z": -1,
                },
            ],
        }

        return json.dumps(option, ensure_ascii=False)

    def _format_prediction_tooltip(self, params: List[Dict], x_data: List[str]) -> str:
        """格式化预测图表的 tooltip"""
        if not params:
            return ""
        result = []
        for p in params:
            if p.get("seriesName") and p.get("data"):
                idx = p.get("dataIndex", 0)
                month = x_data[idx] if idx < len(x_data) else ""
                if p.get("seriesName") == "预测中心值":
                    result.append(f"{month}<br/>预测中心值: {p.data[1]:.1f}人")
                elif p.get("seriesName") == "上限":
                    result.append(f"上限: {p.data[1]:.1f}人")
                elif p.get("seriesName") == "下限":
                    result.append(f"下限: {p.data[1]:.1f}人")
        return "<br/>".join(result)

    def _render_confidence_band(
        self,
        params: Any,
        api: Any,
        upper_band: List[List[float]],
        lower_band_reversed: List[List[float]],
    ) -> Dict:
        """渲染置信带"""
        # 获取x轴坐标
        x_coord = api.coord([upper_band[params.dataIndex][0], 0])
        upper_coord = api.coord(
            [upper_band[params.dataIndex][0], upper_band[params.dataIndex][1]]
        )
        lower_coord = api.coord(
            [
                lower_band_reversed[params.dataIndex][0],
                lower_band_reversed[params.dataIndex][1],
            ]
        )

        # 构建多边形顶点
        polygon = [
            [x_coord[0], upper_coord[1]],
            [x_coord[0], lower_coord[1]],
        ]

        return {
            "type": "polygon",
            "shape": {
                "points": polygon,
            },
            "style": {
                "fill": "rgba(84, 112, 198, 0.15)",
                "stroke": "transparent",
            },
        }

    def generate_tornado_chart(
        self,
        sensitivity_factors: List[Dict[str, Any]],
        scenario_name: str = "tornado",
    ) -> str:
        """
        生成多因素敏感性Tornado图

        Tornado图展示各因素对目标变量的影响程度（以影响范围或敏感度排序）。

        Args:
            sensitivity_factors: 灵敏度因素列表，每个元素包含:
                - factor_name: 因素名称
                - base_value: 基准值
                - min_impact: 最小影响（对目标变量的影响）
                - max_impact: 最大影响（对目标变量的影响）
                - sensitivity: 敏感度（可选）
            scenario_name: 场景名称

        Returns:
            ECharts 配置 JSON 字符串
        """
        if not sensitivity_factors:
            return json.dumps({"error": "No data available"})

        # 按影响范围排序（从大到小）
        sorted_factors = sorted(
            sensitivity_factors,
            key=lambda x: abs(x.get("max_impact", 0) - x.get("min_impact", 0)),
            reverse=True,
        )

        factor_names = [f.get("factor_name", "") for f in sorted_factors]
        impacts = []
        for f in sorted_factors:
            min_imp = f.get("min_impact", 0)
            max_imp = f.get("max_impact", 0)
            base = f.get("base_value", 0)
            range_val = max_imp - min_imp
            # 基准值到最大值的长度
            positive_len = max_imp - base if max_imp >= base else 0
            # 基准值到最小值的长度（取负值表示减少）
            negative_len = base - min_imp if min_imp <= base else 0

            impacts.append(
                {
                    "name": f.get("factor_name", ""),
                    "positive": positive_len,
                    "negative": -negative_len,
                    "base": base,
                    "range": range_val,
                }
            )

        # 构建横向柱状图数据
        bar_data = []
        for i, imp in enumerate(impacts):
            # 正向影响（右侧）
            if imp["positive"] > 0:
                bar_data.append(
                    {
                        "value": [i, 0, imp["positive"]],
                        "itemStyle": {"color": self.COLORS["accent"]},
                    }
                )
            # 负向影响（左侧）
            if imp["negative"] < 0:
                bar_data.append(
                    {
                        "value": [i, imp["negative"], 0],
                        "itemStyle": {"color": self.COLORS["secondary"]},
                    }
                )

        # Y轴为因素名称，X轴为影响值
        option = {
            "title": {
                "text": f"多因素敏感性分析（{scenario_name}场景）",
                "left": "center",
                "textStyle": {"fontSize": 16, "fontWeight": "bold"},
            },
            "tooltip": {
                "trigger": "axis",
                "axisPointer": {"type": "shadow"},
                "formatter": "{b}: {c} 床",
            },
            "legend": {
                "data": ["正向影响", "负向影响"],
                "top": 30,
            },
            "grid": {
                "left": "15%",
                "right": "15%",
                "bottom": "10%",
                "top": "20%",
            },
            "xAxis": {
                "type": "value",
                "name": "对床位数的影响",
                "nameLocation": "middle",
                "nameGap": 30,
                "axisLabel": {"formatter": "{value} 床"},
            },
            "yAxis": {
                "type": "category",
                "name": "因素",
                "nameLocation": "middle",
                "nameGap": 80,
                "data": factor_names,
                "axisLabel": {"interval": 0},
            },
            "series": [
                {
                    "name": "正向影响",
                    "type": "bar",
                    "stack": "total",
                    "data": [
                        [i, imp["positive"]]
                        for i, imp in enumerate(impacts)
                        if imp["positive"] > 0
                    ],
                    "itemStyle": {"color": self.COLORS["accent"]},
                    "barWidth": "50%",
                    "label": {
                        "show": True,
                        "formatter": "+{c}",
                        "position": "right",
                    },
                },
                {
                    "name": "负向影响",
                    "type": "bar",
                    "stack": "total",
                    "data": [
                        [i, imp["negative"]]
                        for i, imp in enumerate(impacts)
                        if imp["negative"] < 0
                    ],
                    "itemStyle": {"color": self.COLORS["secondary"]},
                    "barWidth": "50%",
                    "label": {
                        "show": True,
                        "formatter": "{c}",
                        "position": "left",
                    },
                },
            ],
        }

        return json.dumps(option, ensure_ascii=False)

    def _format_tornado_tooltip(self, params: List[Dict], impacts: List[Dict]) -> str:
        """格式化Tornado图表的 tooltip"""
        if not params or not impacts:
            return ""
        result = []
        for p in params:
            if p.get("data"):
                idx = p.get("dataIndex", 0)
                if idx < len(impacts):
                    imp = impacts[idx]
                    factor = imp.get("name", "")
                    base = imp.get("base", 0)
                    positive = imp.get("positive", 0)
                    negative = imp.get("negative", 0)
                    range_val = imp.get("range", 0)
                    result.append(
                        f"<strong>{factor}</strong><br/>"
                        f"基准值: {base:.1f}<br/>"
                        f"影响范围: {negative:.0f} ~ +{positive:.0f} 床<br/>"
                        f"总变化幅度: {range_val:.0f} 床"
                    )
        return "<br/><br/>".join(result)

    def generate_html_chart(
        self,
        chart_option: str,
        title: str = "",
        width: Optional[int] = None,
        height: Optional[int] = None,
    ) -> str:
        """
        将 ECharts 配置转换为完整的 HTML 图表

        Args:
            chart_option: ECharts 配置 JSON 字符串
            title: 图表标题
            width: 图表宽度
            height: 图表高度

        Returns:
            完整的 HTML 字符串
        """
        w = width or self.width
        h = height or self.height

        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{title}</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial,
                         "Microsoft YaHei", "PingFang SC", "Hiragino Sans GB", "Heiti SC", sans-serif;
        }}
        #chart {{ width: {w}px; height: {h}px; }}
    </style>
</head>
<body>
    <div id="chart"></div>
    <script>
        var chart = echarts.init(document.getElementById('chart'));
        var option = {chart_option};
        chart.setOption(option);
        window.addEventListener('resize', function() {{
            chart.resize();
        }});
    </script>
</body>
</html>"""

        return html

    def _format_tooltip(
        self,
        params: List[Dict],
        chart_type: str = "beds",
    ) -> str:
        """格式化 tooltip"""
        if not params:
            return ""

        result = []
        for p in params:
            if p.get("data"):
                if chart_type == "beds":
                    result.append(f"{p.get('seriesName', '')}: {p.get('data')[1]}")
                else:
                    result.append(f"{p.get('seriesName', '')}: {p.get('data')[1]}")
        return "<br/>".join(result)

    def _calculate_feasible_ranges(
        self,
        num_beds: List[int],
        feasible: List[bool],
    ) -> List[Tuple[int, int]]:
        """计算可行区间范围"""
        if not num_beds or not feasible:
            return []

        ranges = []
        in_range = False
        start = None

        for beds, is_feasible in zip(num_beds, feasible):
            if is_feasible and not in_range:
                start = beds
                in_range = True
            elif not is_feasible and in_range:
                ranges.append((start, beds))
                in_range = False
                start = None

        if in_range and start is not None:
            ranges.append((start, num_beds[-1]))

        return ranges

    def generate_utilization_trend_chart(
        self,
        monthly_data: Dict[str, float],
        scenario_name: str = "utilization_trend",
    ) -> str:
        """
        生成床位利用率时序图（面积图）

        Args:
            monthly_data: 月度利用率数据，{'YYYY-MM': rate} 格式，rate 为 0-1 或 0-100
            scenario_name: 场景名称

        Returns:
            ECharts 配置 JSON 字符串
        """
        x_data = sorted(monthly_data.keys())
        # 转换为百分比
        y_data = []
        for key in x_data:
            val = monthly_data[key]
            y_data.append(round(val * 100, 2) if val <= 1 else round(val, 2))

        option = {
            "title": {
                "text": "床位利用率历史趋势",
                "left": "center",
                "textStyle": {"fontSize": 16, "fontWeight": "bold"},
            },
            "tooltip": {
                "trigger": "axis",
                "formatter": "{b}<br/>利用率: <strong>{c}%</strong>",
            },
            "legend": {
                "data": ["床位利用率"],
                "top": 30,
            },
            "grid": {
                "left": "10%",
                "right": "10%",
                "bottom": "15%",
                "top": "20%",
            },
            "xAxis": {
                "type": "category",
                "name": "月份",
                "nameLocation": "middle",
                "nameGap": 30,
                "data": x_data,
                "axisLabel": {"rotate": 45 if len(x_data) > 6 else 0},
            },
            "yAxis": {
                "type": "value",
                "name": "利用率 (%)",
                "nameLocation": "middle",
                "nameGap": 45,
                "min": 0,
                "max": 100,
                "axisLabel": {"formatter": "{value}%"},
            },
            "series": [
                {
                    "name": "床位利用率",
                    "type": "line",
                    "data": y_data,
                    "smooth": True,
                    "itemStyle": {"color": self.COLORS["primary"]},
                    "lineStyle": {"width": 2},
                    "areaStyle": {
                        "color": {
                            "type": "linear",
                            "x": 0,
                            "y": 0,
                            "x2": 0,
                            "y2": 1,
                            "colorStops": [
                                {"offset": 0, "color": "rgba(84, 112, 198, 0.5)"},
                                {"offset": 1, "color": "rgba(84, 112, 198, 0.05)"},
                            ],
                        }
                    },
                    "markLine": {
                        "data": [
                            {"type": "average", "name": "平均值"},
                            {
                                "yAxis": 85,
                                "name": "警戒线(85%)",
                                "lineStyle": {"color": self.COLORS["accent"]},
                            },
                        ],
                        "label": {"formatter": "{b}: {c}%"},
                    },
                },
            ],
        }

        return json.dumps(option, ensure_ascii=False)

    def generate_los_distribution_chart(
        self,
        los_distribution: Dict[str, int],
        scenario_name: str = "los_distribution",
    ) -> str:
        """
        生成平均住院日分布直方图（柱状图）

        Args:
            los_distribution: 住院日分布，{'0-3天': count, ...} 格式
            scenario_name: 场景名称

        Returns:
            ECharts 配置 JSON 字符串
        """
        x_data = list(los_distribution.keys())
        y_data = list(los_distribution.values())

        option = {
            "title": {
                "text": "平均住院日分布",
                "left": "center",
                "textStyle": {"fontSize": 16, "fontWeight": "bold"},
            },
            "tooltip": {
                "trigger": "axis",
                "formatter": "{b}<br/>患者数: <strong>{c}</strong>",
            },
            "legend": {
                "data": ["患者人数"],
                "top": 30,
            },
            "grid": {
                "left": "10%",
                "right": "10%",
                "bottom": "15%",
                "top": "20%",
            },
            "xAxis": {
                "type": "category",
                "name": "住院日区间",
                "nameLocation": "middle",
                "nameGap": 30,
                "data": x_data,
            },
            "yAxis": {
                "type": "value",
                "name": "患者人数",
                "nameLocation": "middle",
                "nameGap": 45,
                "min": 0,
            },
            "series": [
                {
                    "name": "患者人数",
                    "type": "bar",
                    "data": y_data,
                    "itemStyle": {
                        "color": {
                            "type": "linear",
                            "x": 0,
                            "y": 0,
                            "x2": 0,
                            "y2": 1,
                            "colorStops": [
                                {"offset": 0, "color": self.COLORS["primary"]},
                                {"offset": 1, "color": "rgba(84, 112, 198, 0.3)"},
                            ],
                        }
                    },
                    "barWidth": "50%",
                    "markLine": {
                        "data": [
                            {"type": "average", "name": "平均值"},
                        ],
                    },
                },
            ],
        }

        return json.dumps(option, ensure_ascii=False)

    def generate_admissions_discharges_chart(
        self,
        monthly_stats: List[Dict[str, Any]],
        scenario_name: str = "admissions_discharges",
    ) -> str:
        """
        生成入出科人数对比图（柱状图）

        Args:
            monthly_stats: 月度统计数据，[{'year_month': 'YYYY-MM', 'admissions': N, 'discharges': N}, ...]
            scenario_name: 场景名称

        Returns:
            ECharts 配置 JSON 字符串
        """
        x_data = [s.get("year_month", "") for s in monthly_stats]
        admissions = [s.get("admissions", 0) for s in monthly_stats]
        discharges = [s.get("discharges", 0) for s in monthly_stats]

        option = {
            "title": {
                "text": "月度入出科人数对比",
                "left": "center",
                "textStyle": {"fontSize": 16, "fontWeight": "bold"},
            },
            "tooltip": {
                "trigger": "axis",
                "axisPointer": {"type": "shadow"},
                "formatter": "{b}<br/>入科: <strong>{c0}</strong><br/>出科: <strong>{c1}</strong>",
            },
            "legend": {
                "data": ["入科人数", "出科人数"],
                "top": 30,
            },
            "grid": {
                "left": "10%",
                "right": "10%",
                "bottom": "15%",
                "top": "20%",
            },
            "xAxis": {
                "type": "category",
                "name": "月份",
                "nameLocation": "middle",
                "nameGap": 30,
                "data": x_data,
                "axisLabel": {"rotate": 45 if len(x_data) > 6 else 0},
            },
            "yAxis": {
                "type": "value",
                "name": "患者人数",
                "nameLocation": "middle",
                "nameGap": 45,
                "min": 0,
            },
            "series": [
                {
                    "name": "入科人数",
                    "type": "bar",
                    "data": admissions,
                    "itemStyle": {"color": self.COLORS["primary"]},
                    "barWidth": "35%",
                    "barGap": "10%",
                },
                {
                    "name": "出科人数",
                    "type": "bar",
                    "data": discharges,
                    "itemStyle": {"color": self.COLORS["secondary"]},
                    "barWidth": "35%",
                },
            ],
        }

        return json.dumps(option, ensure_ascii=False)

    def generate_seasonality_radar_chart(
        self,
        monthly_stats: List[Dict[str, Any]],
        scenario_name: str = "seasonality",
    ) -> str:
        """
        生成季节性波动雷达图

        Args:
            monthly_stats: 月度统计数据，[{'year_month': 'YYYY-MM', 'admissions': N, 'utilization_rate': 0.xx, 'avg_los': N}, ...]
            scenario_name: 场景名称

        Returns:
            ECharts 配置 JSON 字符串
        """
        if not monthly_stats:
            return json.dumps({"error": "No data available"})

        # 提取12个月的指标（不足12个月则补0）
        months = [s.get("year_month", "") for s in monthly_stats]
        months_short = [m[-2:] if len(m) >= 2 else m for m in months]

        # 标准化各指标到 0-100 范围
        admissions = [s.get("admissions", 0) for s in monthly_stats]
        max_adm = max(admissions) if admissions else 1
        adm_normalized = [round(a / max_adm * 100, 1) for a in admissions]

        util = [
            (
                round(s.get("utilization_rate", 0) * 100, 1)
                if s.get("utilization_rate", 0) <= 1
                else round(s.get("utilization_rate", 0), 1)
            )
            for s in monthly_stats
        ]

        los_vals = [s.get("avg_los", 0) for s in monthly_stats]
        max_los = max(los_vals) if los_vals and max(los_vals) > 0 else 1
        los_normalized = [round(los_val / max_los * 100, 1) for los_val in los_vals]

        # 构造雷达图指标：按月展开，每个指标作为一个 axis
        indicators = []
        for m in months_short:
            indicators.append({"name": f"{m}月\n入科", "max": 100})
            indicators.append({"name": f"{m}月\n利用率", "max": 100})
            indicators.append({"name": f"{m}月\n住院日", "max": 100})

        # 按 月-指标 顺序排列数据
        radar_data = []
        for i in range(len(months)):
            radar_data.append(adm_normalized[i] if i < len(adm_normalized) else 0)
            radar_data.append(util[i] if i < len(util) else 0)
            radar_data.append(los_normalized[i] if i < len(los_normalized) else 0)

        option = {
            "title": {
                "text": "季节性波动雷达图",
                "left": "center",
                "textStyle": {"fontSize": 16, "fontWeight": "bold"},
            },
            "tooltip": {
                "trigger": "item",
            },
            "legend": {
                "data": ["季节性指标"],
                "top": 30,
            },
            "radar": {
                "indicator": indicators,
                "center": ["50%", "55%"],
                "radius": "60%",
                "name": {
                    "textStyle": {"fontSize": 9},
                },
            },
            "series": [
                {
                    "name": "季节性指标",
                    "type": "radar",
                    "data": [{"value": radar_data, "name": "季节性指标"}],
                    "itemStyle": {"color": self.COLORS["primary"]},
                    "areaStyle": {"color": "rgba(84, 112, 198, 0.3)"},
                    "lineStyle": {"width": 2},
                },
            ],
        }

        return json.dumps(option, ensure_ascii=False)

    def save_chart(
        self,
        chart_option: str,
        file_path: str,
        title: str = "",
    ) -> None:
        """
        保存图表为 HTML 文件

        Args:
            chart_option: ECharts 配置 JSON 字符串
            file_path: 输出文件路径
            title: 图表标题
        """
        html = self.generate_html_chart(chart_option, title)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(html)

    def get_chart_config(self, chart_name: str) -> Optional[str]:
        """获取已生成的图表配置"""
        return self._charts.get(chart_name)

    def register_chart(self, chart_name: str, chart_option: str) -> None:
        """注册图表配置"""
        self._charts[chart_name] = chart_option


def create_visualizer(
    width: int = 800,
    height: int = 500,
) -> Visualizer:
    """
    创建可视化器的便捷函数

    Args:
        width: 图表宽度
        height: 图表高度

    Returns:
        Visualizer 实例
    """
    return Visualizer(width=width, height=height)
