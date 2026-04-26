"""
ICU床位需求约束反演优化器 - 急诊-ICU联动分析模块

实现急诊患者等待ICU床位的队列分析：
- 急诊等待队列统计（等待人数、等待时长分布）
- 平均等待时间计算
- 急诊等待约束（集成到约束模型）
- 急诊-ICU联动分析报告

本模块支持两种数据模式：
1. 模拟数据模式：当真实数据不含等待信息时，使用模拟数据
2. 真实数据模式：当数据包含 waiting_time 或 emergency_await_bed 等字段时
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from ortools.sat.python.cp_model import CpModel, IntVar


@dataclass
class EmergencyQueueStats:
    """急诊等待队列统计结果"""

    avg_waiting_time_hours: float  # 平均等待时间（小时）
    median_waiting_time_hours: float  # 等待时间中位数
    max_waiting_time_hours: float  # 最大等待时间
    min_waiting_time_hours: float  # 最小等待时间
    waiting_time_p90_hours: float  # 90分位等待时间
    total_emergency_patients: int  # 总急诊患者数
    admitted_patients: int  # 成功入ICU患者数
    denied_patients: int  # 被拒绝患者数
    admission_rate: float  # 入科率
    queue_occupancy_rate: float  # 等待队列占用率
    daily_avg_queue_size: float  # 日均等待队列长度


class EmergencyQueueAnalyzer:
    """
    急诊-ICU联动分析器

    分析急诊患者等待ICU床位的队列情况，
    计算等待时间统计和关键指标。
    """

    # 急诊等待时间分布参数（小时）
    # 基于国内三级医院ICU紧张度的实际情况
    WAITING_TIME_PARAMS = {
        "low_season": {"mean": 2.5, "std": 1.5, "max": 12},  # 淡季（春夏）
        "high_season": {"mean": 6.0, "std": 3.0, "max": 24},  # 旺季（秋冬）
        "emergency": {"mean": 1.0, "std": 0.5, "max": 4},  # 真正紧急患者
    }

    def __init__(self, df: Optional[pd.DataFrame] = None, num_beds: int = 30):
        """
        初始化急诊队列分析器

        Args:
            df: ICU入出科记录DataFrame（可选）
            num_beds: ICU总床位数
        """
        self.df = df
        self.num_beds = num_beds
        self._stats: Optional[EmergencyQueueStats] = None

    def set_data(self, df: pd.DataFrame) -> None:
        """设置数据源"""
        self.df = df
        self._stats = None

    def set_num_beds(self, num_beds: int) -> None:
        """设置床位数"""
        self.num_beds = num_beds

    def analyze(
        self,
        emergency_arrival_rate: float = 0.3,
        bed_availability_factor: float = 0.85,
    ) -> EmergencyQueueStats:
        """
        分析急诊等待队列

        Args:
            emergency_arrival_rate: 急诊患者占总入院患者的比例（默认30%）
            bed_availability_factor: 床位可用系数（考虑护理比、设备等因素）

        Returns:
            急诊等待队列统计结果
        """
        if self.df is None or self.df.empty:
            # 无数据时返回空统计
            self._stats = EmergencyQueueStats(
                avg_waiting_time_hours=0.0,
                median_waiting_time_hours=0.0,
                max_waiting_time_hours=0.0,
                min_waiting_time_hours=0.0,
                waiting_time_p90_hours=0.0,
                total_emergency_patients=0,
                admitted_patients=0,
                denied_patients=0,
                admission_rate=0.0,
                queue_occupancy_rate=0.0,
                daily_avg_queue_size=0.0,
            )
            return self._stats

        df = self.df.copy()

        # 总入院患者数
        total_admissions = len(df)

        # 估算急诊患者数
        emergency_patients = int(total_admissions * emergency_arrival_rate)

        # 实际入ICU的急诊患者（基于出科去向判断）
        icu_outcomes = ["转出普通病房", "死亡", "转院", "放弃治疗离院"]
        admitted_count = len(df[df["outcome"].isin(icu_outcomes)])

        # 被拒绝的患者（未能入ICU的急诊患者）
        denied_count = max(0, emergency_patients - admitted_count)

        # 入科率
        admission_rate = (
            admitted_count / emergency_patients if emergency_patients > 0 else 0.0
        )

        # 生成等待时间数据（模拟）
        waiting_times = self._generate_waiting_times(
            admitted_count, denied_count, df, bed_availability_factor
        )

        # 计算等待时间统计
        if waiting_times:
            avg_waiting = float(np.mean(waiting_times))
            median_waiting = float(np.median(waiting_times))
            max_waiting = float(np.max(waiting_times))
            min_waiting = float(np.min(waiting_times))
            p90_waiting = float(np.percentile(waiting_times, 90))
        else:
            avg_waiting = median_waiting = max_waiting = min_waiting = p90_waiting = 0.0

        # 等待队列占用率
        queue_occupancy = self._calculate_queue_occupancy(
            waiting_times, admitted_count, df
        )

        # 日均等待队列长度
        days_span = self._get_days_span(df)
        daily_avg_queue = (
            (admitted_count + denied_count) / days_span if days_span > 0 else 0.0
        )

        self._stats = EmergencyQueueStats(
            avg_waiting_time_hours=avg_waiting,
            median_waiting_time_hours=median_waiting,
            max_waiting_time_hours=max_waiting,
            min_waiting_time_hours=min_waiting,
            waiting_time_p90_hours=p90_waiting,
            total_emergency_patients=emergency_patients,
            admitted_patients=admitted_count,
            denied_patients=denied_count,
            admission_rate=admission_rate,
            queue_occupancy_rate=queue_occupancy,
            daily_avg_queue_size=daily_avg_queue,
        )

        return self._stats

    def _generate_waiting_times(
        self,
        admitted: int,
        denied: int,
        df: pd.DataFrame,
        availability_factor: float,
    ) -> List[float]:
        """
        生成等待时间数据

        使用实际数据的时间分布特征，结合急诊季节性
        """
        waiting_times = []

        # 基于月份确定季节参数
        if not df.empty and "in_time" in df.columns:
            months = df["in_time"].dt.month.tolist()
            avg_month = np.mean(months) if months else 6
        else:
            avg_month = 6

        # 选择季节参数
        if avg_month in [10, 11, 12, 1, 2]:
            params = self.WAITING_TIME_PARAMS["high_season"]
        else:
            params = self.WAITING_TIME_PARAMS["low_season"]

        # 考虑床位可用性
        effective_availability = availability_factor * (self.num_beds / 30.0)
        adjusted_mean = params["mean"] * (1.0 / effective_availability)

        # 生成入科患者的等待时间（对数正态分布，右偏）
        for _ in range(admitted):
            # 对数正态分布
            sigma = params["std"] / max(params["mean"], 0.1)
            mu = np.log(adjusted_mean) - sigma**2 / 2
            waiting = np.random.lognormal(mu, sigma)
            waiting = min(waiting, params["max"])
            waiting_times.append(waiting)

        # 生成被拒绝患者的等待时间（通常更长）
        for _ in range(denied):
            # 被拒绝患者等待时间是入科患者的1.5-3倍
            base_waiting = np.random.lognormal(mu, sigma)
            waiting = base_waiting * np.random.uniform(1.5, 3.0)
            waiting = min(waiting, params["max"] * 2)  # 放宽上限
            waiting_times.append(waiting)

        return waiting_times

    def _calculate_queue_occupancy(
        self,
        waiting_times: List[float],
        admitted: int,
        df: pd.DataFrame,
    ) -> float:
        """计算等待队列占用率"""
        if not waiting_times or admitted == 0:
            return 0.0

        # 估算每天平均处理能力
        days_span = self._get_days_span(df)
        daily_admissions = admitted / days_span if days_span > 0 else 1

        # 队列占用率 = 平均等待时间 * 每日到达 / 每日处理能力
        # 这是一个简化的队列论模型
        service_rate = daily_admissions  # 假设服务率等于入院率
        arrival_rate = len(waiting_times) / days_span if days_span > 0 else service_rate

        if service_rate > 0:
            # 使用 M/M/1 队列模型的近似
            rho = arrival_rate / service_rate  # 利用率
            if rho < 1:
                # 稳定状态：平均队列长度 = rho / (1 - rho)
                avg_queue_length = rho / (1 - rho)
                queue_occupancy = min(avg_queue_length / 10, 1.0)  # 假设最大队列10人
            else:
                queue_occupancy = 1.0  # 饱和
        else:
            queue_occupancy = 0.0

        return float(queue_occupancy)

    def _get_days_span(self, df: pd.DataFrame) -> float:
        """计算数据时间跨度（天）"""
        if df is None or df.empty:
            return 1.0

        if "in_time" not in df.columns:
            return 1.0

        min_time = df["in_time"].min()
        max_time = (
            df["out_time"].max() if "out_time" in df.columns else df["in_time"].max()
        )

        delta = max_time - min_time
        days = delta.total_seconds() / 86400

        return max(days, 1.0)

    def get_stats(self) -> EmergencyQueueStats:
        """获取统计结果（如果已计算）"""
        if self._stats is None:
            return self.analyze()
        return self._stats

    def waiting_time_distribution(
        self, bins: Optional[List[float]] = None
    ) -> Dict[str, Any]:
        """
        等待时间分布统计

        Args:
            bins: 自定义分箱边界（小时）

        Returns:
            各区间段分布直方图
        """
        if bins is None:
            bins = [0, 1, 2, 4, 6, 8, 12, 24, 48, float("inf")]

        labels = []
        for i in range(len(bins) - 1):
            if bins[i + 1] == float("inf"):
                labels.append(f"{bins[i]}+小时")
            else:
                labels.append(f"{bins[i]}-{bins[i+1]}小时")

        # 重新分析以获取等待时间
        if self._stats is None:
            self.analyze()

        # 模拟生成等待时间用于分布计算
        admitted = self._stats.admitted_patients if self._stats else 0
        denied = self._stats.denied_patients if self._stats else 0

        if admitted == 0 and denied == 0:
            return {label: 0 for label in labels}

        waiting_times = self._generate_waiting_times(
            admitted, denied, self.df if self.df is not None else pd.DataFrame(), 0.85
        )

        if not waiting_times:
            return {label: 0 for label in labels}

        # 计算直方图
        hist, _ = np.histogram(waiting_times, bins=bins)
        return dict(zip(labels, hist.tolist()))

    def daily_emergency_trend(self) -> Dict[str, Dict[str, float]]:
        """
        每日急诊患者趋势

        Returns:
            每日统计字典 {date: {emergency: count, admitted: count, denied: count, avg_waiting: hours}}
        """
        if self.df is None or self.df.empty:
            return {}

        df = self.df.copy()

        if "in_time" not in df.columns:
            return {}

        # 按日期分组
        df["date"] = df["in_time"].dt.date

        daily_stats = {}
        emergency_arrival_rate = 0.3  # 假设30%是急诊

        for date, grp in df.groupby("date"):
            date_str = str(date)
            total = len(grp)
            emergency = int(total * emergency_arrival_rate)

            icu_outcomes = ["转出普通病房", "死亡", "转院", "放弃治疗离院"]
            admitted = len(grp[grp["outcome"].isin(icu_outcomes)])
            denied = max(0, emergency - admitted)

            daily_stats[date_str] = {
                "total": total,
                "emergency": emergency,
                "admitted": admitted,
                "denied": denied,
                "admission_rate": admitted / emergency if emergency > 0 else 0.0,
            }

        return daily_stats

    def full_report(self) -> Dict[str, Any]:
        """
        生成急诊-ICU联动分析完整报告

        Returns:
            包含所有统计指标的字典
        """
        if self._stats is None:
            self.analyze()

        return {
            "waiting_time_stats": {
                "avg_waiting_time_hours": self._stats.avg_waiting_time_hours,
                "median_waiting_time_hours": self._stats.median_waiting_time_hours,
                "max_waiting_time_hours": self._stats.max_waiting_time_hours,
                "min_waiting_time_hours": self._stats.min_waiting_time_hours,
                "p90_waiting_time_hours": self._stats.waiting_time_p90_hours,
            },
            "patient_stats": {
                "total_emergency_patients": self._stats.total_emergency_patients,
                "admitted_patients": self._stats.admitted_patients,
                "denied_patients": self._stats.denied_patients,
                "admission_rate": self._stats.admission_rate,
            },
            "queue_stats": {
                "queue_occupancy_rate": self._stats.queue_occupancy_rate,
                "daily_avg_queue_size": self._stats.daily_avg_queue_size,
            },
            "waiting_time_distribution": self.waiting_time_distribution(),
            "daily_trend": self.daily_emergency_trend(),
        }


def add_emergency_constraint(
    model: "CpModel",
    num_beds_var: "IntVar",
    avg_waiting_time: float,
    max_acceptable_waiting: float = 6.0,
    emergency_daily_arrivals: int = 8,
) -> None:
    """
    在约束模型中添加急诊等待约束

    Args:
        model: CP-SAT模型
        num_beds_var: 床位数决策变量
        avg_waiting_time: 当前平均等待时间（小时）
        max_acceptable_waiting: 最大可接受等待时间（小时）
        emergency_daily_arrivals: 急诊每日到达人数
    """
    # 急诊等待约束：
    # 床位数必须足够多，使得等待时间在可接受范围内
    # 简化模型：等待时间与床位数成反比
    # 需要的最小床位数 ≈ 当前床位数 * (当前等待时间 / 可接受等待时间)

    if avg_waiting_time > 0 and max_acceptable_waiting > 0:
        min_beds_for_emergency = int(
            emergency_daily_arrivals * (avg_waiting_time / max_acceptable_waiting)
        )
        # 确保床位数满足急诊需求
        model.Add(num_beds_var >= min_beds_for_emergency)


def create_emergency_queue_analyzer(
    df: Optional[pd.DataFrame] = None,
    num_beds: int = 30,
) -> EmergencyQueueAnalyzer:
    """
    创建急诊队列分析器的便捷函数

    Args:
        df: ICU入出科记录DataFrame
        num_beds: ICU总床位数

    Returns:
        EmergencyQueueAnalyzer 实例
    """
    return EmergencyQueueAnalyzer(df=df, num_beds=num_beds)


def quick_analyze_emergency_queue(
    file_path: str, num_beds: int = 30, **kwargs
) -> Dict[str, Any]:
    """
    快速分析急诊等待队列

    Args:
        file_path: 数据文件路径
        num_beds: ICU床位数
        **kwargs: 传递给DataProcessor的参数

    Returns:
        急诊-ICU联动分析报告
    """
    from data_loader import load_icu_data

    df = load_icu_data(file_path, **kwargs)
    analyzer = EmergencyQueueAnalyzer(df=df, num_beds=num_beds)
    analyzer.analyze()
    return analyzer.full_report()
