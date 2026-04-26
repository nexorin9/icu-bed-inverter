"""
ICU床位需求约束反演优化器 - ICU床位周转率统计模块

实现ICU床位周转率基础统计：
- 平均住院日计算（按月/按科室）
- 床位利用率计算（占用床位小时数/总床位小时数）
- 周转率计算（出院人数/平均可用床位）
- 在院患者峰值统计
- 历史趋势分析（周环比、月环比）

导出的 StatisticsEngine 类供其他模块使用。
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from collections import defaultdict


class StatisticsEngine:
    """ICU床位周转率统计分析引擎"""

    def __init__(self, df: Optional[pd.DataFrame] = None, num_beds: int = 30):
        """
        初始化统计引擎

        Args:
            df: ICU入出科记录DataFrame（清洗后，含in_time/out_time/patient_id等标准字段）
            num_beds: ICU总床位数（用于计算利用率）
        """
        self.df = df
        self.num_beds = num_beds
        self._stats_cache: Dict[str, Any] = {}

    def set_data(self, df: pd.DataFrame) -> None:
        """设置数据源"""
        self.df = df
        self._stats_cache = {}

    def set_num_beds(self, num_beds: int) -> None:
        """设置床位数"""
        self.num_beds = num_beds

    # ─────────────────────────────────────────────────────────
    # 1. 平均住院日计算
    # ─────────────────────────────────────────────────────────

    def avg_length_of_stay(self, group_by: Optional[str] = None) -> Dict[str, float]:
        """
        计算平均住院日

        Args:
            group_by: 分组字段，可选 'month'、'department'、None（总体）

        Returns:
            分组平均住院日字典
        """
        if self.df is None or self.df.empty:
            return {}

        if "length_of_stay" not in self.df.columns:
            self.df = self._add_los_field(self.df)

        if group_by is None:
            return {"overall": float(self.df["length_of_stay"].mean())}

        if group_by == "month":
            result = {}
            for month, grp in self.df.groupby(self.df["in_time"].dt.month):
                result[f"{month}月"] = float(grp["length_of_stay"].mean())
            return result

        if group_by == "department":
            result = {}
            for dept, grp in self.df.groupby("department"):
                result[dept] = float(grp["length_of_stay"].mean())
            return result

        if group_by == "year_month":
            result = {}
            df = self.df.copy()
            df["year_month"] = df["in_time"].dt.to_period("M").astype(str)
            for ym, grp in df.groupby("year_month"):
                result[ym] = float(grp["length_of_stay"].mean())
            return result

        return {}

    def median_length_of_stay(self) -> Dict[str, float]:
        """计算住院日中位数（总体）"""
        if self.df is None or self.df.empty:
            return {}
        if "length_of_stay" not in self.df.columns:
            self.df = self._add_los_field(self.df)
        return {
            "median": float(self.df["length_of_stay"].median()),
            "p25": float(self.df["length_of_stay"].quantile(0.25)),
            "p75": float(self.df["length_of_stay"].quantile(0.75)),
            "p90": float(self.df["length_of_stay"].quantile(0.90)),
        }

    def los_distribution(self, bins: Optional[List[float]] = None) -> Dict[str, Any]:
        """
        住院日分布统计

        Args:
            bins: 自定义分箱边界，如 [0, 3, 7, 14, 30, 999]

        Returns:
            各区间段分布直方图
        """
        if self.df is None or self.df.empty:
            return {}
        if "length_of_stay" not in self.df.columns:
            self.df = self._add_los_field(self.df)

        if bins is None:
            bins = [0, 3, 7, 14, 30, 999]

        labels = []
        for i in range(len(bins) - 1):
            if bins[i + 1] == 999:
                labels.append(f"{bins[i]}+天")
            else:
                labels.append(f"{bins[i]}-{bins[i+1]}天")

        hist, _ = np.histogram(self.df["length_of_stay"], bins=bins)
        return dict(zip(labels, hist.tolist()))

    # ─────────────────────────────────────────────────────────
    # 2. 床位利用率计算
    # ─────────────────────────────────────────────────────────

    def bed_utilization_rate(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        by_month: bool = False,
    ) -> Dict[str, float]:
        """
        计算床位利用率（占用床位小时数 / 总床位小时数）

        思路：将每条入出科记录拆解为"在院时间段"，在每个时间粒度上
        统计并发在院人数，然后汇总为总占用床位小时数。

        Args:
            start_date: 统计起始时间（默认使用数据范围起点）
            end_date: 统计截止时间（默认使用数据范围终点）
            by_month: 是否按月返回利用率

        Returns:
            床位利用率（0-1范围），或按月分组的利用率字典
        """
        if self.df is None or self.df.empty:
            return {}

        df = self.df.copy()

        # 确定时间范围
        if start_date is None:
            start_date = df["in_time"].min()
        if end_date is None:
            end_date = df["out_time"].max()

        # 过滤到指定范围
        df = df[(df["out_time"] >= start_date) & (df["in_time"] <= end_date)]

        if df.empty:
            return {}

        # 按天粒度统计每天的占用床位小时数
        # 取每一天 0:00 作为时间切片，统计当天 0-24 点在院患者数
        daily_occupied_hours: Dict[str, float] = defaultdict(float)

        for _, row in df.iterrows():
            # 计算该记录在 [start_date, end_date] 范围内贡献的占用小时
            rec_start = max(row["in_time"], start_date)
            rec_end = min(row["out_time"], end_date)
            if rec_start >= rec_end:
                continue

            # 按天拆分
            current = rec_start
            while current < rec_end:
                next_day = current.replace(hour=0) + timedelta(days=1)
                segment_end = min(rec_end, next_day)
                hours = (segment_end - current).total_seconds() / 3600
                day_key = current.strftime("%Y-%m-%d")
                daily_occupied_hours[day_key] += hours
                current = next_day

        if by_month:
            monthly_hours: Dict[str, float] = defaultdict(float)
            for day, hours in daily_occupied_hours.items():
                month_key = day[:7]  # YYYY-MM
                monthly_hours[month_key] += hours

            result = {}
            # 按月计算
            month_range = pd.date_range(start=start_date, end=end_date, freq="MS")
            for month in month_range:
                month_key = month.strftime("%Y-%m")
                days_in_month = (month + pd.offsets.MonthEnd(0) - month).days
                total_month_hours = days_in_month * 24 * self.num_beds
                occupied = monthly_hours.get(month_key, 0)
                result[month_key] = (
                    round(occupied / total_month_hours, 4)
                    if total_month_hours > 0
                    else 0.0
                )
            return result

        # 总体利用率
        total_hours = (end_date - start_date).total_seconds() / 3600
        total_bed_hours = total_hours * self.num_beds
        total_occupied_hours = sum(daily_occupied_hours.values())

        if total_bed_hours <= 0:
            return {}

        overall_rate = total_occupied_hours / total_bed_hours
        return {"utilization_rate": round(overall_rate, 4)}

    def daily_occupancy_series(
        self, start_date: Optional[datetime] = None, end_date: Optional[datetime] = None
    ) -> Dict[str, int]:
        """
        返回每日在院患者人数时序

        Returns:
            {'YYYY-MM-DD': count, ...}
        """
        if self.df is None or self.df.empty:
            return {}

        df = self.df.copy()

        if start_date is None:
            start_date = df["in_time"].min()
        if end_date is None:
            end_date = df["out_time"].max()

        # 以1天为步长，统计每天0点时刻在院患者数
        result = {}
        current = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
        while current <= end_date:
            next_day = current + timedelta(days=1)
            # 在院：in_time <= current < out_time
            count = df[(df["in_time"] <= current) & (df["out_time"] > current)].shape[0]
            result[current.strftime("%Y-%m-%d")] = int(count)
            current = next_day

        return result

    # ─────────────────────────────────────────────────────────
    # 3. 周转率计算
    # ─────────────────────────────────────────────────────────

    def turnover_rate(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        by_month: bool = False,
    ) -> Dict[str, float]:
        """
        计算床位周转率 = 出院人数 / 平均可用床位

        周转率衡量单位时间内（通常1个月或1年）每张床位能够容纳
        的出院患者数量，反映床位周转效率。

        Args:
            start_date: 统计起始时间
            end_date: 统计截止时间
            by_month: 是否按月返回

        Returns:
            周转率，或按月分组的周转率字典
        """
        if self.df is None or self.df.empty:
            return {}

        df = self.df.copy()
        if start_date is None:
            start_date = df["in_time"].min()
        if end_date is None:
            end_date = df["out_time"].max()

        # 过滤有效记录
        df = df[(df["out_time"] >= start_date) & (df["out_time"] <= end_date)]

        if by_month:
            result = {}
            df["year_month"] = df["out_time"].dt.to_period("M").astype(str)
            period_range = pd.date_range(start=start_date, end=end_date, freq="MS")
            for period in period_range:
                ym = period.strftime("%Y-%m")
                month_df = df[df["year_month"] == ym]
                discharges = len(month_df)
                # 估算平均可用床位（简化：使用总床位数 * 利用率）
                util_dict = self.bed_utilization_rate(
                    start_date=period,
                    end_date=period + pd.offsets.MonthEnd(0),
                    by_month=False,
                )
                util = util_dict.get("utilization_rate", 0.75)
                avg_available = self.num_beds * util
                if avg_available > 0:
                    result[ym] = round(discharges / avg_available, 2)
                else:
                    result[ym] = 0.0
            return result

        discharges = len(df)
        # 估算平均在院床位
        util_dict = self.bed_utilization_rate(start_date, end_date)
        util = util_dict.get("utilization_rate", 0.75)
        avg_occupied = self.num_beds * util
        if avg_occupied <= 0:
            return {"turnover_rate": 0.0}

        turnover = discharges / avg_occupied
        return {"turnover_rate": round(turnover, 2)}

    # ─────────────────────────────────────────────────────────
    # 4. 在院患者峰值统计
    # ─────────────────────────────────────────────────────────

    def peak_occupancy(self) -> Dict[str, Any]:
        """
        统计在院患者峰值

        Returns:
            包含峰值人数、峰值时间、峰值科室等统计
        """
        if self.df is None or self.df.empty:
            return {}

        daily_series = self.daily_occupancy_series()
        if not daily_series:
            return {}

        max_day = max(daily_series, key=daily_series.get)
        max_count = daily_series[max_day]

        # 峰值日期统计
        peak_dates = [d for d, c in daily_series.items() if c == max_count]

        # 计算top5峰值
        sorted_days = sorted(daily_series.items(), key=lambda x: x[1], reverse=True)
        top5 = [{"date": d, "count": c} for d, c in sorted_days[:5]]

        # 按科室峰值
        dept_peaks: Dict[str, int] = {}
        if "department" in self.df.columns:
            df = self.df.copy()
            df["date"] = df["in_time"].dt.date
            for dept, grp in df.groupby("department"):
                dept_daily: Dict[str, int] = {}
                for _, row in grp.iterrows():
                    day = row["in_time"].strftime("%Y-%m-%d")
                    dept_daily[day] = dept_daily.get(day, 0) + 1
                if dept_daily:
                    dept_peaks[dept] = max(dept_daily.values())

        return {
            "peak_count": int(max_count),
            "peak_date": max_day,
            "peak_dates": peak_dates,
            "top5_peaks": top5,
            "dept_peaks": dept_peaks,
            "avg_daily": round(sum(daily_series.values()) / len(daily_series), 1),
            "total_days": len(daily_series),
        }

    # ─────────────────────────────────────────────────────────
    # 5. 历史趋势分析（周环比、月环比）
    # ─────────────────────────────────────────────────────────

    def trend_analysis(
        self, start_date: Optional[datetime] = None, end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        综合趋势分析

        计算各月：
        - 平均住院日
        - 床位利用率
        - 周转率
        - 入出科人数
        以及月环比变化率

        Returns:
            趋势分析结果字典
        """
        if self.df is None or self.df.empty:
            return {}

        df = self.df.copy()
        if start_date is None:
            start_date = df["in_time"].min()
        if end_date is None:
            end_date = df["out_time"].max()

        df["year_month"] = df["in_time"].dt.to_period("M").astype(str)
        period_range = pd.date_range(start=start_date, end=end_date, freq="MS")

        monthly_stats = []
        for period in period_range:
            ym = period.strftime("%Y-%m")
            period_end = period + pd.offsets.MonthEnd(0)

            month_df = df[df["year_month"] == ym]

            # 入科人数
            admissions = len(month_df)
            # 出科人数（以out_time在当月计）
            discharges = len(df[(df["out_time"].dt.to_period("M") == ym)])

            # 平均住院日
            los_dict = self.avg_length_of_stay(group_by="month")
            los = los_dict.get(f"{period.month}月", None)

            # 利用率
            util_dict = self.bed_utilization_rate(
                start_date=period, end_date=period_end, by_month=False
            )
            util = util_dict.get("utilization_rate", 0.0)

            # 周转率
            turn_dict = self.turnover_rate(start_date=period, end_date=period_end)
            turn = turn_dict.get("turnover_rate", 0.0)

            monthly_stats.append(
                {
                    "year_month": ym,
                    "admissions": admissions,
                    "discharges": discharges,
                    "avg_los": round(los, 2) if los else None,
                    "utilization_rate": util,
                    "turnover_rate": turn,
                }
            )

        # 计算环比变化
        for i in range(1, len(monthly_stats)):
            prev = monthly_stats[i - 1]
            curr = monthly_stats[i]

            for key in [
                "admissions",
                "discharges",
                "avg_los",
                "utilization_rate",
                "turnover_rate",
            ]:
                if (
                    prev.get(key) is not None
                    and curr.get(key) is not None
                    and prev[key] != 0
                ):
                    change_key = f"{key}_mom_change"
                    curr[change_key] = round((curr[key] - prev[key]) / prev[key], 4)
                else:
                    curr[change_key] = None

        return {
            "monthly": monthly_stats,
            "summary": self._summarize_trend(monthly_stats),
        }

    def _summarize_trend(self, monthly_stats: List[Dict]) -> Dict[str, Any]:
        """趋势摘要"""
        if not monthly_stats:
            return {}

        los_vals = [m["avg_los"] for m in monthly_stats if m.get("avg_los") is not None]
        util_vals = [
            m["utilization_rate"]
            for m in monthly_stats
            if m.get("utilization_rate") is not None
        ]
        turn_vals = [
            m["turnover_rate"]
            for m in monthly_stats
            if m.get("turnover_rate") is not None
        ]

        return {
            "avg_los_overall": round(np.mean(los_vals), 2) if los_vals else None,
            "avg_utilization": round(np.mean(util_vals), 4) if util_vals else None,
            "avg_turnover": round(np.mean(turn_vals), 2) if turn_vals else None,
            "los_trend": self._calc_trend_direction(los_vals) if los_vals else "stable",
            "util_trend": (
                self._calc_trend_direction(util_vals) if util_vals else "stable"
            ),
            "turnover_trend": (
                self._calc_trend_direction(turn_vals) if turn_vals else "stable"
            ),
        }

    def _calc_trend_direction(self, values: List[float]) -> str:
        """计算趋势方向（简单线性回归斜率符号）"""
        if len(values) < 2:
            return "stable"
        x = np.arange(len(values))
        slope = np.polyfit(x, values, 1)[0]
        if slope > 0.05:
            return "increasing"
        elif slope < -0.05:
            return "decreasing"
        return "stable"

    # ─────────────────────────────────────────────────────────
    # 6. 内部辅助
    # ─────────────────────────────────────────────────────────

    def _add_los_field(self, df: pd.DataFrame) -> pd.DataFrame:
        """添加住院日字段"""
        if "length_of_stay" not in df.columns:
            df = df.copy()
            df["length_of_stay"] = (
                df["out_time"] - df["in_time"]
            ).dt.total_seconds() / 86400
        return df

    # ─────────────────────────────────────────────────────────
    # 7. 综合统计报告
    # ─────────────────────────────────────────────────────────

    def full_report(self) -> Dict[str, Any]:
        """
        生成综合统计报告

        Returns:
            包含所有统计指标的字典
        """
        if self.df is None or self.df.empty:
            return {}

        report = {
            "basic_stats": self._basic_stats(),
            "avg_los": {
                "overall": self.avg_length_of_stay(),
                "by_month": self.avg_length_of_stay(group_by="month"),
                "by_department": self.avg_length_of_stay(group_by="department"),
                "median": self.median_length_of_stay(),
                "distribution": self.los_distribution(),
            },
            "utilization": {
                "overall": self.bed_utilization_rate(),
                "by_month": self.bed_utilization_rate(by_month=True),
            },
            "turnover": {
                "overall": self.turnover_rate(),
                "by_month": self.turnover_rate(by_month=True),
            },
            "peak": self.peak_occupancy(),
            "trend": self.trend_analysis(),
        }
        return report

    def _basic_stats(self) -> Dict[str, Any]:
        """基础统计"""
        if self.df is None or self.df.empty:
            return {}

        df = self.df.copy()
        if "length_of_stay" not in df.columns:
            df = self._add_los_field(df)

        return {
            "total_admissions": len(df),
            "total_beds": self.num_beds,
            "date_range": {
                "start": str(df["in_time"].min()),
                "end": str(df["out_time"].max()),
            },
            "departments": (
                df["department"].unique().tolist() if "department" in df.columns else []
            ),
            "avg_los_overall": round(float(df["length_of_stay"].mean()), 2),
            "max_los": round(float(df["length_of_stay"].max()), 2),
            "min_los": round(float(df["length_of_stay"].min()), 2),
        }

    # ─────────────────────────────────────────────────────────
    # 8. 多院区统计
    # ─────────────────────────────────────────────────────────

    def get_campus_info(self) -> Dict[str, Any]:
        """
        获取院区信息

        Returns:
            院区列表和各院区记录数
        """
        if self.df is None or self.df.empty:
            return {"has_campus": False, "campuses": [], "counts": {}}

        if "campus" not in self.df.columns:
            return {"has_campus": False, "campuses": [], "counts": {}}

        counts = self.df["campus"].value_counts().to_dict()
        return {"has_campus": True, "campuses": list(counts.keys()), "counts": counts}

    def avg_length_of_stay_by_campus(self) -> Dict[str, float]:
        """
        计算各院区平均住院日

        Returns:
            各院区平均住院日字典
        """
        if self.df is None or self.df.empty:
            return {}

        if "campus" not in self.df.columns:
            return {}

        if "length_of_stay" not in self.df.columns:
            self.df = self._add_los_field(self.df)

        result = {}
        for campus, grp in self.df.groupby("campus"):
            result[campus] = round(float(grp["length_of_stay"].mean()), 2)
        return result

    def bed_utilization_by_campus(
        self, campus_beds: Optional[Dict[str, int]] = None
    ) -> Dict[str, float]:
        """
        计算各院区床位利用率

        Args:
            campus_beds: 各院区床位数字典，如 {'院区A': 20, '院区B': 15}

        Returns:
            各院区利用率字典
        """
        if self.df is None or self.df.empty:
            return {}

        if "campus" not in self.df.columns:
            return {}

        if campus_beds is None:
            # 默认每个院区10床
            campus_beds = {c: 10 for c in self.df["campus"].unique()}

        result = {}
        for campus, grp in self.df.groupby("campus"):
            num_beds = campus_beds.get(campus, 10)
            # 计算该院区的利用率
            engine = StatisticsEngine(df=grp, num_beds=num_beds)
            util_dict = engine.bed_utilization_rate()
            result[campus] = util_dict.get("utilization_rate", 0.0)
        return result

    def turnover_rate_by_campus(
        self, campus_beds: Optional[Dict[str, int]] = None
    ) -> Dict[str, float]:
        """
        计算各院区周转率

        Args:
            campus_beds: 各院区床位数字典

        Returns:
            各院区周转率字典
        """
        if self.df is None or self.df.empty:
            return {}

        if "campus" not in self.df.columns:
            return {}

        if campus_beds is None:
            campus_beds = {c: 10 for c in self.df["campus"].unique()}

        result = {}
        for campus, grp in self.df.groupby("campus"):
            num_beds = campus_beds.get(campus, 10)
            engine = StatisticsEngine(df=grp, num_beds=num_beds)
            turn_dict = engine.turnover_rate()
            result[campus] = turn_dict.get("turnover_rate", 0.0)
        return result

    def full_report_by_campus(
        self, campus_beds: Optional[Dict[str, int]] = None
    ) -> Dict[str, Any]:
        """
        生成各院区完整统计报告

        Args:
            campus_beds: 各院区床位数字典

        Returns:
            各院区完整统计报告
        """
        if self.df is None or self.df.empty:
            return {}

        if "campus" not in self.df.columns:
            return {}

        campus_info = self.get_campus_info()
        if not campus_info["has_campus"]:
            return {}

        if campus_beds is None:
            campus_beds = {c: 10 for c in campus_info["campuses"]}

        reports = {}
        for campus in campus_info["campuses"]:
            campus_df = self.df[self.df["campus"] == campus].copy()
            num_beds = campus_beds.get(campus, 10)
            engine = StatisticsEngine(df=campus_df, num_beds=num_beds)
            reports[campus] = engine.full_report()

        # 添加汇总报告
        reports["_summary"] = {
            "total_admissions": len(self.df),
            "total_beds": sum(campus_beds.values()),
            "campus_count": len(campus_info["campuses"]),
            "campuses": campus_info["campuses"],
            "avg_los_overall": self.avg_length_of_stay_by_campus(),
            "utilization_by_campus": self.bed_utilization_by_campus(campus_beds),
            "turnover_by_campus": self.turnover_rate_by_campus(campus_beds),
        }

        return reports


def load_and_analyze(file_path: str, num_beds: int = 30, **kwargs) -> StatisticsEngine:
    """
    便捷函数：加载数据并初始化统计引擎

    Args:
        file_path: 数据文件路径
        num_beds: 床位数
        **kwargs: 传递给 DataProcessor 的参数

    Returns:
        StatisticsEngine 实例
    """
    from data_loader import load_icu_data

    df = load_icu_data(file_path, **kwargs)
    return StatisticsEngine(df=df, num_beds=num_beds)
