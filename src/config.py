"""
ICU床位需求约束反演优化器 - 配置管理模块

支持 YAML/JSON 配置文件加载，提供参数化配置管理。

功能：
- 默认参数配置（DEFAULT_CONFIG）
- YAML 配置文件加载
- JSON 配置文件加载
- 配置验证和错误提示
- 配置与命令行参数的合并

用法：
    from config import ConfigManager, load_config

    # 加载配置
    config = load_config('config/default.yaml')

    # 使用配置
    print(config.solver.timeout_seconds)
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Any, Optional, List, Union
from enum import Enum

from .error_handler import ConfigurationError

# 尝试导入 YAML（可选依赖）
try:
    import yaml

    HAS_YAML = True
except ImportError:
    HAS_YAML = False


class ConfigFormat(Enum):
    """配置文件格式枚举"""

    YAML = "yaml"
    JSON = "json"
    AUTO = "auto"


@dataclass
class SolverConfig:
    """求解器配置"""

    # 超时时间（秒）
    timeout_seconds: int = 60

    # 床位搜索范围
    beds_range_min: int = 5
    beds_range_max: int = 200

    # 启用 PuLP 备用求解器
    enable_pulp_fallback: bool = True

    # 求解模式（standard/sensitivity/pareto）
    default_mode: str = "standard"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timeout_seconds": self.timeout_seconds,
            "beds_range_min": self.beds_range_min,
            "beds_range_max": self.beds_range_max,
            "enable_pulp_fallback": self.enable_pulp_fallback,
            "default_mode": self.default_mode,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SolverConfig":
        return cls(
            timeout_seconds=data.get("timeout_seconds", 60),
            beds_range_min=data.get("beds_range_min", 5),
            beds_range_max=data.get("beds_range_max", 200),
            enable_pulp_fallback=data.get("enable_pulp_fallback", True),
            default_mode=data.get("default_mode", "standard"),
        )


@dataclass
class OutputConfig:
    """输出配置"""

    # 默认输出格式（html/csv/both）
    default_format: str = "html"

    # 默认输出目录
    default_dir: str = "output"

    # 是否包含时间戳
    include_timestamp: bool = True

    # HTML 报告配置
    html: Dict[str, Any] = field(
        default_factory=lambda: {
            "template": "templates/report.html",
            "title": "ICU床位需求约束反演分析报告",
        }
    )

    # CSV 导出配置
    csv: Dict[str, Any] = field(
        default_factory=lambda: {
            "encoding": "utf-8-sig",
            "delimiter": ",",
        }
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "default_format": self.default_format,
            "default_dir": self.default_dir,
            "include_timestamp": self.include_timestamp,
            "html": self.html,
            "csv": self.csv,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "OutputConfig":
        return cls(
            default_format=data.get("default_format", "html"),
            default_dir=data.get("default_dir", "output"),
            include_timestamp=data.get("include_timestamp", True),
            html=data.get("html", cls().html),
            csv=data.get("csv", cls().csv),
        )


@dataclass
class DataConfig:
    """数据源配置"""

    # 默认数据文件
    default_data_file: str = "data/icu_admissions_2024.csv"

    # 支持的格式
    supported_formats: List[str] = field(
        default_factory=lambda: ["csv", "xlsx", "json"]
    )

    # 数据清洗配置
    cleaning: Dict[str, Any] = field(
        default_factory=lambda: {
            "remove_duplicates": True,
            "fill_missing_dates": False,
            "max_los_days": 365,
        }
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "default_data_file": self.default_data_file,
            "supported_formats": self.supported_formats,
            "cleaning": self.cleaning,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DataConfig":
        return cls(
            default_data_file=data.get(
                "default_data_file", "data/icu_admissions_2024.csv"
            ),
            supported_formats=data.get("supported_formats", ["csv", "xlsx", "json"]),
            cleaning=data.get("cleaning", cls().cleaning),
        )


@dataclass
class VisualizationConfig:
    """可视化配置"""

    # 图表类型（echarts/matplotlib）
    chart_library: str = "echarts"

    # ECharts 配置
    echarts: Dict[str, Any] = field(
        default_factory=lambda: {
            "theme": "default",
            "width": 800,
            "height": 600,
            "animation": True,
        }
    )

    # 调色板
    color_palette: List[str] = field(
        default_factory=lambda: [
            "#5470c6",
            "#91cc75",
            "#fac858",
            "#ee6666",
            "#73c0de",
            "#3ba272",
            "#fc8452",
            "#9a60b4",
            "#ea7ccc",
        ]
    )

    # 灵敏度分析图表配置
    sensitivity: Dict[str, Any] = field(
        default_factory=lambda: {
            "bed_step": 5,
            "los_step": 0.5,
            "bed_range": [10, 200],
            "los_range": [3, 15],
        }
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chart_library": self.chart_library,
            "echarts": self.echarts,
            "color_palette": self.color_palette,
            "sensitivity": self.sensitivity,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VisualizationConfig":
        return cls(
            chart_library=data.get("chart_library", "echarts"),
            echarts=data.get("echarts", cls().echarts),
            color_palette=data.get("color_palette", cls().color_palette),
            sensitivity=data.get("sensitivity", cls().sensitivity),
        )


@dataclass
class LoggingConfig:
    """日志配置"""

    # 日志级别（DEBUG/INFO/WARNING/ERROR/CRITICAL）
    level: str = "INFO"

    # 日志目录
    dir: str = "logs"

    # 是否输出到控制台
    console: bool = True

    # 是否输出到文件
    file: bool = True

    # 保留的日志文件数量
    max_files: int = 5

    def to_dict(self) -> Dict[str, Any]:
        return {
            "level": self.level,
            "dir": self.dir,
            "console": self.console,
            "file": self.file,
            "max_files": self.max_files,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LoggingConfig":
        return cls(
            level=data.get("level", "INFO"),
            dir=data.get("dir", "logs"),
            console=data.get("console", True),
            file=data.get("file", True),
            max_files=data.get("max_files", 5),
        )


# 全局默认配置
DEFAULT_CONFIG: Dict[str, Any] = {
    "solver": {
        "timeout_seconds": 60,
        "beds_range_min": 5,
        "beds_range_max": 200,
        "enable_pulp_fallback": True,
        "default_mode": "standard",
    },
    "output": {
        "default_format": "html",
        "default_dir": "output",
        "include_timestamp": True,
    },
    "data": {
        "default_data_file": "data/icu_admissions_2024.csv",
        "supported_formats": ["csv", "xlsx", "json"],
    },
    "visualization": {
        "chart_library": "echarts",
        "color_palette": [
            "#5470c6",
            "#91cc75",
            "#fac858",
            "#ee6666",
            "#73c0de",
            "#3ba272",
            "#fc8452",
            "#9a60b4",
            "#ea7ccc",
        ],
    },
    "logging": {
        "level": "INFO",
        "dir": "logs",
        "console": True,
        "file": True,
        "max_files": 5,
    },
}


class ConfigManager:
    """
    配置管理器

    管理和加载配置文件，支持 YAML/JSON 格式。
    """

    def __init__(self, config_data: Optional[Dict[str, Any]] = None):
        """
        初始化配置管理器

        Args:
            config_data: 配置字典（可选）
        """
        self._config: Dict[str, Any] = {}

        # 加载默认配置
        if config_data is None:
            config_data = DEFAULT_CONFIG.copy()

        self._load_config(config_data)

    def _load_config(self, config_data: Dict[str, Any]) -> None:
        """加载配置数据"""
        # 求解器配置
        self.solver = SolverConfig.from_dict(
            config_data.get("solver", DEFAULT_CONFIG["solver"])
        )

        # 输出配置
        self.output = OutputConfig.from_dict(
            config_data.get("output", DEFAULT_CONFIG["output"])
        )

        # 数据配置
        self.data = DataConfig.from_dict(
            config_data.get("data", DEFAULT_CONFIG["data"])
        )

        # 可视化配置
        self.visualization = VisualizationConfig.from_dict(
            config_data.get("visualization", DEFAULT_CONFIG["visualization"])
        )

        # 日志配置
        self.logging = LoggingConfig.from_dict(
            config_data.get("logging", DEFAULT_CONFIG["logging"])
        )

        # 原始配置（用于访问非标准字段）
        self._raw = config_data

    @classmethod
    def from_yaml(cls, file_path: Union[str, Path]) -> "ConfigManager":
        """
        从 YAML 文件加载配置

        Args:
            file_path: YAML 配置文件路径

        Returns:
            ConfigManager 实例

        Raises:
            ConfigurationError: 当 YAML 加载失败时
        """
        if not HAS_YAML:
            raise ConfigurationError(
                "YAML 支持未安装，请安装 pyyaml: pip install pyyaml"
            )

        path = Path(file_path)
        if not path.exists():
            raise ConfigurationError(f"配置文件不存在: {file_path}")

        try:
            with open(path, "r", encoding="utf-8") as f:
                config_data = yaml.safe_load(f)

            if config_data is None:
                config_data = {}

            return cls(config_data)

        except yaml.YAMLError as e:
            raise ConfigurationError(f"YAML 解析错误: {e}")
        except Exception as e:
            raise ConfigurationError(f"加载配置文件失败: {e}")

    @classmethod
    def from_json(cls, file_path: Union[str, Path]) -> "ConfigManager":
        """
        从 JSON 文件加载配置

        Args:
            file_path: JSON 配置文件路径

        Returns:
            ConfigManager 实例

        Raises:
            ConfigurationError: 当 JSON 加载失败时
        """
        path = Path(file_path)
        if not path.exists():
            raise ConfigurationError(f"配置文件不存在: {file_path}")

        try:
            with open(path, "r", encoding="utf-8") as f:
                config_data = json.load(f)

            return cls(config_data)

        except json.JSONDecodeError as e:
            raise ConfigurationError(f"JSON 解析错误: {e}")
        except Exception as e:
            raise ConfigurationError(f"加载配置文件失败: {e}")

    @classmethod
    def from_file(cls, file_path: Union[str, Path]) -> "ConfigManager":
        """
        自动识别格式加载配置文件

        Args:
            file_path: 配置文件路径（支持 .yaml, .yml, .json）

        Returns:
            ConfigManager 实例
        """
        path = Path(file_path)
        suffix = path.suffix.lower()

        if suffix in [".yaml", ".yml"]:
            return cls.from_yaml(path)
        elif suffix == ".json":
            return cls.from_json(path)
        else:
            # 尝试根据内容自动识别
            try:
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read().strip()

                if content.startswith("{"):
                    return cls.from_json(path)
                else:
                    return cls.from_yaml(path)
            except Exception:
                raise ConfigurationError(f"无法识别的配置文件格式: {suffix}")

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值

        Args:
            key: 配置键（支持点号分隔，如 'solver.timeout_seconds'）
            default: 默认值

        Returns:
            配置值
        """
        keys = key.split(".")
        value = self._raw

        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default

            if value is None:
                return default

        return value

    def validate(self) -> List[str]:
        """
        验证配置有效性

        Returns:
            警告信息列表（空列表表示验证通过）
        """
        warnings = []

        # 验证求解器配置
        if self.solver.timeout_seconds <= 0:
            warnings.append(
                f"求解器超时时间应大于0，当前值: {self.solver.timeout_seconds}"
            )

        if self.solver.beds_range_min >= self.solver.beds_range_max:
            warnings.append(
                f"床位搜索范围最小值应小于最大值: "
                f"[{self.solver.beds_range_min}, {self.solver.beds_range_max}]"
            )

        if self.solver.timeout_seconds > 300:
            warnings.append(
                f"求解器超时时间过长 ({self.solver.timeout_seconds}秒)，"
                f"可能影响用户体验"
            )

        # 验证输出配置
        if self.output.default_format not in ["html", "csv", "both"]:
            warnings.append(f"不支持的输出格式: {self.output.default_format}")

        # 验证可视化配置
        if self.visualization.chart_library not in ["echarts", "matplotlib"]:
            warnings.append(f"不支持的图表库: {self.visualization.chart_library}")

        # 验证日志配置
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if self.logging.level not in valid_levels:
            warnings.append(
                f"不支持的日志级别: {self.logging.level}，"
                f"可选值: {', '.join(valid_levels)}"
            )

        return warnings

    def to_dict(self) -> Dict[str, Any]:
        """导出配置为字典"""
        return {
            "solver": self.solver.to_dict(),
            "output": self.output.to_dict(),
            "data": self.data.to_dict(),
            "visualization": self.visualization.to_dict(),
            "logging": self.logging.to_dict(),
        }

    def save_yaml(self, file_path: Union[str, Path]) -> None:
        """
        保存配置为 YAML 文件

        Args:
            file_path: 输出文件路径
        """
        if not HAS_YAML:
            raise ConfigurationError("YAML 支持未安装")

        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(self.to_dict(), f, allow_unicode=True, default_flow_style=False)

    def save_json(self, file_path: Union[str, Path]) -> None:
        """
        保存配置为 JSON 文件

        Args:
            file_path: 输出文件路径
        """
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)


def load_config(
    config_file: Optional[str] = None,
    default_if_missing: bool = True,
) -> ConfigManager:
    """
    加载配置的便捷函数

    Args:
        config_file: 配置文件路径（可选）
        default_if_missing: 当配置文件不存在时是否使用默认配置

    Returns:
        ConfigManager 实例
    """
    if config_file is None:
        # 尝试自动查找配置文件
        possible_paths = [
            "config/default.yaml",
            "config/default.json",
            "config.yaml",
            "config.json",
        ]

        for path in possible_paths:
            if Path(path).exists():
                config_file = path
                break

    if config_file is None:
        if default_if_missing:
            return ConfigManager()
        else:
            from .error_handler import ConfigurationError

            raise ConfigurationError("未找到配置文件")

    try:
        return ConfigManager.from_file(config_file)
    except Exception:
        if default_if_missing:
            return ConfigManager()
        raise


def merge_args_with_config(
    config: ConfigManager,
    args: Dict[str, Any],
) -> Dict[str, Any]:
    """
    将命令行参数与配置合并（命令行参数优先）

    Args:
        config: ConfigManager 实例
        args: 命令行参数字典

    Returns:
        合并后的参数字典
    """
    merged = {}

    # 从配置获取默认值
    merged["beds"] = config.solver.beds_range_min
    merged["timeout"] = config.solver.timeout_seconds
    merged["beds_range"] = [config.solver.beds_range_min, config.solver.beds_range_max]
    merged["format"] = config.output.default_format
    merged["output"] = config.output.default_dir
    merged["solve_mode"] = config.solver.default_mode
    merged["no_pulp_fallback"] = not config.solver.enable_pulp_fallback

    # 命令行参数覆盖
    for key, value in args.items():
        if value is not None:
            merged[key] = value

    return merged
