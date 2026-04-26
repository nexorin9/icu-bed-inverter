"""
ICU床位需求约束反演优化器 - 主程序入口

支持 python -m icu-bed-inverter 或 python -m icu-bed-inverter.src.main 调用
"""

import sys
from pathlib import Path

# 获取项目根目录
current_file = Path(__file__).resolve()
src_dir = current_file.parent
project_root = src_dir.parent

# 将项目根目录添加到 Python 路径
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# 导入 CLI 主模块
from src.cli import main as cli_main  # noqa: E402
from src import __version__  # noqa: E402


def main() -> int:
    """
    包主入口函数

    Returns:
        退出码（0=成功，非0=失败）
    """
    try:
        # 检查是否有 --version 参数
        if "--version" in sys.argv or "-v" in sys.argv:
            print_version()
            return 0

        # 检查是否有 --help 参数
        if "--help" in sys.argv or "-h" in sys.argv:
            print_version()
            print()

        # 运行 CLI 主流程
        return cli_main()

    except KeyboardInterrupt:
        print("\n\n操作已取消", file=sys.stderr)
        return 130
    except FileNotFoundError as e:
        print(f"文件未找到: {e}", file=sys.stderr)
        return 2
    except PermissionError as e:
        print(f"权限错误: {e}", file=sys.stderr)
        return 13
    except ImportError as e:
        print(f"模块导入错误: {e}", file=sys.stderr)
        print(
            "\n请确保已安装所有依赖: pip install -r requirements.txt", file=sys.stderr
        )
        return 1
    except Exception as e:
        print(f"\n发生未知错误: {type(e).__name__}: {e}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        return 1


def print_version() -> None:
    """打印版本信息"""
    print(f"ICU床位需求约束反演优化器 v{__version__}")
    print("OR-Tools CP-SAT 约束求解器")
    print(f"Python {sys.version.split()[0]}")


if __name__ == "__main__":
    raise SystemExit(main())
