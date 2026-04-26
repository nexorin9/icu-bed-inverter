"""
ICU 床位需求约束反演优化器 - 多格式数据加载器

支持 CSV/Excel/JSON 格式的 ICU 入出科数据加载，
实现字段自动识别、数据清洗和数据验证。
"""

import json
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, List, Any, Tuple


class DataFormatError(Exception):
    """数据格式错误异常"""

    pass


class DataValidationError(Exception):
    """数据验证错误异常"""

    pass


class DataProcessor:
    """多格式 ICU 数据加载器"""

    # 标准字段名映射（支持多种命名方式）
    FIELD_MAPPINGS = {
        "patient_id": [
            "patient_id",
            "patientid",
            "patient_id",
            "患者ID",
            "patient_no",
            "mrn",
        ],
        "in_time": [
            "in_time",
            "intime",
            "in_time",
            "入科时间",
            "admit_time",
            "admission_time",
            "in_time_local",
        ],
        "out_time": [
            "out_time",
            "outtime",
            "out_time",
            "出科时间",
            "discharge_time",
            "leave_time",
            "out_time_local",
        ],
        "department": ["department", "dept", "科室", "ward", "unit"],
        "bed_id": ["bed_id", "bedid", "bed_no", "bed", "床位号", "bed_id_local"],
        "outcome": ["outcome", "discharge_type", "出科去向", "disposition"],
        "campus": ["campus", "院区", "branch", "branch_id", "hospital_branch"],
    }

    # 必需字段
    REQUIRED_FIELDS = ["patient_id", "in_time", "out_time"]

    def __init__(self):
        self.data: Optional[pd.DataFrame] = None
        self.field_map: Dict[str, str] = {}
        self.load_stats: Dict[str, Any] = {}

    def load_csv(self, file_path: str) -> pd.DataFrame:
        """加载 CSV 文件"""
        path = Path(file_path)
        if not path.exists():
            raise DataFormatError(f"文件不存在: {file_path}")

        try:
            df = pd.read_csv(file_path, encoding="utf-8-sig")
        except UnicodeDecodeError:
            try:
                df = pd.read_csv(file_path, encoding="gbk")
            except Exception as e:
                raise DataFormatError(f"CSV 文件读取失败: {e}")

        self.data = df
        self._auto_map_fields()
        self.load_stats = {"format": "csv", "rows": len(df), "columns": len(df.columns)}
        return df

    def load_excel(
        self, file_path: str, sheet_name: Optional[str] = None
    ) -> pd.DataFrame:
        """加载 Excel 文件"""
        path = Path(file_path)
        if not path.exists():
            raise DataFormatError(f"文件不存在: {file_path}")

        try:
            if sheet_name:
                df = pd.read_excel(file_path, sheet_name=sheet_name, engine="openpyxl")
            else:
                df = pd.read_excel(file_path, engine="openpyxl")
        except Exception as e:
            raise DataFormatError(f"Excel 文件读取失败: {e}")

        self.data = df
        self._auto_map_fields()
        self.load_stats = {
            "format": "excel",
            "rows": len(df),
            "columns": len(df.columns),
            "sheet": sheet_name or "default",
        }
        return df

    def load_json(self, file_path: str) -> pd.DataFrame:
        """加载 JSON 文件"""
        path = Path(file_path)
        if not path.exists():
            raise DataFormatError(f"文件不存在: {file_path}")

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            # 支持多种 JSON 格式
            if isinstance(data, list):
                df = pd.DataFrame(data)
            elif isinstance(data, dict):
                if "data" in data:
                    df = pd.DataFrame(data["data"])
                elif "records" in data:
                    df = pd.DataFrame(data["records"])
                else:
                    # 单条记录转为单行 DataFrame
                    df = pd.DataFrame([data])
            else:
                raise DataFormatError("JSON 数据格式不支持")

        except json.JSONDecodeError as e:
            raise DataFormatError(f"JSON 解析失败: {e}")

        self.data = df
        self._auto_map_fields()
        self.load_stats = {
            "format": "json",
            "rows": len(df),
            "columns": len(df.columns),
        }
        return df

    def load(self, file_path: str, **kwargs) -> pd.DataFrame:
        """自动识别格式加载数据"""
        path = Path(file_path)
        suffix = path.suffix.lower()

        if suffix == ".csv":
            return self.load_csv(file_path)
        elif suffix in [".xlsx", ".xls"]:
            return self.load_excel(file_path, **kwargs)
        elif suffix == ".json":
            return self.load_json(file_path)
        else:
            raise DataFormatError(f"不支持的文件格式: {suffix}")

    def _auto_map_fields(self) -> None:
        """自动识别并映射字段名"""
        if self.data is None:
            raise DataFormatError("数据未加载")

        self.field_map = {}
        columns_lower = {col.lower(): col for col in self.data.columns}
        columns_set = set(columns_lower.keys())

        for standard_name, aliases in self.FIELD_MAPPINGS.items():
            for alias in aliases:
                if alias.lower() in columns_set:
                    self.field_map[standard_name] = columns_lower[alias.lower()]
                    break

        # 检查必需字段
        missing = []
        for field in self.REQUIRED_FIELDS:
            if field not in self.field_map:
                missing.append(field)

        if missing:
            raise DataFormatError(
                f"缺少必需字段: {missing}，请检查数据文件列名。"
                f"当前列名: {list(self.data.columns)}"
            )

    def clean(self) -> pd.DataFrame:
        """数据清洗"""
        if self.data is None:
            raise DataFormatError("数据未加载")

        df = self.data.copy()

        # 重命名列为标准名称
        rename_map = {v: k for k, v in self.field_map.items() if k != v}
        if rename_map:
            df = df.rename(columns=rename_map)

        # 处理空值
        initial_rows = len(df)
        df = df.dropna(subset=["patient_id", "in_time", "out_time"])
        dropped_na = initial_rows - len(df)
        self.load_stats["dropped_na"] = dropped_na

        # 时间字段类型转换
        df["in_time"] = pd.to_datetime(df["in_time"], errors="coerce")
        df["out_time"] = pd.to_datetime(df["out_time"], errors="coerce")

        # 异常时间过滤（入科时间晚于出科时间、出科时间在未来）
        initial_rows = len(df)
        future_date = datetime.now() + timedelta(days=1)
        df = df[df["out_time"] <= future_date]
        df = df[df["in_time"] <= df["out_time"]]
        dropped_time = initial_rows - len(df)
        self.load_stats["dropped_time_anomaly"] = dropped_time

        self.data = df
        return df

    def validate(self) -> Tuple[bool, List[str]]:
        """数据验证，返回 (是否通过, 错误列表)"""
        if self.data is None:
            raise DataFormatError("数据未加载")

        errors = []

        # 检查必需字段
        for field in self.REQUIRED_FIELDS:
            if field not in self.data.columns:
                errors.append(f"缺少必需字段: {field}")
            elif self.data[field].isna().any():
                null_count = self.data[field].isna().sum()
                errors.append(f"字段 {field} 存在 {null_count} 个空值")

        # 时间序矛盾检测
        if "in_time" in self.data.columns and "out_time" in self.data.columns:
            time_violations = self.data[self.data["in_time"] > self.data["out_time"]]
            if not time_violations.empty:
                errors.append(
                    f"发现 {len(time_violations)} 条入科时间晚于出科时间的记录"
                )

        # 患者ID重复检测
        if "patient_id" in self.data.columns:
            duplicates = self.data["patient_id"].duplicated().sum()
            if duplicates > 0:
                errors.append(f"发现 {duplicates} 个重复的患者ID")

        # 基本统计
        if not self.data.empty:
            self.load_stats["valid_rows"] = len(self.data)
            self.load_stats["date_range"] = {
                "min_in": str(self.data["in_time"].min()),
                "max_out": str(self.data["out_time"].max()),
            }

        is_valid = len(errors) == 0
        return is_valid, errors

    def get_stats(self) -> Dict[str, Any]:
        """获取加载统计信息"""
        return self.load_stats

    def get_campus_info(self) -> Dict[str, Any]:
        """
        获取院区信息

        Returns:
            包含院区列表和各院区记录数的字典
        """
        if self.data is None:
            raise DataFormatError("数据未加载")

        if "campus" not in self.data.columns:
            return {"has_campus_field": False, "campuses": [], "record_counts": {}}

        campus_counts = self.data["campus"].value_counts().to_dict()
        return {
            "has_campus_field": True,
            "campuses": list(campus_counts.keys()),
            "record_counts": campus_counts,
        }

    def get_data_by_campus(self, campus: str) -> pd.DataFrame:
        """
        获取指定院区的数据

        Args:
            campus: 院区名称

        Returns:
            该院区的数据DataFrame
        """
        if self.data is None:
            raise DataFormatError("数据未加载")

        if "campus" not in self.data.columns:
            raise DataValidationError("数据中不含院区字段，请先确保数据包含 campus 列")

        return self.data[self.data["campus"] == campus].copy()

    def add_default_campus(self, campus_name: str = "主院区") -> pd.DataFrame:
        """
        为数据添加默认院区（当数据中没有院区字段时）

        Args:
            campus_name: 默认院区名称

        Returns:
            添加院区后的DataFrame
        """
        if self.data is None:
            raise DataFormatError("数据未加载")

        if "campus" not in self.data.columns:
            self.data = self.data.copy()
            self.data["campus"] = campus_name
            self.load_stats["campus_added"] = campus_name

        return self.data

    def get_data(self) -> pd.DataFrame:
        """获取处理后的数据"""
        if self.data is None:
            raise DataFormatError("数据未加载")
        return self.data

    def add_derived_fields(self) -> pd.DataFrame:
        """添加衍生字段"""
        if self.data is None:
            raise DataFormatError("数据未加载")

        df = self.data.copy()

        # 住院时长（天）
        df["length_of_stay"] = (
            df["out_time"] - df["in_time"]
        ).dt.total_seconds() / 86400

        # 住院时长（小时）
        df["length_of_stay_hours"] = (
            df["out_time"] - df["in_time"]
        ).dt.total_seconds() / 3600

        # 入科月份
        df["in_month"] = df["in_time"].dt.month

        # 入科年份
        df["in_year"] = df["in_time"].dt.year

        # 是否超长住院（>14天）
        df["is_long_stay"] = df["length_of_stay"] > 14

        self.data = df
        return df


# 便捷函数
def load_icu_data(file_path: str, **kwargs) -> pd.DataFrame:
    """
    加载 ICU 数据的便捷函数

    Args:
        file_path: 数据文件路径（支持 CSV/Excel/JSON）
        **kwargs: 传递给加载器的额外参数

    Returns:
        清洗和验证后的 DataFrame
    """
    processor = DataProcessor()
    processor.load(file_path, **kwargs)
    processor.clean()
    is_valid, errors = processor.validate()
    if not is_valid:
        raise DataValidationError(f"数据验证失败: {'; '.join(errors)}")
    processor.add_derived_fields()
    return processor.get_data()
