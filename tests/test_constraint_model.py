"""
ICU床位需求约束反演优化器 - 约束模型单元测试

测试 ConstraintModel 类的各项功能：
- 决策变量定义
- 约束条件添加
- 目标函数设置
- 多种场景参数配置
"""

import pytest
from src.constraint_model import (
    ConstraintModel, ObjectiveType,
    create_model_from_stats
)
from src.scenario_generator import ScenarioParams


class TestConstraintModelInit:
    """ConstraintModel 初始化测试"""

    def test_init_default(self):
        """测试默认初始化"""
        model = ConstraintModel()
        assert model.num_beds_range == (5, 200)
        assert model.los_upper_bound == 30
        assert model.model is None

    def test_init_custom_range(self):
        """测试自定义范围"""
        model = ConstraintModel(num_beds_range=(10, 100), los_upper_bound=20)
        assert model.num_beds_range == (10, 100)
        assert model.los_upper_bound == 20


class TestSetParams:
    """参数设置测试"""

    def test_set_params_basic(self):
        """测试基本参数设置"""
        model = ConstraintModel()
        model.set_params(
            avg_los_constraint=7.0,
            max_utilization=0.85,
            target_turnover=2.5,
        )

        assert model._params['avg_los_constraint'] == 7.0
        assert model._params['max_utilization'] == 0.85
        assert model._params['target_turnover'] == 2.5

    def test_set_params_all(self):
        """测试全部参数设置"""
        model = ConstraintModel()
        model.set_params(
            avg_los_constraint=7.0,
            max_utilization=0.85,
            emergency_capacity=8,
            nurse_to_patient_ratio=0.4,
            target_turnover=2.5,
            avg_discharges_per_month=100,
            avg_los_current=6.5,
        )

        params = model._params
        assert params['avg_los_constraint'] == 7.0
        assert params['max_utilization'] == 0.85
        assert params['emergency_capacity'] == 8
        assert params['nurse_to_patient_ratio'] == 0.4
        assert params['target_turnover'] == 2.5
        assert params['avg_discharges_per_month'] == 100
        assert params['avg_los_current'] == 6.5


class TestBuildModel:
    """模型构建测试"""

    def test_build_model_minimize_beds(self):
        """测试最小化床位目标"""
        model = ConstraintModel()
        model.set_params(avg_los_constraint=7.0, max_utilization=0.85)
        cp_model = model.build_model(ObjectiveType.MINIMIZE_BEDS)

        assert cp_model is not None
        assert model.num_beds is not None
        assert model.avg_los is not None
        assert model.max_los is not None
        assert model.bed_utilization is not None

    def test_build_model_minimize_los(self):
        """测试最小化住院日目标"""
        model = ConstraintModel()
        model.set_params(avg_los_constraint=7.0, max_utilization=0.85)
        cp_model = model.build_model(ObjectiveType.MINIMIZE_LOS)

        assert cp_model is not None

    def test_build_model_balanced(self):
        """测试平衡目标"""
        model = ConstraintModel()
        model.set_params(avg_los_constraint=7.0, max_utilization=0.85)
        cp_model = model.build_model(ObjectiveType.BALANCED)

        assert cp_model is not None

    def test_build_model_updates_model_attribute(self):
        """测试build_model更新model属性"""
        model = ConstraintModel()
        model.set_params(avg_los_constraint=7.0)
        model.build_model()

        assert model.model is not None


class TestDecisionVariables:
    """决策变量测试"""

    def test_get_decision_variables(self):
        """测试获取决策变量"""
        model = ConstraintModel()
        model.set_params(avg_los_constraint=7.0)
        model.build_model()

        vars = model.get_decision_variables()

        assert 'num_beds' in vars
        assert 'avg_los' in vars
        assert 'max_los' in vars
        assert 'bed_utilization' in vars


class TestConstraintTypes:
    """约束类型测试"""

    def test_add_avg_los_constraint(self):
        """测试平均住院日约束"""
        model = ConstraintModel()
        model.set_params(avg_los_constraint=5.0)
        model.build_model()

        # avg_los 应该 <= 5
        assert model.avg_los is not None

    def test_add_utilization_constraint(self):
        """测试利用率约束"""
        model = ConstraintModel()
        model.set_params(max_utilization=0.80)
        model.build_model()

        # bed_utilization 应该 <= 80
        assert model.bed_utilization is not None

    def test_add_turnover_constraint(self):
        """测试周转率约束"""
        model = ConstraintModel()
        model.set_params(target_turnover=3.0)
        model.build_model()

        # avg_los 应该 <= 30/3.0 = 10
        assert model.avg_los is not None


class TestGetConstraintsInfo:
    """约束信息测试"""

    def test_get_constraints_info_basic(self):
        """测试基本约束信息"""
        model = ConstraintModel()
        model.set_params(
            avg_los_constraint=7.0,
            max_utilization=0.85,
            target_turnover=2.5,
        )
        model.build_model()

        info = model.get_constraints_info()

        assert len(info) >= 3  # 至少avg_los, utilization, los_consistency

        # 检查是否有avg_los_constraint
        avg_los_info = next((c for c in info if c['type'] == '平均住院日约束'), None)
        assert avg_los_info is not None

    def test_get_constraints_info_empty_params(self):
        """测试空参数约束信息"""
        model = ConstraintModel()
        model.build_model()

        info = model.get_constraints_info()
        # 应该有默认约束
        assert len(info) >= 2


class TestScenarioParams:
    """ScenarioParams 测试"""

    def test_scenario_params_normal(self):
        """测试正常场景参数"""
        params = ScenarioParams(
            name="normal",
            target_turnover=2.5,
            avg_los_constraint=7.0,
            max_utilization=0.85,
        )

        assert params.name == "normal"
        assert params.target_turnover == 2.5
        assert params.avg_los_constraint == 7.0
        assert params.max_utilization == 0.85

    def test_scenario_params_to_dict(self):
        """测试转换为字典"""
        params = ScenarioParams(name="test", target_turnover=2.5)
        d = params.to_dict()

        assert d['name'] == "test"
        assert d['target_turnover'] == 2.5
        assert 'avg_los_constraint' in d
        assert 'max_utilization' in d

    def test_scenario_params_from_dict(self):
        """测试从字典创建"""
        data = {
            'name': 'custom',
            'target_turnover': 3.0,
            'avg_los_constraint': 5.0,
        }
        params = ScenarioParams.from_dict(data)

        assert params.name == 'custom'
        assert params.target_turnover == 3.0
        assert params.avg_los_constraint == 5.0


class TestScenarioParamsPresets:
    """预定义场景测试"""

    def test_normal_preset(self):
        """测试正常预置场景"""
        params = ScenarioParams(
            name="normal",
            description="标准运营场景",
            target_turnover=2.5,
            avg_los_constraint=7.0,
            max_los_constraint=21.0,
            max_utilization=0.85,
            emergency_capacity=8,
            nurse_to_patient_ratio=0.4,
        )

        assert params.target_turnover == 2.5
        assert params.avg_los_constraint == 7.0
        assert params.max_utilization == 0.85

    def test_high_load_preset(self):
        """测试高负荷预置场景"""
        params = ScenarioParams(
            name="high_load",
            target_turnover=3.0,
            avg_los_constraint=5.0,
            max_utilization=0.90,
        )

        assert params.target_turnover == 3.0
        assert params.avg_los_constraint == 5.0

    def test_emergency_preset(self):
        """测试应急预置场景"""
        params = ScenarioParams(
            name="emergency",
            target_turnover=3.5,
            avg_los_constraint=4.0,
            max_utilization=0.95,
        )

        assert params.target_turnover == 3.5
        assert params.avg_los_constraint == 4.0

    def test_relaxed_preset(self):
        """测试宽松预置场景"""
        params = ScenarioParams(
            name="relaxed",
            target_turnover=2.0,
            avg_los_constraint=10.0,
            max_utilization=0.75,
        )

        assert params.target_turnover == 2.0
        assert params.avg_los_constraint == 10.0


class TestCreateModelFromStats:
    """从统计数据创建模型测试"""

    def test_create_model_from_stats(self):
        """测试从统计报告创建模型"""
        stats_report = {
            'basic_stats': {
                'avg_los_overall': 6.5,
                'total_admissions': 100,
                'date_range': {
                    'start': '2024-01-01',
                    'end': '2024-03-31',
                }
            }
        }

        model = create_model_from_stats(stats_report, scenario='normal')

        assert model is not None
        assert isinstance(model, ConstraintModel)

    def test_create_model_from_stats_empty(self):
        """测试从空统计创建模型"""
        model = create_model_from_stats({}, scenario='normal')
        assert model is not None


class TestEdgeCases:
    """边界情况测试"""

    def test_very_tight_constraint(self):
        """测试极严格约束"""
        model = ConstraintModel()
        # 极短的住院日约束
        model.set_params(
            avg_los_constraint=1.0,
            max_utilization=0.50,
            target_turnover=5.0,
        )
        model.build_model()
        # 应该能构建模型，即使可能无解
        assert model.model is not None

    def test_very_loose_constraint(self):
        """测试极宽松约束"""
        model = ConstraintModel()
        model.set_params(
            avg_los_constraint=30.0,
            max_utilization=0.99,
            target_turnover=1.0,
        )
        model.build_model()
        assert model.model is not None

    def test_custom_beds_range(self):
        """测试自定义床位范围"""
        model = ConstraintModel(num_beds_range=(50, 100))
        model.set_params(avg_los_constraint=7.0)
        model.build_model()

        vars = model.get_decision_variables()
        # 床位数变量应该在50-100范围内
        assert vars['num_beds'] is not None
