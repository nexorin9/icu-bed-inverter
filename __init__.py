"""
ICU床位需求约束反演优化器

用 OR-Tools CP-SAT 约束求解器建模 ICU 床位周转问题，
输入历史数据，输出「床位数-周转率」关系曲线和临界点，
回答「要达到 X 周转率至少需要几张 ICU 床」的战略问题。
"""

import sys
from pathlib import Path

# 确保 src 目录在 sys.path 中（处理 python -m icu-bed-inverter 调用）
_current_file = Path(__file__).resolve()
_project_root = _current_file.parent
_src_dir = _project_root / "src"

if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))
if str(_src_dir) not in sys.path:
    sys.path.insert(0, str(_src_dir))

__version__ = "0.1.0"
__author__ = "ICU Bed Optimizer Team"
