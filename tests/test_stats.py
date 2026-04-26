"""
ICU床位需求约束反演优化器 - 统计模块单元测试

测试 StatisticsEngine 类的各项功能：
- 平均住院日计算
- 床位利用率计算
- 周转率计算
- 在院患者峰值统计
- 历史趋势分析
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from src.stats import StatisticsEngine


class TestStatisticsEngineInit:
    """StatisticsEngine 初始化测试"""

    def test_init_with_dataframe(self, sample_icu_dataframe):
        """测试使用DataFrame初始化"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        assert engine.df is not None
        assert engine.num_beds == 30

    def test_init_empty(self):
        """测试空初始化"""
        engine = StatisticsEngine()
        assert engine.df is None
        assert engine.num_beds == 30  # 默认值

    def test_set_data(self, sample_icu_dataframe):
        """测试设置数据"""
        engine = StatisticsEngine()
        engine.set_data(sample_icu_dataframe)
        assert engine.df is not None

    def test_set_num_beds(self):
        """测试设置床位数"""
        engine = StatisticsEngine()
        engine.set_num_beds(50)
        assert engine.num_beds == 50


class TestAvgLengthOfStay:
    """平均住院日测试"""

    def test_avg_los_overall(self, sample_icu_dataframe):
        """测试总体平均住院日"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.avg_length_of_stay()

        assert 'overall' in result
        assert result['overall'] > 0
        assert result['overall'] < 30  # 应该合理范围内

    def test_avg_los_by_month(self, sample_icu_dataframe):
        """测试按月平均住院日"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.avg_length_of_stay(group_by='month')

        assert len(result) > 0
        for key, value in result.items():
            assert value > 0

    def test_avg_los_by_department(self, sample_icu_dataframe):
        """测试按科室平均住院日"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.avg_length_of_stay(group_by='department')

        # 如果有多个科室，应该有多个结果
        assert len(result) > 0

    def test_avg_los_empty_data(self):
        """测试空数据"""
        engine = StatisticsEngine()
        result = engine.avg_length_of_stay()
        assert result == {}


class TestMedianLengthOfStay:
    """住院日中位数测试"""

    def test_median_los(self, sample_icu_dataframe):
        """测试住院日中位数"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.median_length_of_stay()

        assert 'median' in result
        assert 'p25' in result
        assert 'p75' in result
        assert 'p90' in result
        assert result['p25'] <= result['median']
        assert result['median'] <= result['p75']

    def test_median_los_empty_data(self):
        """测试空数据"""
        engine = StatisticsEngine()
        result = engine.median_length_of_stay()
        assert result == {}


class TestLosDistribution:
    """住院日分布测试"""

    def test_los_distribution_default_bins(self, sample_icu_dataframe):
        """测试默认分箱分布"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.los_distribution()

        assert len(result) > 0
        # 检查分箱标签
        for label, count in result.items():
            assert count >= 0
            assert '天' in label

    def test_los_distribution_custom_bins(self, sample_icu_dataframe):
        """测试自定义分箱"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        custom_bins = [0, 5, 10, 20, 999]
        result = engine.los_distribution(bins=custom_bins)

        assert len(result) == len(custom_bins) - 1

    def test_los_distribution_empty_data(self):
        """测试空数据"""
        engine = StatisticsEngine()
        result = engine.los_distribution()
        assert result == {}


class TestBedUtilizationRate:
    """床位利用率测试"""

    def test_bed_utilization_overall(self, sample_icu_dataframe):
        """测试总体床位利用率"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.bed_utilization_rate()

        assert 'utilization_rate' in result
        assert 0 <= result['utilization_rate'] <= 1

    def test_bed_utilization_by_month(self, sample_icu_dataframe):
        """测试按月床位利用率"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.bed_utilization_rate(by_month=True)

        assert len(result) > 0
        for month, rate in result.items():
            assert 0 <= rate <= 1

    def test_bed_utilization_empty_data(self):
        """测试空数据"""
        engine = StatisticsEngine()
        result = engine.bed_utilization_rate()
        assert result == {}

    def test_bed_utilization_zero_beds(self, sample_icu_dataframe):
        """测试床位数为零的情况"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=0)
        result = engine.bed_utilization_rate()
        # 应该返回空或0
        assert result == {} or result.get('utilization_rate') == 0


class TestDailyOccupancySeries:
    """每日在院人数时序测试"""

    def test_daily_occupancy_series(self, sample_icu_dataframe):
        """测试每日在院人数"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.daily_occupancy_series()

        assert len(result) > 0
        # 检查日期格式
        for date_str, count in result.items():
            assert len(date_str) == 10  # YYYY-MM-DD
            assert count >= 0
            assert count <= 30  # 不应超过总床位数

    def test_daily_occupancy_within_range(self, sample_icu_dataframe):
        """测试指定时间范围"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        start = datetime(2024, 1, 1)
        end = datetime(2024, 3, 31)
        result = engine.daily_occupancy_series(start_date=start, end_date=end)

        assert len(result) > 0


class TestTurnoverRate:
    """周转率测试"""

    def test_turnover_rate_overall(self, sample_icu_dataframe):
        """测试总体周转率"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.turnover_rate()

        assert 'turnover_rate' in result
        assert result['turnover_rate'] >= 0

    def test_turnover_rate_by_month(self, sample_icu_dataframe):
        """测试按月周转率"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.turnover_rate(by_month=True)

        assert len(result) > 0
        for month, rate in result.items():
            assert rate >= 0

    def test_turnover_rate_empty_data(self):
        """测试空数据"""
        engine = StatisticsEngine()
        result = engine.turnover_rate()
        assert result == {}


class TestPeakOccupancy:
    """在院患者峰值测试"""

    def test_peak_occupancy(self, sample_icu_dataframe):
        """测试峰值统计"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.peak_occupancy()

        assert 'peak_count' in result
        assert 'peak_date' in result
        assert 'top5_peaks' in result
        assert result['peak_count'] >= 0

    def test_peak_occupancy_empty_data(self):
        """测试空数据"""
        engine = StatisticsEngine()
        result = engine.peak_occupancy()
        assert result == {}


class TestTrendAnalysis:
    """历史趋势分析测试"""

    def test_trend_analysis(self, sample_icu_dataframe):
        """测试趋势分析"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.trend_analysis()

        assert 'monthly' in result
        assert 'summary' in result
        assert len(result['monthly']) > 0

    def test_trend_analysis_summary(self, sample_icu_dataframe):
        """测试趋势摘要"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.trend_analysis()

        summary = result['summary']
        assert 'avg_los_overall' in summary
        assert 'avg_utilization' in summary
        assert 'avg_turnover' in summary

    def test_trend_analysis_empty_data(self):
        """测试空数据"""
        engine = StatisticsEngine()
        result = engine.trend_analysis()
        assert result == {}


class TestFullReport:
    """综合统计报告测试"""

    def test_full_report(self, sample_icu_dataframe):
        """测试完整报告生成"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.full_report()

        assert 'basic_stats' in result
        assert 'avg_los' in result
        assert 'utilization' in result
        assert 'turnover' in result
        assert 'peak' in result
        assert 'trend' in result

    def test_full_report_basic_stats(self, sample_icu_dataframe):
        """测试报告中的基础统计"""
        engine = StatisticsEngine(df=sample_icu_dataframe, num_beds=30)
        result = engine.full_report()

        basic = result['basic_stats']
        assert 'total_admissions' in basic
        assert 'total_beds' in basic
        assert 'date_range' in basic
        assert basic['total_admissions'] == 20

    def test_full_report_empty_data(self):
        """测试空数据"""
        engine = StatisticsEngine()
        result = engine.full_report()
        assert result == {}


class TestEdgeCases:
    """边界情况测试"""

    def test_single_record(self, sample_icu_dataframe):
        """测试单条记录"""
        single_df = sample_icu_dataframe.head(1)
        engine = StatisticsEngine(df=single_df, num_beds=30)

        los = engine.avg_length_of_stay()
        assert los['overall'] > 0

    def test_very_short_stay(self):
        """测试极短住院"""
        df = pd.DataFrame([{
            'patient_id': 'P001',
            'in_time': datetime(2024, 1, 1, 10, 0),
            'out_time': datetime(2024, 1, 1, 12, 0),  # 2小时
            'department': 'ICU-A'
        }])
        engine = StatisticsEngine(df=df, num_beds=30)
        los = engine.avg_length_of_stay()

        assert los['overall'] < 1  # 应该小于1天

    def test_very_long_stay(self):
        """测试超长住院"""
        df = pd.DataFrame([{
            'patient_id': 'P001',
            'in_time': datetime(2024, 1, 1),
            'out_time': datetime(2024, 1, 1) + timedelta(days=60),  # 60天
            'department': 'ICU-A'
        }])
        engine = StatisticsEngine(df=df, num_beds=30)
        los = engine.avg_length_of_stay()

        assert los['overall'] >= 50  # 应该约60天

    def test_high_utilization(self):
        """测试高利用率场景"""
        # 创建高利用率数据：多人同时在院
        base = datetime(2024, 1, 1)
        records = []
        for i in range(10):
            records.append({
                'patient_id': f'P{i:03d}',
                'in_time': base,
                'out_time': base + timedelta(days=30),  # 所有人同时在院30天
                'department': 'ICU-A'
            })

        df = pd.DataFrame(records)
        engine = StatisticsEngine(df=df, num_beds=10)
        util = engine.bed_utilization_rate()

        assert util['utilization_rate'] > 0.5  # 应该较高
