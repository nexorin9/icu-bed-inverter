"""
ICU 床位需求约束反演优化器 - 合成数据生成器

生成模拟 ICU 历史数据，用于测试和演示。
支持住院时长分布模拟、季节性波动模拟、设备故障模拟。
"""

import random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Tuple
import json


class SyntheticDataGenerator:
    """ICU 合成数据生成器"""

    # 出科去向选项
    OUTCOMES = [
        "转出普通病房",
        "转出普通病房",
        "转出普通病房",  # 最常见
        "出院",
        "出院",
        "死亡",
        "死亡",  # 约10-15%
        "转院",
        "放弃治疗离院",
    ]

    # 科室选项
    DEPARTMENTS = [
        "ICU-A区",
        "ICU-B区",
        "ICU-C区",
        "综合ICU",
        "外科ICU",
        "内科ICU",
        "急诊ICU",
    ]

    # 每月基础入住率（模拟季节性波动）
    MONTHLY_OCCUPANCY_RATES = {
        1: 0.82,  # 1月 冬季，呼吸疾病高发
        2: 0.85,  # 2月 春节期间危重患者多
        3: 0.78,  # 3月
        4: 0.72,  # 4月 相对平稳
        5: 0.70,  # 5月
        6: 0.75,  # 6月 夏季初期
        7: 0.80,  # 7月 高温天气
        8: 0.85,  # 8月 暑期高峰
        9: 0.78,  # 9月
        10: 0.75,  # 10月
        11: 0.80,  # 11月 秋冬换季
        12: 0.88,  # 12月 冬季高峰
    }

    def __init__(
        self, seed: Optional[int] = 42, base_occupancy: float = 0.75, num_beds: int = 30
    ):
        """
        初始化生成器

        Args:
            seed: 随机种子，确保可复现
            base_occupancy: 基础入住率
            num_beds: ICU 床位数（影响并发上限）
        """
        self.seed = seed
        self.base_occupancy = base_occupancy
        self.num_beds = num_beds
        random.seed(seed)
        np.random.seed(seed)

        # 住院时长分布参数（对数正态分布，模拟右偏）
        # 均值约5天，标准差约3天
        self.los_mean = 4.5
        self.los_std = 2.8

        # 设备故障配置
        self.equipment_failure_rate = 0.02  # 每月约2%的床位可能发生故障
        self.equipment_failure_duration_hours = (4, 48)  # 故障持续4-48小时

    def generate_patient_id(self, index: int) -> str:
        """生成患者ID"""
        return f"ICU{str(index+1).zfill(6)}"

    def generate_length_of_stay(self, month: int) -> float:
        """
        生成住院时长（天）

        使用对数正态分布，模拟真实ICU住院时长分布
        冬季月份住院时长略长
        """
        # 冬季月份住院时长增加约15%
        seasonal_multiplier = 1.0 + (0.15 if month in [12, 1, 2] else 0)

        # 对数正态分布
        # log(los) ~ N(log(mean), sigma^2)
        # 由 mean = exp(mu + sigma^2/2) 和 std^2 = (exp(sigma^2) - 1) * exp(2*mu + sigma^2) 反推
        sigma = self.los_std / self.los_mean
        mu = np.log(self.los_mean) - sigma**2 / 2

        los_hours = np.random.lognormal(mu + np.log(seasonal_multiplier), sigma) * 24

        # 限制最小值和最大值（ICU住院时长通常在数小时到30天）
        los_hours = max(2, min(los_hours, 720))  # 2小时到30天

        return los_hours / 24  # 转换为天

    def generate_in_time(self, year: int, month: int, existing_count: int) -> datetime:
        """
        生成入科时间

        Args:
            year: 年份
            month: 月份
            existing_count: 当前在科患者数

        Returns:
            入科时间
        """
        # 每月随机一天
        days_in_month = 31 if month in [1, 3, 5, 7, 8, 10, 12] else 30
        if month == 2:
            days_in_month = 29 if year % 4 == 0 else 28

        day = random.randint(1, days_in_month)

        # 根据当前入住率决定是否允许新患者入科
        # 如果当前入住率较高，新患者入科概率降低
        # 夜间入科概率较低（危重患者多为急诊入院）
        # 0-6点: 3%, 6-12点: 8%, 12-18点: 6%, 18-24点: 3%
        # 归一化: 0.01875*6 + 0.05*6 + 0.0375*6 + 0.01875*6 = 0.75 ≈ 1.0
        hour_probs = [1 / 24] * 24  # 简化：均匀分布
        hour = np.random.choice(list(range(24)), p=hour_probs)

        minute = random.randint(0, 59)
        second = random.randint(0, 59)

        return datetime(year, month, day, hour, minute, second)

    def should_generate_admission(self, month: int, current_count: int) -> bool:
        """
        决定是否生成新的入院记录

        基于当前入住率和月份基础入住率
        """
        target_rate = self.MONTHLY_OCCUPANCY_RATES.get(month, self.base_occupancy)
        target_count = target_rate * self.num_beds

        # 如果当前床位已满，入科概率降低
        if current_count >= self.num_beds:
            return random.random() < 0.1  # 仅10%概率接受新患者

        # 如果接近目标入住率，按目标率决定
        if current_count >= target_count:
            return random.random() < 0.3

        # 如果低于目标入住率，提高入科概率
        deficit_ratio = (target_count - current_count) / target_count
        return random.random() < (0.5 + deficit_ratio * 0.5)

    def generate_outcome(self) -> str:
        """生成出科去向"""
        return random.choice(self.OUTCOMES)

    def generate_department(self) -> str:
        """生成科室"""
        return random.choice(self.DEPARTMENTS)

    def generate_bed_id(self, dept: str) -> str:
        """生成床位号"""
        bed_num = random.randint(1, self.num_beds // len(self.DEPARTMENTS))
        return f"{dept}-{(str(bed_num)).zfill(2)}"

    def generate_equipment_failures(
        self, start_date: datetime, end_date: datetime
    ) -> List[Tuple[datetime, datetime, str]]:
        """
        生成设备故障事件

        Returns:
            List of (故障开始时间, 故障结束时间, 影响床位号)
        """
        failures = []

        # 每月平均故障次数
        avg_failures_per_month = self.equipment_failure_rate * self.num_beds * 30

        current_date = start_date
        current_month = current_date.month
        days_in_month = 0

        while current_date < end_date:
            # 统计当月天数
            if current_date.month != current_month:
                current_month = current_date.month
                days_in_month = 0

            days_in_month += 1

            # 泊松过程模拟故障
            expected_failures = avg_failures_per_month / 30
            if np.random.poisson(expected_failures) > 0:
                # 生成一次故障
                failure_start = current_date + timedelta(
                    hours=random.randint(0, 23), minutes=random.randint(0, 59)
                )
                duration_hours = random.randint(
                    self.equipment_failure_duration_hours[0],
                    self.equipment_failure_duration_hours[1],
                )
                failure_end = failure_start + timedelta(hours=duration_hours)

                if failure_end <= end_date:
                    dept = random.choice(self.DEPARTMENTS)
                    bed = self.generate_bed_id(dept)
                    failures.append((failure_start, failure_end, bed))

            current_date += timedelta(days=1)

        return failures

    def generate_admissions(
        self,
        start_year: int = 2024,
        start_month: int = 1,
        end_year: int = 2024,
        end_month: int = 12,
        total_records: Optional[int] = None,
    ) -> pd.DataFrame:
        """
        生成 ICU 入科记录

        Args:
            start_year: 开始年份
            start_month: 开始月份
            end_year: 结束年份
            end_month: 结束月份
            total_records: 指定总记录数，如果为None则根据入住率自动计算

        Returns:
            DataFrame with columns: patient_id, in_time, out_time, department, bed_id, outcome
        """
        records = []
        patient_counter = 0

        # 计算时间范围
        current_date = datetime(start_year, start_month, 1)
        end_date = (
            datetime(end_year, end_month, 28)
            if end_month == 12
            else datetime(end_year, end_month + 1, 1)
        )
        end_date = min(end_date, datetime.now())

        # 追踪当前在科患者（用于计算入住率）
        active_patients = []  # List of (in_time, expected_out_time, record)
        current_month = start_month

        while current_date < end_date:
            # 检查是否进入新月份
            if current_date.month != current_month:
                current_month = current_date.month

            # 处理患者出院（检查是否有患者应该出院）
            still_active = []
            for patient in active_patients:
                in_time, expected_out, record = patient
                if current_date >= expected_out:
                    # 出院
                    records.append(record)
                    patient_counter += 1
                else:
                    still_active.append(patient)
            active_patients = still_active

            # 决定是否生成新患者
            if self.should_generate_admission(current_month, len(active_patients)):
                # 生成新患者
                patient_id = self.generate_patient_id(patient_counter)
                in_time = self.generate_in_time(
                    current_date.year, current_date.month, len(active_patients)
                )
                los_days = self.generate_length_of_stay(current_month)
                out_time = in_time + timedelta(days=los_days)

                # 确保出院时间在范围内
                if out_time > end_date:
                    out_time = end_date

                dept = self.generate_department()
                bed = self.generate_bed_id(dept)
                outcome = self.generate_outcome()

                record = {
                    "patient_id": patient_id,
                    "in_time": in_time,
                    "out_time": out_time,
                    "department": dept,
                    "bed_id": bed,
                    "outcome": outcome,
                    "length_of_stay": los_days,
                }

                active_patients.append((in_time, out_time, record))

            # 推进到下一天（或下几个小时，加快仿真）
            current_date += timedelta(hours=random.choice([4, 6, 8, 12]))

        # 处理最后还在院的患者 - 按end_date结算
        for patient in active_patients:
            in_time, expected_out, record = patient
            if record not in records:
                record["out_time"] = min(expected_out, end_date)
                records.append(record)

        # 如果指定了总记录数，随机采样
        if total_records and len(records) > total_records:
            random.shuffle(records)
            records = records[:total_records]
            # 重新排序
            records.sort(key=lambda x: x["in_time"])

        # 重新编号
        for i, record in enumerate(records):
            record["patient_id"] = self.generate_patient_id(i)

        df = pd.DataFrame(records)

        if not df.empty:
            df = df.sort_values("in_time").reset_index(drop=True)

        return df

    def save_to_csv(self, df: pd.DataFrame, file_path: str) -> None:
        """保存为 CSV"""
        Path(file_path).parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(file_path, index=False, encoding="utf-8-sig")

    def save_to_excel(self, df: pd.DataFrame, file_path: str) -> None:
        """保存为 Excel"""
        Path(file_path).parent.mkdir(parents=True, exist_ok=True)
        df.to_excel(file_path, index=False, engine="openpyxl")

    def save_to_json(self, df: pd.DataFrame, file_path: str) -> None:
        """保存为 JSON"""
        Path(file_path).parent.mkdir(parents=True, exist_ok=True)
        # 转换datetime为字符串
        df_copy = df.copy()
        df_copy["in_time"] = df_copy["in_time"].astype(str)
        df_copy["out_time"] = df_copy["out_time"].astype(str)
        df_copy.to_json(file_path, orient="records", force_ascii=False, indent=2)


def generate_sample_data(
    output_dir: str = "data", num_records: int = 500, seed: int = 42
) -> dict:
    """
    生成示例数据文件

    Args:
        output_dir: 输出目录
        num_records: 生成的记录数
        seed: 随机种子

    Returns:
        生成文件的信息字典
    """
    generator = SyntheticDataGenerator(seed=seed, num_beds=30, base_occupancy=0.75)

    # 生成2024年全年数据
    df = generator.generate_admissions(
        start_year=2024,
        start_month=1,
        end_year=2024,
        end_month=12,
        total_records=num_records,
    )

    # 添加衍生字段
    df["length_of_stay"] = (df["out_time"] - df["in_time"]).dt.total_seconds() / 86400
    df["in_month"] = df["in_time"].dt.month

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    files_info = {}

    # 保存三种格式
    csv_path = output_path / "icu_admissions_2024.csv"
    generator.save_to_csv(df, str(csv_path))
    files_info["csv"] = str(csv_path)

    excel_path = output_path / "icu_admissions_2024.xlsx"
    generator.save_to_excel(df, str(excel_path))
    files_info["excel"] = str(excel_path)

    json_path = output_path / "icu_admissions_2024.json"
    generator.save_to_json(df, str(json_path))
    files_info["json"] = str(json_path)

    # 生成数据统计
    stats = {
        "total_records": len(df),
        "date_range": {
            "start": str(df["in_time"].min()),
            "end": str(df["out_time"].max()),
        },
        "avg_length_of_stay": float(df["length_of_stay"].mean()),
        "median_length_of_stay": float(df["length_of_stay"].median()),
        "occupancy_rate": len(df) / (365 * 30),  # 简化计算
        "outcome_distribution": df["outcome"].value_counts().to_dict(),
        "department_distribution": df["department"].value_counts().to_dict(),
        "monthly_distribution": df["in_month"].value_counts().sort_index().to_dict(),
    }

    stats_path = output_path / "data_stats.json"
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    files_info["stats"] = str(stats_path)

    return files_info


if __name__ == "__main__":
    # 直接运行生成示例数据
    files = generate_sample_data()
    print("生成文件:")
    for fmt, path in files.items():
        print(f"  {fmt}: {path}")
