"""
ICU床位需求约束反演优化器 - pytest配置与共享fixtures

提供测试所需的共享fixture，包括：
- 模拟ICU入出科数据DataFrame
- 临时文件路径（CSV/Excel/JSON）
- 常用场景参数
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import json


@pytest.fixture
def sample_icu_dataframe():
    """
    生成模拟ICU入出科记录DataFrame

    包含20条记录，时间跨度约3个月
    """
    np.random.seed(42)

    base_date = datetime(2024, 1, 1)

    # 生成住院时长（天）：均值7天，标准差3天的正态分布
    los_days = np.random.normal(7, 3, 20).clip(1, 21)

    records = []
    patient_id = 10001

    for i in range(20):
        in_time = base_date + timedelta(days=i * 4.5)  # 约每4.5天一人入科
        out_time = in_time + timedelta(hours=int(los_days[i] * 24))
        dept = np.random.choice(['ICU-A', 'ICU-B', 'ICU-C'])

        records.append({
            'patient_id': f'P{patient_id:04d}',
            'in_time': in_time,
            'out_time': out_time,
            'department': dept,
            'bed_id': f'B{np.random.randint(1, 31):02d}',
            'outcome': np.random.choice(['好转', '转出', '出院']),
        })
        patient_id += 1

    df = pd.DataFrame(records)
    return df


@pytest.fixture
def sample_csv_path(sample_icu_dataframe, tmp_path):
    """生成临时CSV文件路径"""
    csv_file = tmp_path / "test_icu_data.csv"
    sample_icu_dataframe.to_csv(csv_file, index=False, encoding='utf-8-sig')
    return str(csv_file)


@pytest.fixture
def sample_excel_path(sample_icu_dataframe, tmp_path):
    """生成临时Excel文件路径"""
    excel_file = tmp_path / "test_icu_data.xlsx"
    sample_icu_dataframe.to_excel(excel_file, index=False, engine='openpyxl')
    return str(excel_file)


@pytest.fixture
def sample_json_path(sample_icu_dataframe, tmp_path):
    """生成临时JSON文件路径"""
    json_file = tmp_path / "test_icu_data.json"
    data = sample_icu_dataframe.to_dict(orient='records')
    # 转换datetime为字符串
    for record in data:
        record['in_time'] = record['in_time'].isoformat()
        record['out_time'] = record['out_time'].isoformat()
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump({'data': data}, f, ensure_ascii=False, indent=2)
    return str(json_file)


@pytest.fixture
def normal_scenario_params():
    """标准场景参数"""
    from src.scenario_generator import ScenarioParams
    return ScenarioParams(
        name="normal",
        description="标准运营场景",
        target_turnover=2.5,
        avg_los_constraint=7.0,
        max_los_constraint=21.0,
        max_utilization=0.85,
        emergency_capacity=8,
        nurse_to_patient_ratio=0.4,
    )


@pytest.fixture
def high_load_scenario_params():
    """高负荷场景参数"""
    from src.scenario_generator import ScenarioParams
    return ScenarioParams(
        name="high_load",
        description="高负荷场景",
        target_turnover=3.0,
        avg_los_constraint=5.0,
        max_los_constraint=14.0,
        max_utilization=0.90,
        emergency_capacity=10,
        nurse_to_patient_ratio=0.5,
    )


@pytest.fixture
def empty_dataframe():
    """空DataFrame（边界测试用）"""
    return pd.DataFrame(columns=[
        'patient_id', 'in_time', 'out_time', 'department', 'bed_id', 'outcome'
    ])


@pytest.fixture
def messy_dataframe():
    """
    含异常数据的DataFrame（数据清洗测试用）

    包含：
    - 空值
    - 入科时间晚于出科时间
    - 出科时间在未来
    """
    future_date = datetime.now() + timedelta(days=30)

    records = [
        {'patient_id': 'P001', 'in_time': datetime(2024, 1, 1), 'out_time': datetime(2024, 1, 8), 'department': 'ICU-A'},
        {'patient_id': 'P002', 'in_time': datetime(2024, 1, 5), 'out_time': datetime(2024, 1, 2), 'department': 'ICU-A'},  # 时间矛盾
        {'patient_id': 'P003', 'in_time': datetime(2024, 1, 10), 'out_time': future_date, 'department': 'ICU-B'},  # 未来时间
        {'patient_id': None, 'in_time': datetime(2024, 1, 15), 'out_time': datetime(2024, 1, 20), 'department': 'ICU-A'},  # 空ID
    ]

    return pd.DataFrame(records)
