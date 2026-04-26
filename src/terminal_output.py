"""
终端彩色输出模块
实现 ANSI 彩色输出、表格格式化、进度条、关键指标高亮等功能

支持中文本地化输出。
"""

import os
import sys
import shutil
from typing import List, Dict, Any, Optional

from termcolor import colored, cprint
from tabulate import tabulate

from .i18n import t


class TerminalOutput:
    """终端彩色输出管理器"""

    # ANSI 颜色代码
    COLORS = {
        "red": "red",
        "green": "green",
        "yellow": "yellow",
        "blue": "blue",
        "magenta": "magenta",
        "cyan": "cyan",
        "white": "white",
        "grey": "grey",
    }

    # 终端特性
    _terminal_width: Optional[int] = None
    _supports_color: Optional[bool] = None

    @classmethod
    def get_terminal_width(cls) -> int:
        """获取终端宽度，缓存结果"""
        if cls._terminal_width is None:
            try:
                size = shutil.get_terminal_size(fallback=(80, 24))
                cls._terminal_width = size.columns
            except (AttributeError, OSError):
                cls._terminal_width = 80
        return cls._terminal_width

    @classmethod
    def supports_color(cls) -> bool:
        """检测终端是否支持彩色输出"""
        if cls._supports_color is not None:
            return cls._supports_color

        # 检查环境变量
        if os.environ.get("NO_COLOR") is not None:
            cls._supports_color = False
            return cls._supports_color

        # 检查 Windows
        if sys.platform == "win32":
            cls._supports_color = os.environ.get("TERM") != "dumb"
            return cls._supports_color

        # 检查 TTY
        cls._supports_color = (
            sys.stdout.isatty() or os.environ.get("FORCE_COLOR") is not None
        )
        return cls._supports_color

    @classmethod
    def reset_cache(cls):
        """重置缓存（用于测试）"""
        cls._terminal_width = None
        cls._supports_color = None

    @staticmethod
    def color_text(text: str, color: str, attrs: Optional[List[str]] = None) -> str:
        """
        生成彩色文本

        Args:
            text: 要着色的文本
            color: 颜色名称 (red/green/yellow/blue/magenta/cyan/white/grey)
            attrs: 额外属性列表 (bold/dark/underline/blink/reverse/concealed)

        Returns:
            着色后的文本（如果终端不支持颜色则返回原文本）
        """
        if not TerminalOutput.supports_color():
            return text
        return colored(text, color, attrs=attrs)

    @classmethod
    def print_header(
        cls, text: str, color: str = "cyan", width: Optional[int] = None
    ) -> None:
        """
        打印标题行（全宽分隔线 + 居中标题）

        Args:
            text: 标题文本
            color: 颜色
            width: 指定宽度（默认使用终端宽度）
        """
        if width is None:
            width = cls.get_terminal_width()

        separator = "=" * width
        cls.cprint(separator, color)
        cls.cprint(text.center(width), color, attrs=["bold"])
        cls.cprint(separator, color)

    @classmethod
    def print_subheader(cls, text: str, color: str = "blue") -> None:
        """打印副标题"""
        cls.cprint(f"--- {text} ---", color, attrs=["bold"])

    @classmethod
    def cprint(
        cls,
        text: str,
        color: str = "white",
        attrs: Optional[List[str]] = None,
        on_color: Optional[str] = None,
        file=None,
    ) -> None:
        """
        彩色打印到终端

        Args:
            text: 要打印的文本
            color: 前景色
            attrs: 额外属性
            on_color: 背景色
            file: 输出文件（默认 sys.stdout）
        """
        if not cls.supports_color():
            print(text, file=file)
            return
        cprint(text, color, on_color=on_color, attrs=attrs, file=file)

    @classmethod
    def print_key_value(
        cls,
        key: str,
        value: str,
        key_color: str = "cyan",
        value_color: str = "white",
        indent: int = 0,
    ) -> None:
        """
        打印键值对（格式化对齐）

        Args:
            key: 键名
            value: 值
            key_color: 键的颜色
            value_color: 值的颜色
            indent: 缩进空格数
        """
        prefix = " " * indent
        key_str = cls.color_text(f"{prefix}{key}:", key_color, attrs=["bold"])
        value_str = cls.color_text(str(value), value_color)
        print(f"{key_str} {value_str}")

    @classmethod
    def print_metric(
        cls,
        label: str,
        value: str,
        unit: str = "",
        status: Optional[str] = None,
        indent: int = 0,
    ) -> None:
        """
        打印关键指标（带状态指示）

        Args:
            label: 指标名称
            value: 指标值
            unit: 单位
            status: 状态 (normal/warning/critical/success)
            indent: 缩进
        """
        prefix = " " * indent

        # 状态颜色映射
        status_colors = {
            "success": "green",
            "normal": "white",
            "warning": "yellow",
            "critical": "red",
        }

        # 确定颜色
        if status and status in status_colors:
            color = status_colors[status]
        else:
            color = "white"

        # 格式化输出
        value_str = cls.color_text(value, color, attrs=["bold"])
        unit_str = cls.color_text(unit, "grey") if unit else ""

        print(f"{prefix}{label}: {value_str}{unit_str}")

    @classmethod
    def print_table(
        cls,
        headers: List[str],
        rows: List[List[str]],
        headers_color: str = "cyan",
        borders: bool = True,
        table_format: str = "grid",
    ) -> None:
        """
        打印格式化表格

        Args:
            headers: 表头列表
            rows: 数据行列表
            headers_color: 表头颜色
            borders: 是否显示边框
            table_format: 表格格式 (grid/rounded/fancy/simple)
        """
        if not rows:
            cls.cprint(t("terminal.no_data"), "yellow")
            return

        # 转换表头为彩色
        colored_headers = [
            cls.color_text(h, headers_color, attrs=["bold"]) for h in headers
        ]

        # 转换数据行
        colored_rows = []
        for row in rows:
            colored_row = [str(cell) for cell in row]
            colored_rows.append(colored_row)

        # 生成表格
        table_str = tabulate(
            colored_rows, headers=colored_headers, tablefmt=table_format
        )

        # 打印
        if cls.supports_color():
            print(table_str)
        else:
            print(tabulate(colored_rows, headers=headers, tablefmt=table_format))

    @classmethod
    def print_dict_table(
        cls,
        data: Dict[str, Any],
        headers: Optional[List[str]] = None,
        title: Optional[str] = None,
        key_color: str = "cyan",
        value_color: str = "white",
    ) -> None:
        """
        打印字典为表格

        Args:
            data: 字典数据
            headers: 自定义表头 ['键', '值'] 或 None
            title: 表格标题
            key_color: 键列颜色
            value_color: 值列颜色
        """
        if title:
            cls.print_subheader(title)

        if headers is None:
            headers = ["指标", "值"]

        rows = [
            [cls.color_text(k, key_color), cls.color_text(str(v), value_color)]
            for k, v in data.items()
        ]
        cls.print_table(headers, rows, headers_color=key_color)

    @classmethod
    def print_progress_bar(
        cls,
        current: int,
        total: int,
        prefix: str = "",
        suffix: str = "",
        length: Optional[int] = None,
        fill: str = "█",
        color: str = "green",
    ) -> None:
        """
        打印进度条

        Args:
            current: 当前进度
            total: 总数
            prefix: 前缀文本
            suffix: 后缀文本
            length: 进度条长度（默认终端宽度 - 固定长度）
            fill: 填充字符
            color: 进度条颜色
        """
        if length is None:
            # 计算进度条可用长度
            terminal_width = cls.get_terminal_width()
            prefix_len = len(prefix) + 2  # 空格
            suffix_len = len(suffix) + 2  # 空格
            fixed_len = 10  # [100%] + 空格
            length = max(terminal_width - prefix_len - suffix_len - fixed_len, 10)

        percent = 100 * (current / float(total)) if total > 0 else 0
        filled_length = int(length * current // total) if total > 0 else 0
        bar = fill * filled_length + "░" * (length - filled_length)

        # 颜色化进度条
        if cls.supports_color():
            bar = cls.color_text(bar, color)
            percent_str = cls.color_text(f"{percent:.0f}%", color, attrs=["bold"])
        else:
            percent_str = f"{percent:.0f}%"

        # 构建输出行（覆盖当前行）
        progress_line = f"\r{prefix} [{bar}] {percent_str} {suffix}"

        # 如果完成则换行
        if current >= total:
            print(progress_line + "\n")
        else:
            print(progress_line, end="", flush=True)

    @classmethod
    def print_step(
        cls, step_num: int, total_steps: int, description: str, status: str = "pending"
    ) -> None:
        """
        打印步骤进度

        Args:
            step_num: 当前步骤号
            total_steps: 总步骤数
            description: 步骤描述
            status: 状态 (pending/in_progress/complete/error/skip)
        """
        status_symbols = {
            "pending": cls.color_text("○", "grey"),
            "in_progress": cls.color_text("◐", "yellow"),
            "complete": cls.color_text("●", "green"),
            "error": cls.color_text("✗", "red"),
            "skip": cls.color_text("◌", "cyan"),
        }

        status_labels = {
            "pending": t("terminal.pending"),
            "in_progress": t("terminal.in_progress"),
            "complete": t("terminal.complete"),
            "error": t("terminal.error"),
            "skip": t("terminal.skip"),
        }

        status_colors = {
            "pending": "grey",
            "in_progress": "yellow",
            "complete": "green",
            "error": "red",
            "skip": "cyan",
        }

        symbol = status_symbols.get(status, status_symbols["pending"])
        color = status_colors.get(status, "white")
        label = status_labels.get(status, "")

        step_str = cls.color_text(f"[{step_num}/{total_steps}]", color, attrs=["bold"])
        status_str = cls.color_text(f"[{label}]", color) if label else ""
        print(f"{symbol} {step_str} {description} {status_str}")

        if status == "complete":
            print()  # 完成后换行

    @classmethod
    def print_warning(cls, message: str, indent: int = 0) -> None:
        """打印警告信息"""
        prefix = " " * indent
        warning_icon = cls.color_text("⚠", "yellow", attrs=["bold"])
        warning_text = cls.color_text(t("terminal.warning"), "yellow", attrs=["bold"])
        print(f"{prefix}{warning_icon} {warning_text}: {message}")

    @classmethod
    def print_error(cls, message: str, indent: int = 0) -> None:
        """打印错误信息"""
        prefix = " " * indent
        error_icon = cls.color_text("✗", "red", attrs=["bold"])
        error_text = cls.color_text(t("terminal.error"), "red", attrs=["bold"])
        print(f"{prefix}{error_icon} {error_text}: {message}")

    @classmethod
    def print_success(cls, message: str, indent: int = 0) -> None:
        """打印成功信息"""
        prefix = " " * indent
        success_icon = cls.color_text("✓", "green", attrs=["bold"])
        success_text = cls.color_text(t("terminal.success"), "green", attrs=["bold"])
        print(f"{prefix}{success_icon} {success_text}: {message}")

    @classmethod
    def print_info(cls, message: str, indent: int = 0) -> None:
        """打印一般信息"""
        prefix = " " * indent
        info_icon = cls.color_text("ℹ", "blue", attrs=["bold"])
        info_text = cls.color_text(t("terminal.info"), "blue", attrs=["bold"])
        print(f"{prefix}{info_icon} {info_text}: {message}")

    @classmethod
    def print_separator(cls, char: str = "-", color: str = "grey") -> None:
        """打印分隔线"""
        width = cls.get_terminal_width()
        line = char * width
        cls.cprint(line, color)

    @classmethod
    def print_box(
        cls, text: str, color: str = "cyan", width: Optional[int] = None
    ) -> None:
        """
        打印方框包围的文本

        Args:
            text: 文本内容
            color: 边框颜色
            width: 框宽度（默认根据文本长度）
        """
        if width is None:
            width = len(text) + 4

        top_border = "┌" + "─" * (width - 2) + "┐"
        bottom_border = "└" + "─" * (width - 2) + "┘"

        cls.cprint(top_border, color)
        cls.cprint(f"│ {text.center(width - 4)} │", color)
        cls.cprint(bottom_border, color)

    @classmethod
    def wrap_text(cls, text: str, width: Optional[int] = None) -> List[str]:
        """
        自动换行文本

        Args:
            text: 文本内容
            width: 最大宽度（默认终端宽度 - 2）

        Returns:
            换行后的行列表
        """
        if width is None:
            width = cls.get_terminal_width() - 2

        words = text.split()
        lines = []
        current_line = []

        for word in words:
            current_line.append(word)
            if len(" ".join(current_line)) > width:
                if len(current_line) > 1:
                    current_line.pop()
                    lines.append(" ".join(current_line))
                    current_line = [word]
                else:
                    lines.append(word)
                    current_line = []

        if current_line:
            lines.append(" ".join(current_line))

        return lines

    @classmethod
    def print_wrapped(cls, text: str, indent: int = 0, color: str = "white") -> None:
        """打印自动换行的文本"""
        lines = cls.wrap_text(text)
        prefix = " " * indent
        for line in lines:
            cls.cprint(f"{prefix}{line}", color)

    @classmethod
    def confirm(cls, prompt: str, default: bool = False) -> bool:
        """
        交互式确认提示

        Args:
            prompt: 提示文本
            default: 默认值 (True/False)

        Returns:
            用户选择
        """
        color_choices = (
            f'{cls.color_text("Y", "green")}/{cls.color_text("n", "red")}'
            if default
            else f'{cls.color_text("y", "green")}/{cls.color_text("N", "red")}'
        )

        while True:
            response = input(f"{prompt} ({color_choices}): ").strip().lower()

            if not response:
                return default

            if response in ("y", "yes"):
                return True
            elif response in ("n", "no"):
                return False
            else:
                cls.print_warning(f'{t("terminal.input_prompt")} y {t("ok")} n')


def get_terminal_output() -> TerminalOutput:
    """获取 TerminalOutput 实例（用于兼容旧代码）"""
    return TerminalOutput()
