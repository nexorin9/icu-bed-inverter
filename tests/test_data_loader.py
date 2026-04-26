"""
ICU床位需求约束反演优化器 - 数据加载器单元测试

测试 DataProcessor 类的各项功能：
- 多格式文件加载（CSV/Excel/JSON）
- 字段自动识别
- 数据清洗
- 数据验证
"""

import pytest
import pandas as pd
from datetime import datetime, timedelta
from src.data_loader import (
    DataProcessor, DataFormatError, DataValidationError, load_icu_data
)


class TestDataProcessorInit:
    """DataProcessor 初始化测试"""

    def test_init_creates_empty_processor(self):
        """测试初始化创建空处理器"""
        processor = DataProcessor()
        assert processor.data is None
        assert processor.field_map == {}
        assert processor.load_stats == {}


class TestDataProcessorCSV:
    """CSV 加载测试"""

    def test_load_csv_success(self, sample_csv_path):
        """测试成功加载 CSV 文件"""
        processor = DataProcessor()
        df = processor.load_csv(sample_csv_path)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 20
        assert processor.load_stats['format'] == 'csv'
        assert processor.load_stats['rows'] == 20

    def test_load_csv_file_not_found(self):
        """测试加载不存在的文件"""
        processor = DataProcessor()
        with pytest.raises(DataFormatError, match="文件不存在"):
            processor.load_csv('/nonexistent/path/file.csv')

    def test_load_csv_auto_field_mapping(self, sample_csv_path):
        """测试字段自动映射"""
        processor = DataProcessor()
        processor.load_csv(sample_csv_path)
        assert 'patient_id' in processor.field_map
        assert 'in_time' in processor.field_map
        assert 'out_time' in processor.field_map


class TestDataProcessorExcel:
    """Excel 加载测试"""

    def test_load_excel_success(self, sample_excel_path):
        """测试成功加载 Excel 文件"""
        processor = DataProcessor()
        df = processor.load_excel(sample_excel_path)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 20
        assert processor.load_stats['format'] == 'excel'

    def test_load_excel_file_not_found(self):
        """测试加载不存在的 Excel 文件"""
        processor = DataProcessor()
        with pytest.raises(DataFormatError, match="文件不存在"):
            processor.load_excel('/nonexistent/path/file.xlsx')


class TestDataProcessorJSON:
    """JSON 加载测试"""

    def test_load_json_success(self, sample_json_path):
        """测试成功加载 JSON 文件"""
        processor = DataProcessor()
        df = processor.load_json(sample_json_path)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 20
        assert processor.load_stats['format'] == 'json'

    def test_load_json_file_not_found(self):
        """测试加载不存在的 JSON 文件"""
        processor = DataProcessor()
        with pytest.raises(DataFormatError, match="文件不存在"):
            processor.load_json('/nonexistent/path/file.json')


class TestDataProcessorAutoLoad:
    """自动格式识别加载测试"""

    def test_auto_load_csv(self, sample_csv_path):
        """测试自动识别加载 CSV"""
        processor = DataProcessor()
        df = processor.load(sample_csv_path)
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 20

    def test_auto_load_excel(self, sample_excel_path):
        """测试自动识别加载 Excel"""
        processor = DataProcessor()
        df = processor.load(sample_excel_path)
        assert isinstance(df, pd.DataFrame)

    def test_auto_load_json(self, sample_json_path):
        """测试自动识别加载 JSON"""
        processor = DataProcessor()
        df = processor.load(sample_json_path)
        assert isinstance(df, pd.DataFrame)

    def test_auto_load_unsupported_format(self):
        """测试不支持的文件格式"""
        processor = DataProcessor()
        with pytest.raises(DataFormatError, match="不支持的文件格式"):
            processor.load('/path/to/file.xml')


class TestDataCleaning:
    """数据清洗测试"""

    def test_clean_removes_nulls(self, sample_csv_path):
        """测试清洗移除空值"""
        processor = DataProcessor()
        processor.load(sample_csv_path)
        initial_rows = len(processor.data)

        # 模拟添加一条空值记录
        processor.data = pd.concat([
            processor.data,
            pd.DataFrame([{'patient_id': None, 'in_time': None, 'out_time': None}])
        ], ignore_index=True)

        rows_before_clean = len(processor.data)
        cleaned = processor.clean()
        assert len(cleaned) < rows_before_clean

    def test_clean_converts_datetime(self, sample_csv_path):
        """测试清洗转换时间类型"""
        processor = DataProcessor()
        processor.load(sample_csv_path)
        df = processor.clean()

        assert pd.api.types.is_datetime64_any_dtype(df['in_time'])
        assert pd.api.types.is_datetime64_any_dtype(df['out_time'])

    def test_clean_filters_future_dates(self, messy_dataframe):
        """测试清洗过滤未来日期"""
        processor = DataProcessor()
        processor.data = messy_dataframe.copy()
        processor._auto_map_fields()

        # 添加未来日期记录
        future = datetime.now() + timedelta(days=30)
        processor.data = pd.concat([
            processor.data,
            pd.DataFrame([{
                'patient_id': 'P999',
                'in_time': datetime(2024, 6, 1),
                'out_time': future
            }])
        ], ignore_index=True)

        cleaned = processor.clean()
        # 未来日期的记录应该被过滤
        assert not (cleaned['out_time'] > datetime.now() + timedelta(days=1)).any()

    def test_clean_filters_time_anomalies(self, messy_dataframe):
        """测试清洗过滤时间矛盾记录"""
        processor = DataProcessor()
        processor.data = messy_dataframe.copy()
        processor._auto_map_fields()
        cleaned = processor.clean()

        # 入科时间应早于出科时间
        assert (cleaned['in_time'] <= cleaned['out_time']).all()


class TestDataValidation:
    """数据验证测试"""

    def test_validate_success(self, sample_csv_path):
        """测试验证通过"""
        processor = DataProcessor()
        processor.load(sample_csv_path)
        processor.clean()
        is_valid, errors = processor.validate()

        assert is_valid is True
        assert len(errors) == 0

    def test_validate_missing_fields(self):
        """测试缺少必需字段"""
        processor = DataProcessor()
        processor.data = pd.DataFrame({
            'patient_id': ['P001'],
            'in_time': [datetime(2024, 1, 1)],
            # 缺少 out_time
        })
        # _auto_map_fields()会在缺少字段时抛出异常
        with pytest.raises(DataFormatError, match="缺少必需字段"):
            processor._auto_map_fields()

    def test_validate_time_anomalies(self):
        """测试时间矛盾检测"""
        # 创建数据包含时间矛盾（入科时间晚于出科时间）
        records = [
            {'patient_id': 'P001', 'in_time': datetime(2024, 1, 1), 'out_time': datetime(2024, 1, 8), 'department': 'ICU-A'},
            {'patient_id': 'P002', 'in_time': datetime(2024, 1, 5), 'out_time': datetime(2024, 1, 2), 'department': 'ICU-A'},  # 时间矛盾
        ]
        processor = DataProcessor()
        processor.data = pd.DataFrame(records)
        processor._auto_map_fields()
        # 注意：不调用clean()，直接验证
        is_valid, errors = processor.validate()

        # 应检测到时间矛盾
        assert is_valid is False
        assert any('入科时间晚于出科时间' in e for e in errors)


class TestDataDerivedFields:
    """衍生字段测试"""

    def test_add_derived_fields(self, sample_csv_path):
        """测试添加衍生字段"""
        processor = DataProcessor()
        processor.load(sample_csv_path)
        processor.clean()
        df = processor.add_derived_fields()

        assert 'length_of_stay' in df.columns
        assert 'length_of_stay_hours' in df.columns
        assert 'in_month' in df.columns
        assert 'in_year' in df.columns
        assert 'is_long_stay' in df.columns

        # length_of_stay 应该大于0
        assert (df['length_of_stay'] > 0).all()

    def test_derived_los_calculation(self, sample_csv_path):
        """测试住院时长计算"""
        processor = DataProcessor()
        processor.load(sample_csv_path)
        processor.clean()
        df = processor.add_derived_fields()

        # 验证计算正确性（允许浮点误差）
        for _, row in df.iterrows():
            expected_los_days = (row['out_time'] - row['in_time']).total_seconds() / 86400
            assert abs(row['length_of_stay'] - expected_los_days) < 0.01


class TestLoadIcuDataFunction:
    """load_icu_data 便捷函数测试"""

    def test_load_icu_data_csv(self, sample_csv_path):
        """测试便捷函数加载CSV"""
        df = load_icu_data(sample_csv_path)
        assert isinstance(df, pd.DataFrame)
        assert len(df) > 0
        assert 'length_of_stay' in df.columns

    def test_load_icu_data_validation_error(self, messy_dataframe, tmp_path):
        """测试数据验证失败"""
        # 创建含异常数据的临时文件 - 添加重复ID触发验证失败
        messy_file = tmp_path / "messy.csv"
        # 添加重复ID记录（不被clean()移除，但会被validate()检测到）
        messy_data = pd.concat([
            messy_dataframe,
            pd.DataFrame([{
                'patient_id': 'P001',  # 重复ID，与第一条相同
                'in_time': datetime(2024, 2, 1),
                'out_time': datetime(2024, 2, 5),
                'department': 'ICU-A'
            }])
        ], ignore_index=True)
        messy_data.to_csv(messy_file, index=False)

        with pytest.raises(DataValidationError, match="数据验证失败"):
            load_icu_data(str(messy_file))


class TestGetStats:
    """加载统计测试"""

    def test_get_stats_after_load(self, sample_csv_path):
        """测试加载后获取统计信息"""
        processor = DataProcessor()
        processor.load(sample_csv_path)
        processor.clean()
        processor.validate()  # validate() populates valid_rows

        stats = processor.get_stats()

        assert 'format' in stats
        assert 'rows' in stats
        assert 'valid_rows' in stats
        assert 'date_range' in stats

    def test_get_data_returns_dataframe(self, sample_csv_path):
        """测试获取数据返回DataFrame"""
        processor = DataProcessor()
        processor.load(sample_csv_path)
        processor.clean()

        df = processor.get_data()
        assert isinstance(df, pd.DataFrame)
        assert len(df) > 0
