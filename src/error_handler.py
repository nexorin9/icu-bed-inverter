"""
ICU床位需求约束反演优化器 - 错误处理与日志模块

提供统一的错误处理、日志记录和全局异常处理装饰器。
"""

import logging
import functools
import sys
from pathlib import Path
from typing import Callable, Any, Optional, TypeVar, Union
from datetime import datetime

# 重新导出 data_loader 中的异常（保持向后兼容）
from .data_loader import DataFormatError, DataValidationError


class SolveError(Exception):
    """求解器错误异常

    当 OR-Tools 或 PuLP 求解过程发生错误时抛出。
    """

    pass


class ValidationError(Exception):
    """数据验证错误异常

    当输入数据或参数未通过验证时抛出。
    """

    pass


class ConfigurationError(Exception):
    """配置错误异常

    当配置文件或参数设置不正确时抛出。
    """

    pass


class TimeoutError(Exception):
    """求解超时异常

    当求解器超过指定时间限制时抛出。
    """

    pass


class InsufficientDataError(Exception):
    """数据不足异常

    当输入数据量不足以进行有效分析时抛出。
    """

    pass


# 日志级别枚举
class LogLevel:
    """日志级别常量"""

    DEBUG = logging.DEBUG
    INFO = logging.INFO
    WARNING = logging.WARNING
    ERROR = logging.ERROR
    CRITICAL = logging.CRITICAL


# 默认日志格式
DEFAULT_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
DEFAULT_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


class ICUErrorHandler:
    """
    ICU床位优化器错误处理器

    提供统一的日志记录、错误处理和异常转换功能。
    """

    _instance: Optional["ICUErrorHandler"] = None
    _initialized: bool = False

    def __new__(cls, *args, **kwargs):
        """单例模式，确保全局只有一个错误处理器实例"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(
        self,
        log_dir: Optional[Union[str, Path]] = None,
        log_level: int = logging.INFO,
        log_to_console: bool = True,
        log_to_file: bool = True,
        max_log_files: int = 5,
    ):
        """
        初始化错误处理器

        Args:
            log_dir: 日志目录路径，默认为项目根目录下的 logs/
            log_level: 日志级别，默认为 INFO
            log_to_console: 是否输出到控制台，默认为 True
            log_to_file: 是否输出到文件，默认为 True
            max_log_files: 保留的日志文件数量，默认为 5
        """
        if ICUErrorHandler._initialized:
            return

        self.log_level = log_level
        self.log_to_console = log_to_console
        self.log_to_file = log_to_file
        self.max_log_files = max_log_files

        # 设置日志目录
        if log_dir is None:
            # 默认为项目根目录下的 logs/
            project_root = Path(__file__).parent.parent
            self.log_dir = project_root / "logs"
        else:
            self.log_dir = Path(log_dir)

        # 创建日志目录
        self.log_dir.mkdir(parents=True, exist_ok=True)

        # 初始化日志记录器
        self._setup_logger()

        # 错误统计
        self._error_count = 0
        self._warning_count = 0
        self._last_error_time: Optional[datetime] = None

        ICUErrorHandler._initialized = True

    def _setup_logger(self) -> None:
        """配置日志记录器"""
        self.logger = logging.getLogger("icu_bed_inverter")
        self.logger.setLevel(self.log_level)
        self.logger.handlers = []  # 清除现有处理器

        # 日志格式
        formatter = logging.Formatter(DEFAULT_FORMAT, DEFAULT_DATE_FORMAT)

        # 控制台处理器
        if self.log_to_console:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(self.log_level)
            console_handler.setFormatter(formatter)
            self.logger.addHandler(console_handler)

        # 文件处理器
        if self.log_to_file:
            self._setup_file_handler(formatter)

    def _setup_file_handler(self, formatter: logging.Formatter) -> None:
        """配置文件日志处理器，支持日志轮转"""
        # 生成日志文件名（按日期）
        log_filename = f"icu_bed_inverter_{datetime.now().strftime('%Y%m%d')}.log"
        log_filepath = self.log_dir / log_filename

        # 文件处理器
        file_handler = logging.FileHandler(log_filepath, encoding="utf-8")
        file_handler.setLevel(self.log_level)
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)

        # 清理旧日志文件
        self._cleanup_old_logs()

    def _cleanup_old_logs(self) -> None:
        """清理过期的日志文件"""
        if self.max_log_files <= 0:
            return

        log_files = sorted(
            self.log_dir.glob("icu_bed_inverter_*.log"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )

        # 删除多余的日志文件
        for old_log in log_files[self.max_log_files :]:
            try:
                old_log.unlink()
            except OSError:
                pass

    def debug(self, message: str, *args, **kwargs) -> None:
        """记录调试信息"""
        self.logger.debug(message, *args, **kwargs)

    def info(self, message: str, *args, **kwargs) -> None:
        """记录一般信息"""
        self.logger.info(message, *args, **kwargs)

    def warning(self, message: str, *args, **kwargs) -> None:
        """记录警告信息"""
        self._warning_count += 1
        self.logger.warning(message, *args, **kwargs)

    def error(self, message: str, *args, exc_info: bool = False, **kwargs) -> None:
        """记录错误信息"""
        self._error_count += 1
        self._last_error_time = datetime.now()
        if exc_info:
            self.logger.error(message, *args, exc_info=True, **kwargs)
        else:
            self.logger.error(message, *args, **kwargs)

    def critical(self, message: str, *args, exc_info: bool = False, **kwargs) -> None:
        """记录严重错误信息"""
        self._error_count += 1
        self._last_error_time = datetime.now()
        if exc_info:
            self.logger.critical(message, *args, exc_info=True, **kwargs)
        else:
            self.logger.critical(message, *args, **kwargs)

    def exception(self, message: str, *args, **kwargs) -> None:
        """记录异常信息（自动包含堆栈跟踪）"""
        self._error_count += 1
        self._last_error_time = datetime.now()
        self.logger.exception(message, *args, **kwargs)

    def log_solve_error(self, error: Exception, context: str = "") -> None:
        """
        记录求解器错误

        Args:
            error: 异常对象
            context: 错误上下文描述
        """
        msg = f"求解器错误{': ' + context if context else ''}"
        self.exception(f"{msg}，错误类型: {type(error).__name__}，消息: {str(error)}")

    def log_data_error(self, error: Exception, file_path: str = "") -> None:
        """
        记录数据加载错误

        Args:
            error: 异常对象
            file_path: 数据文件路径
        """
        msg = f"数据错误{': ' + file_path if file_path else ''}"
        self.exception(f"{msg}，错误类型: {type(error).__name__}，消息: {str(error)}")

    def log_validation_error(self, error: Exception, field: str = "") -> None:
        """
        记录验证错误

        Args:
            error: 异常对象
            field: 验证失败的字段名
        """
        msg = f"验证错误{': ' + field if field else ''}"
        self.exception(f"{msg}，错误类型: {type(error).__name__}，消息: {str(error)}")

    def get_error_stats(self) -> dict:
        """
        获取错误统计信息

        Returns:
            包含错误计数的字典
        """
        return {
            "total_errors": self._error_count,
            "total_warnings": self._warning_count,
            "last_error_time": (
                self._last_error_time.isoformat() if self._last_error_time else None
            ),
            "log_directory": str(self.log_dir),
        }

    def reset_stats(self) -> None:
        """重置错误统计"""
        self._error_count = 0
        self._warning_count = 0
        self._last_error_time = None


# 全局错误处理器实例
_default_handler: Optional[ICUErrorHandler] = None


def get_error_handler(
    log_dir: Optional[str] = None,
    log_level: int = logging.INFO,
) -> ICUErrorHandler:
    """
    获取全局错误处理器实例

    Args:
        log_dir: 日志目录
        log_level: 日志级别

    Returns:
        ICUErrorHandler 实例
    """
    global _default_handler
    if _default_handler is None:
        _default_handler = ICUErrorHandler(log_dir=log_dir, log_level=log_level)
    return _default_handler


# 类型变量，用于装饰器
F = TypeVar("F", bound=Callable[..., Any])


def handle_errors(
    default_return: Any = None,
    error_handler: Optional[ICUErrorHandler] = None,
    reraise: bool = False,
    context: str = "",
) -> Callable[[F], F]:
    """
    全局错误处理装饰器

    用法:
        @handle_errors(default_return=None, context="加载数据")
        def load_data(file_path: str):
            ...

    Args:
        default_return: 错误时返回的默认值
        error_handler: 指定的错误处理器，默认为全局处理器
        reraise: 是否在记录后重新抛出异常
        context: 错误上下文描述

    Returns:
        装饰器函数
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            handler = error_handler or get_error_handler()

            try:
                return func(*args, **kwargs)

            except DataFormatError as e:
                handler.log_data_error(e, context=context)
                if reraise:
                    raise
                return default_return

            except DataValidationError as e:
                handler.log_validation_error(e, context=context)
                if reraise:
                    raise
                return default_return

            except SolveError as e:
                handler.log_solve_error(e, context=context)
                if reraise:
                    raise
                return default_return

            except ValidationError as e:
                handler.log_validation_error(e, context=context)
                if reraise:
                    raise
                return default_return

            except (TimeoutError, TimeoutError) as _e:
                handler.error(f"操作超时{': ' + context if context else ''}")
                if reraise:
                    raise
                return default_return

            except InsufficientDataError as e:
                handler.warning(f"数据不足: {str(e)}")
                if reraise:
                    raise
                return default_return

            except Exception as e:
                handler.exception(
                    f"未预期的错误{': ' + context if context else ''}，"
                    f"类型: {type(e).__name__}，消息: {str(e)}"
                )
                if reraise:
                    raise
                return default_return

        return wrapper  # type: ignore

    return decorator


def handle_solve_errors(
    default_return: Any = None,
    error_handler: Optional[ICUErrorHandler] = None,
    reraise: bool = False,
) -> Callable[[F], F]:
    """
    求解器专用错误处理装饰器

    专门处理 OR-Tools 和 PuLP 相关错误。

    Args:
        default_return: 错误时返回的默认值
        error_handler: 指定的错误处理器
        reraise: 是否在记录后重新抛出异常

    Returns:
        装饰器函数
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            handler = error_handler or get_error_handler()

            try:
                return func(*args, **kwargs)

            except SolveError as e:
                handler.log_solve_error(e, context=func.__name__)
                if reraise:
                    raise
                return default_return

            except TimeoutError as e:
                handler.warning(f"求解超时: {str(e)}")
                if reraise:
                    raise
                return default_return

            except Exception as e:
                # 检查是否是 OR-Tools 相关异常
                error_type = type(e).__name__
                if "ortools" in str(e).lower() or "cp_model" in str(e).lower():
                    handler.log_solve_error(e, context=func.__name__)
                else:
                    handler.exception(f"求解过程异常: {error_type} - {str(e)}")

                if reraise:
                    raise
                return default_return

        return wrapper  # type: ignore

    return decorator


def log_entry_exit(func: F) -> F:
    """
    函数入口出口日志装饰器

    记录函数的输入参数和输出结果（用于调试）。

    用法:
        @log_entry_exit
        def my_function(arg1, arg2):
            ...
    """

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        handler = get_error_handler()

        # 记录入口
        func_name = func.__name__
        handler.debug(f"进入函数: {func_name}")
        handler.debug(f"  参数: args={args}, kwargs={kwargs}")

        try:
            result = func(*args, **kwargs)
            handler.debug(f"退出函数: {func_name}，返回值: {result}")
            return result

        except Exception as e:
            handler.debug(
                f"函数异常退出: {func_name}，异常: {type(e).__name__}: {str(e)}"
            )
            raise

    return wrapper  # type: ignore


def validate_range(
    value: float,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
    param_name: str = "参数",
) -> float:
    """
    验证数值是否在指定范围内

    Args:
        value: 要验证的值
        min_val: 最小值（含）
        max_val: 最大值（含）
        param_name: 参数名称（用于错误信息）

    Returns:
        验证通过的值

    Raises:
        ValidationError: 当值超出范围时
    """
    if min_val is not None and value < min_val:
        raise ValidationError(f"{param_name}值 {value} 小于最小值 {min_val}")

    if max_val is not None and value > max_val:
        raise ValidationError(f"{param_name}值 {value} 大于最大值 {max_val}")

    return value


def validate_not_none(value: Any, param_name: str = "参数") -> Any:
    """
    验证值不为 None

    Args:
        value: 要验证的值
        param_name: 参数名称（用于错误信息）

    Returns:
        验证通过的值

    Raises:
        ValidationError: 当值为 None 时
    """
    if value is None:
        raise ValidationError(f"{param_name}不能为 None")
    return value


def validate_positive(
    value: Union[int, float], param_name: str = "参数"
) -> Union[int, float]:
    """
    验证值为正数

    Args:
        value: 要验证的值
        param_name: 参数名称（用于错误信息）

    Returns:
        验证通过的值

    Raises:
        ValidationError: 当值不为正数时
    """
    if value <= 0:
        raise ValidationError(f"{param_name}值 {value} 必须为正数")
    return value


def validate_file_exists(file_path: Union[str, Path], param_name: str = "文件") -> Path:
    """
    验证文件存在

    Args:
        file_path: 文件路径
        param_name: 参数名称（用于错误信息）

    Returns:
        验证通过的 Path 对象

    Raises:
        DataFormatError: 当文件不存在时
    """
    path = Path(file_path)
    if not path.exists():
        raise DataFormatError(f"{param_name}不存在: {file_path}")
    return path


# 创建 logs 目录（供 .gitignore 识别）
def ensure_log_dir() -> Path:
    """确保日志目录存在"""
    project_root = Path(__file__).parent.parent
    log_dir = project_root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir
