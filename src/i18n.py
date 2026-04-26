"""
ICU床位需求约束反演优化器 - 国际化与本地化模块

提供中文语言包，支持终端输出、HTML报告、ECharts图表的本地化。

用法:
    from i18n import t, set_locale, get_locale

    # 获取中文字符串
    print(t('warning'))  # 输出: 警告
    print(t('error'))    # 输出: 错误

    # 设置语言（目前仅支持中文）
    set_locale('zh_CN')
"""

from typing import Dict
from enum import Enum


class Locale(Enum):
    """支持的语种枚举"""

    ZH_CN = "zh_CN"
    EN_US = "en_US"


# 当前语言设置
_current_locale: Locale = Locale.ZH_CN


def set_locale(locale: str) -> None:
    """
    设置当前语言

    Args:
        locale: 语言代码 ('zh_CN' 或 'en_US')
    """
    global _current_locale
    if locale.lower() in ("zh_cn", "zh-hans", "chinese"):
        _current_locale = Locale.ZH_CN
    elif locale.lower() in ("en_us", "en", "english"):
        _current_locale = Locale.EN_US
    else:
        _current_locale = Locale.ZH_CN


def get_locale() -> str:
    """
    获取当前语言代码

    Returns:
        当前语言代码字符串
    """
    return _current_locale.value


def t(key: str, **kwargs) -> str:
    """
    获取翻译后的字符串

    Args:
        key: 字符串键名
        **kwargs: 格式化参数

    Returns:
        翻译后的字符串
    """
    strings = _get_strings()
    result = strings.get(key, key)
    if kwargs:
        result = result.format(**kwargs)
    return result


def _get_strings() -> Dict[str, str]:
    """
    获取当前语言的字符串字典

    Returns:
        字符串字典
    """
    if _current_locale == Locale.ZH_CN:
        return ZH_CN_STRINGS
    else:
        return EN_US_STRINGS


# ============================================================
# 中文语言包
# ============================================================

ZH_CN_STRINGS: Dict[str, str] = {
    # === 通用 ===
    "app_name": "ICU床位需求约束反演优化器",
    "version": "版本",
    "generated_by": "ICU床位优化分析系统",
    "data_source": "数据来源",
    "data_time_range": "数据时间范围",
    "generation_time": "生成时间",
    "unknown": "未知",
    "na": "N/A",
    "none": "无",
    "loading": "加载中...",
    "processing": "处理中...",
    "success": "成功",
    "warning": "警告",
    "error": "错误",
    "info": "信息",
    "confirm": "确认",
    "cancel": "取消",
    "yes": "是",
    "no": "否",
    "ok": "确定",
    "close": "关闭",
    "save": "保存",
    "export": "导出",
    "import": "导入",
    "refresh": "刷新",
    "reset": "重置",
    "apply": "应用",
    # === 终端输出 ===
    "terminal.warning": "警告",
    "terminal.error": "错误",
    "terminal.success": "成功",
    "terminal.info": "信息",
    "terminal.pending": "待处理",
    "terminal.in_progress": "进行中",
    "terminal.complete": "已完成",
    "terminal.skip": "跳过",
    "terminal.no_data": "（无数据）",
    "terminal.press_enter_to_continue": "按回车键继续...",
    "terminal.input_prompt": "请输入",
    # === 指标名称 ===
    "metric.total_admissions": "总入科人数",
    "metric.total_beds": "ICU总床位",
    "metric.avg_los": "平均住院日",
    "metric.max_los": "最长住院日",
    "metric.min_los": "最短住院日",
    "metric.utilization_rate": "床位利用率",
    "metric.turnover_rate": "周转率",
    "metric.admissions": "入科人数",
    "metric.discharges": "出科人数",
    "metric.occupancy": "占用床位",
    "metric.available": "可用床位",
    "metric.recommended_beds": "推荐床位",
    "metric.minimum_beds": "最低床位",
    "metric.safety_margin": "安全余量",
    "metric.expected_utilization": "预期利用率",
    "metric.expected_turnover": "预期周转率",
    # === 单位 ===
    "unit.day": "天",
    "unit.days": "天",
    "unit.hour": "小时",
    "unit.hours": "小时",
    "unit.bed": "床",
    "unit.beds": "床",
    "unit.person": "人",
    "unit.percent": "%",
    # === 场景 ===
    "scenario.normal": "标准",
    "scenario.high_load": "高负荷",
    "scenario.emergency": "应急",
    "scenario.relaxed": "宽松",
    "scenario.custom": "自定义",
    "scenario.standard": "标准运营场景",
    "scenario.description.normal": "标准运营场景",
    "scenario.description.high_load": "高负荷运营场景",
    "scenario.description.emergency": "应急响应场景",
    "scenario.description.relaxed": "宽松运营场景",
    # === 报告区块 ===
    "report.title": "分析报告",
    "report.key_findings": "关键发现",
    "report.scenario_analysis": "场景分析结果",
    "report.recommendations": "整改建议",
    "report.analysis_charts": "分析图表",
    "report.key_metrics": "关键指标概览",
    "report.status": "状态",
    "report.feasible": "可行",
    "report.infeasible": "不可行",
    "report.status_optimal": "最优",
    "report.status_feasible": "可行",
    "report.status_infeasible": "不可行",
    "report.status_unknown": "未知",
    "report.yes": "是",
    "report.no": "否",
    # === 表格列名 ===
    "table.scenario": "场景",
    "table.minimum_beds": "最低床位",
    "table.recommended_beds": "推荐床位",
    "table.expected_utilization": "预期利用率",
    "table.expected_turnover": "预期周转率",
    "table.avg_los": "平均住院日",
    "table.status": "状态",
    "table.campus": "院区",
    "table.month": "月份",
    "table.admissions": "入科人数",
    "table.discharges": "出科人数",
    "table.utilization": "利用率",
    "table.turnover": "周转率",
    # === 图表标题 ===
    "chart.bed_turnover_curve": "床位-周转率关系曲线",
    "chart.pareto_frontier": "帕累托前沿分析",
    "chart.multi_scenario_comparison": "多场景床位-周转率对比",
    "chart.sensitivity_analysis": "灵敏度分析",
    "chart.los_sensitivity": "住院日上限灵敏度分析",
    "chart.marginal_improvement": "边际改善分析",
    "chart.full_sensitivity": "完整灵敏度分析",
    "chart.utilization_trend": "床位利用率历史趋势",
    "chart.los_distribution": "平均住院日分布",
    "chart.admissions_discharges": "月度入出科人数对比",
    "chart.seasonality": "季节性波动雷达图",
    "chart.constraint_margin": "约束边际值分析",
    "chart.bed_cost_sensitivity": "床位数-成本敏感性",
    # === 图表标签 ===
    "chart.bed_count": "床位数",
    "chart.utilization_rate": "床位利用率",
    "chart.turnover_rate": "周转率",
    "chart.feasible_region": "可行区间",
    "chart.critical_point": "临界点",
    "chart.feasible_solution": "可行方案",
    "chart.infeasible_solution": "不可行方案",
    "chart.pareto_frontier_line": "帕累托前沿",
    "chart.average": "平均值",
    "chart.warning_line": "警戒线",
    "chart.patient_count": "患者人数",
    "chart.los_range": "住院日区间",
    "chart.in_month": "入科",
    "chart.in_year": "年",
    # === 急诊-ICU联动 ===
    "emergency.title": "急诊-ICU联动分析",
    "emergency.avg_waiting_time": "平均等待时间",
    "emergency.median_waiting_time": "中位等待时间",
    "emergency.max_waiting_time": "最长等待时间",
    "emergency.p90_waiting_time": "90分位等待时间",
    "emergency.total_emergency_patients": "急诊患者总数",
    "emergency.admitted_patients": "成功入ICU",
    "emergency.denied_patients": "未能入ICU",
    "emergency.admission_rate": "入科率",
    "emergency.queue_occupancy": "队列占用率",
    "emergency.daily_avg_queue": "日均等待队列长度",
    "emergency.waiting_time_distribution": "等待时间分布",
    "emergency.waiting_duration": "等待时长区间",
    "emergency.patient_count": "患者数",
    # === 多院区 ===
    "multicampus.title": "多院区对比分析",
    "multicampus.campus_count": "院区数量",
    "multicampus.total": "合计",
    # === 错误信息 ===
    "error.file_not_found": "文件不存在: {file_path}",
    "error.data_format": "数据格式错误",
    "error.data_validation": "数据验证失败",
    "error.solve_error": "求解器错误",
    "error.solve_timeout": "求解超时",
    "error.insufficient_data": "数据不足，无法进行有效分析",
    "error.validation_failed": "验证失败",
    "error.config_error": "配置错误",
    "error.param_required": "缺少必要参数: {param}",
    "error.value_out_of_range": "值 {value} 超出范围 [{min}, {max}]",
    "error.value_must_be_positive": "{param} 必须为正数",
    "error.value_cannot_be_none": "{param} 不能为 None",
    "error.constraint_conflict": "约束条件存在冲突",
    "error.no_feasible_solution": "未找到可行解",
    "error.unexpected": "未预期的错误: {type} - {message}",
    # === 建议 ===
    "recommend.bed_allocation": "建议配置 {beds} 张 ICU 床位，以满足 {scenario} 场景需求",
    "recommend.safety_margin": "其中安全余量 {margin} 张，用于应对突发情况",
    "recommend.utilization_control": "预期床位利用率控制在 {util} 左右",
    "recommend.relax_constraints": "当前参数组合存在约束冲突，建议适当放宽部分限制",
    "recommend.check_data": "请检查数据质量和参数设置",
    # === CLI ===
    "cli.welcome": "欢迎使用 ICU床位需求约束反演优化器",
    "cli.select_data_file": "请选择数据文件",
    "cli.select_scenario": "请选择场景",
    "cli.enter_params": "请输入参数",
    "cli.run_analysis": "正在运行分析...",
    "cli.analysis_complete": "分析完成",
    "cli.output_saved": "输出已保存到: {path}",
    "cli.error_occurred": "发生错误",
    "cli.bye": "再见",
    # === 场景预设 ===
    "preset.name": "场景名称",
    "preset.target_turnover": "目标周转率",
    "preset.max_los": "住院日上限",
    "preset.max_utilization": "床位利用率上限",
    "preset.nurse_ratio": "医护比下限",
    # === 数据加载 ===
    "data.loading": "正在加载数据...",
    "data.loaded": "数据加载完成",
    "data.records_loaded": "已加载 {count} 条记录",
    "data.date_range": "数据时间范围",
    "data.no_data": "未找到有效数据",
    # === 求解 ===
    "solve.starting": "正在启动求解器...",
    "solve.running": "正在求解（可能需要几分钟）...",
    "solve.optimal": "找到最优解",
    "solve.feasible": "找到可行解",
    "solve.infeasible": "问题无解",
    "solve.timeout": "求解超时",
    "solve.complete": "求解完成",
    "solve.duration": "求解耗时 {seconds:.2f} 秒",
    # === 灵敏度分析 ===
    "sensitivity.bed_sensitivity": "床位数灵敏度",
    "sensitivity.los_sensitivity": "住院日灵敏度",
    "sensitivity.critical_beds": "临界床位数",
    "sensitivity.marginal_improvement": "边际改善",
    "sensitivity.constraint_margin": "约束边际值",
}


# ============================================================
# 英文语言包（预留）
# ============================================================

EN_US_STRINGS: Dict[str, str] = {
    # === 通用 ===
    "app_name": "ICU Bed Requirement Constraint Inversion Optimizer",
    "version": "Version",
    "generated_by": "ICU Bed Optimization Analysis System",
    "data_source": "Data Source",
    "data_time_range": "Data Time Range",
    "generation_time": "Generation Time",
    "unknown": "Unknown",
    "na": "N/A",
    "none": "None",
    "loading": "Loading...",
    "processing": "Processing...",
    "success": "Success",
    "warning": "Warning",
    "error": "Error",
    "info": "Info",
    "confirm": "Confirm",
    "cancel": "Cancel",
    "yes": "Yes",
    "no": "No",
    "ok": "OK",
    "close": "Close",
    "save": "Save",
    "export": "Export",
    "import": "Import",
    "refresh": "Refresh",
    "reset": "Reset",
    "apply": "Apply",
    # === Terminal ===
    "terminal.warning": "Warning",
    "terminal.error": "Error",
    "terminal.success": "Success",
    "terminal.info": "Info",
    "terminal.pending": "Pending",
    "terminal.in_progress": "In Progress",
    "terminal.complete": "Complete",
    "terminal.skip": "Skip",
    "terminal.no_data": "(No Data)",
    "terminal.press_enter_to_continue": "Press Enter to continue...",
    "terminal.input_prompt": "Please input",
    # === Metrics ===
    "metric.total_admissions": "Total Admissions",
    "metric.total_beds": "Total ICU Beds",
    "metric.avg_los": "Average LOS",
    "metric.max_los": "Max LOS",
    "metric.min_los": "Min LOS",
    "metric.utilization_rate": "Bed Utilization Rate",
    "metric.turnover_rate": "Turnover Rate",
    "metric.admissions": "Admissions",
    "metric.discharges": "Discharges",
    "metric.occupancy": "Occupied Beds",
    "metric.available": "Available Beds",
    "metric.recommended_beds": "Recommended Beds",
    "metric.minimum_beds": "Minimum Beds",
    "metric.safety_margin": "Safety Margin",
    "metric.expected_utilization": "Expected Utilization",
    "metric.expected_turnover": "Expected Turnover",
    # === Units ===
    "unit.day": "day",
    "unit.days": "days",
    "unit.hour": "hour",
    "unit.hours": "hours",
    "unit.bed": "bed",
    "unit.beds": "beds",
    "unit.person": "person",
    "unit.percent": "%",
    # === Scenarios ===
    "scenario.normal": "Normal",
    "scenario.high_load": "High Load",
    "scenario.emergency": "Emergency",
    "scenario.relaxed": "Relaxed",
    "scenario.custom": "Custom",
    "scenario.standard": "Standard Operation Scenario",
    "scenario.description.normal": "Standard operation scenario",
    "scenario.description.high_load": "High load operation scenario",
    "scenario.description.emergency": "Emergency response scenario",
    "scenario.description.relaxed": "Relaxed operation scenario",
    # === Report Sections ===
    "report.title": "Analysis Report",
    "report.key_findings": "Key Findings",
    "report.scenario_analysis": "Scenario Analysis Results",
    "report.recommendations": "Recommendations",
    "report.analysis_charts": "Analysis Charts",
    "report.key_metrics": "Key Metrics Overview",
    "report.status": "Status",
    "report.feasible": "Feasible",
    "report.infeasible": "Infeasible",
    "report.status_optimal": "Optimal",
    "report.status_feasible": "Feasible",
    "report.status_infeasible": "Infeasible",
    "report.status_unknown": "Unknown",
    "report.yes": "Yes",
    "report.no": "No",
    # === Table Columns ===
    "table.scenario": "Scenario",
    "table.minimum_beds": "Min Beds",
    "table.recommended_beds": "Recommended Beds",
    "table.expected_utilization": "Expected Utilization",
    "table.expected_turnover": "Expected Turnover",
    "table.avg_los": "Avg LOS",
    "table.status": "Status",
    "table.campus": "Campus",
    "table.month": "Month",
    "table.admissions": "Admissions",
    "table.discharges": "Discharges",
    "table.utilization": "Utilization",
    "table.turnover": "Turnover",
    # === Chart Titles ===
    "chart.bed_turnover_curve": "Bed-Turnover Relationship Curve",
    "chart.pareto_frontier": "Pareto Frontier Analysis",
    "chart.multi_scenario_comparison": "Multi-Scenario Bed-Turnover Comparison",
    "chart.sensitivity_analysis": "Sensitivity Analysis",
    "chart.los_sensitivity": "LOS Upper Limit Sensitivity Analysis",
    "chart.marginal_improvement": "Marginal Improvement Analysis",
    "chart.full_sensitivity": "Full Sensitivity Analysis",
    "chart.utilization_trend": "Bed Utilization Historical Trend",
    "chart.los_distribution": "Average LOS Distribution",
    "chart.admissions_discharges": "Monthly Admissions vs Discharges",
    "chart.seasonality": "Seasonality Radar Chart",
    "chart.constraint_margin": "Constraint Margin Analysis",
    "chart.bed_cost_sensitivity": "Bed-Cost Sensitivity",
    # === Chart Labels ===
    "chart.bed_count": "Bed Count",
    "chart.utilization_rate": "Bed Utilization",
    "chart.turnover_rate": "Turnover Rate",
    "chart.feasible_region": "Feasible Region",
    "chart.critical_point": "Critical Point",
    "chart.feasible_solution": "Feasible Solution",
    "chart.infeasible_solution": "Infeasible Solution",
    "chart.pareto_frontier_line": "Pareto Frontier",
    "chart.average": "Average",
    "chart.warning_line": "Warning Line",
    "chart.patient_count": "Patient Count",
    "chart.los_range": "LOS Range",
    "chart.in_month": "In",
    "chart.in_year": "Year",
    # === Emergency-ICU ===
    "emergency.title": "Emergency-ICU Linkage Analysis",
    "emergency.avg_waiting_time": "Average Waiting Time",
    "emergency.median_waiting_time": "Median Waiting Time",
    "emergency.max_waiting_time": "Max Waiting Time",
    "emergency.p90_waiting_time": "90th Percentile Waiting Time",
    "emergency.total_emergency_patients": "Total Emergency Patients",
    "emergency.admitted_patients": "Admitted to ICU",
    "emergency.denied_patients": "Denied ICU",
    "emergency.admission_rate": "Admission Rate",
    "emergency.queue_occupancy": "Queue Occupancy",
    "emergency.daily_avg_queue": "Daily Average Queue",
    "emergency.waiting_time_distribution": "Waiting Time Distribution",
    "emergency.waiting_duration": "Waiting Duration Range",
    "emergency.patient_count": "Patient Count",
    # === Multi-campus ===
    "multicampus.title": "Multi-Campus Comparison",
    "multicampus.campus_count": "Number of Campuses",
    "multicampus.total": "Total",
    # === Error Messages ===
    "error.file_not_found": "File not found: {file_path}",
    "error.data_format": "Data format error",
    "error.data_validation": "Data validation failed",
    "error.solve_error": "Solver error",
    "error.solve_timeout": "Solve timeout",
    "error.insufficient_data": "Insufficient data for valid analysis",
    "error.validation_failed": "Validation failed",
    "error.config_error": "Configuration error",
    "error.param_required": "Missing required parameter: {param}",
    "error.value_out_of_range": "Value {value} out of range [{min}, {max}]",
    "error.value_must_be_positive": "{param} must be positive",
    "error.value_cannot_be_none": "{param} cannot be None",
    "error.constraint_conflict": "Constraint conflict detected",
    "error.no_feasible_solution": "No feasible solution found",
    "error.unexpected": "Unexpected error: {type} - {message}",
    # === Recommendations ===
    "recommend.bed_allocation": "Recommended allocation: {beds} ICU beds for {scenario} scenario",
    "recommend.safety_margin": "Safety margin: {margin} beds for emergency response",
    "recommend.utilization_control": "Expected bed utilization around {util}",
    "recommend.relax_constraints": "Constraint conflict detected, consider relaxing some constraints",
    "recommend.check_data": "Please check data quality and parameter settings",
    # === CLI ===
    "cli.welcome": "Welcome to ICU Bed Requirement Constraint Inversion Optimizer",
    "cli.select_data_file": "Please select data file",
    "cli.select_scenario": "Please select scenario",
    "cli.enter_params": "Please enter parameters",
    "cli.run_analysis": "Running analysis...",
    "cli.analysis_complete": "Analysis complete",
    "cli.output_saved": "Output saved to: {path}",
    "cli.error_occurred": "An error occurred",
    "cli.bye": "Goodbye",
    # === Scenario Presets ===
    "preset.name": "Scenario Name",
    "preset.target_turnover": "Target Turnover Rate",
    "preset.max_los": "Max LOS (days)",
    "preset.max_utilization": "Max Utilization Rate",
    "preset.nurse_ratio": "Min Nurse Ratio",
    # === Data Loading ===
    "data.loading": "Loading data...",
    "data.loaded": "Data loaded",
    "data.records_loaded": "{count} records loaded",
    "data.date_range": "Data date range",
    "data.no_data": "No valid data found",
    # === Solve ===
    "solve.starting": "Starting solver...",
    "solve.running": "Solving (may take a few minutes)...",
    "solve.optimal": "Optimal solution found",
    "solve.feasible": "Feasible solution found",
    "solve.infeasible": "Problem is infeasible",
    "solve.timeout": "Solve timeout",
    "solve.complete": "Solve complete",
    "solve.duration": "Solve duration: {seconds:.2f} seconds",
    # === Sensitivity Analysis ===
    "sensitivity.bed_sensitivity": "Bed Sensitivity",
    "sensitivity.los_sensitivity": "LOS Sensitivity",
    "sensitivity.critical_beds": "Critical Bed Count",
    "sensitivity.marginal_improvement": "Marginal Improvement",
    "sensitivity.constraint_margin": "Constraint Margin",
}


def get_all_keys() -> list:
    """
    获取所有可用的字符串键名

    Returns:
        键名列表
    """
    return list(ZH_CN_STRINGS.keys())


def get_string_count() -> int:
    """
    获取当前语言包的字符串数量

    Returns:
        字符串数量
    """
    return len(_get_strings())
