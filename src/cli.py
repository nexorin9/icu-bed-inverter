"""
ICU床位需求约束反演优化器 - CLI交互主程序

命令行接口，支持：
- 数据导入（CSV/Excel/JSON）
- 场景选择（normal/high/emergency/relaxed/custom）
- 目标参数指定（周转率、住院日上限等）
- 输出格式控制（HTML报告/CSV清单/两者同时）
- 完整分析流程执行

用法：
    python -m icu-bed-inverter.src.cli --data data/icu_admissions_2024.csv --scenario normal
    python -m icu-bed-inverter.src.cli --data data/icu_admissions_2024.csv --scenario high --format both
    python -m icu-bed-inverter.src.cli --data data/icu_admissions_2024.csv --scenario custom --target-turnover 3.0 --max-los 5
"""

import argparse
import sys
import os
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple

# 添加 src 目录到路径以便导入其他模块
current_dir = Path(__file__).parent.resolve()
project_root = current_dir.parent

# 导入项目模块
from .data_loader import DataProcessor, DataFormatError  # noqa: E402
from .stats import StatisticsEngine  # noqa: E402
from .scenario_generator import ScenarioGenerator, ScenarioParams  # noqa: E402
from .solver import SolverEngine, SolveMode, ObjectiveType  # noqa: E402
from .result_processor import ResultProcessor  # noqa: E402
from .html_report import HtmlReportGenerator  # noqa: E402
from .csv_exporter import CsvExporter, ExportConfig  # noqa: E402
from .config import ConfigManager, load_config, merge_args_with_config  # noqa: E402


class ICUAnalysisCLI:
    """ICU床位分析CLI主类"""

    def __init__(self):
        self.parser: Optional[argparse.ArgumentParser] = None
        self.args: Optional[argparse.Namespace] = None
        self.config_manager: Optional[ConfigManager] = None
        self.data_processor: Optional[DataProcessor] = None
        self.stats_engine: Optional[StatisticsEngine] = None
        self.scenario_generator: Optional[ScenarioGenerator] = None
        self.solver_engine: Optional[SolverEngine] = None
        self.result_processor: Optional[ResultProcessor] = None
        self.html_generator: Optional[HtmlReportGenerator] = None
        self.csv_exporter: Optional[CsvExporter] = None

    def setup_parser(self) -> argparse.ArgumentParser:
        """配置命令行参数解析器"""
        parser = argparse.ArgumentParser(
            prog="icu-bed-inverter",
            description="ICU床位需求约束反演优化器 - 用OR-Tools CP-SAT求解床位-周转率关系",
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog="""
使用示例:
  %(prog)s --data data/icu_admissions_2024.csv --scenario normal
  %(prog)s --data data/icu_admissions_2024.csv --scenario high --format both
  %(prog)s --data data/icu_admissions_2024.csv --scenario custom --target-turnover 3.0
  %(prog)s --data data/icu_admissions_2024.csv --output /tmp/output --format html

场景说明:
  normal    - 标准运营场景（周转率≥2.5，住院日≤7天）
  high      - 高负荷场景（周转率≥3.0，住院日≤5天）
  emergency - 应急场景（周转率≥3.5，住院日≤4天）
  relaxed   - 宽松场景（周转率≥2.0，住院日≤10天）
  custom    - 自定义场景（通过参数指定）

输出格式:
  html - 生成交互式HTML分析报告
  pdf  - 导出PDF报告（需要 weasyprint）
  csv  - 导出CSV清单（统计摘要、场景结果、推荐方案等）
  both - 同时生成HTML报告、PDF报告和CSV清单
            """,
        )

        # 必需参数：数据文件
        parser.add_argument(
            "--data",
            "-d",
            required=True,
            help="ICU入出科数据文件路径（支持CSV/Excel/JSON格式）",
            metavar="FILE",
        )

        # 场景选择
        parser.add_argument(
            "--scenario",
            "-s",
            choices=["normal", "high", "emergency", "relaxed", "custom"],
            default="normal",
            help="分析场景类型（默认：normal）",
            metavar="SCENARIO",
        )

        # 床位数配置
        parser.add_argument(
            "--beds",
            "-b",
            type=int,
            default=30,
            help="ICU总床位数（默认：30）",
            metavar="NUM",
        )

        # 目标周转率
        parser.add_argument(
            "--target-turnover",
            "-t",
            type=float,
            help="目标周转率（出院人数/平均占用床位）",
            metavar="RATE",
        )

        # 平均住院日上限
        parser.add_argument(
            "--avg-los", type=float, help="平均住院日上限约束（天）", metavar="DAYS"
        )

        # 最大住院日上限
        parser.add_argument(
            "--max-los", type=float, help="最大住院日上限约束（天）", metavar="DAYS"
        )

        # 床位利用率上限
        parser.add_argument(
            "--max-utilization",
            "-u",
            type=float,
            help="床位利用率上限（0-1之间，如0.85表示85%%）",
            metavar="RATE",
        )

        # 急诊入口容量
        parser.add_argument(
            "--emergency-capacity",
            "-e",
            type=int,
            help="急诊入口容量（人/天）",
            metavar="NUM",
        )

        # 护患比
        parser.add_argument(
            "--nurse-ratio",
            "-n",
            type=float,
            help="护患比（如0.4表示每10张床需要4名护士）",
            metavar="RATIO",
        )

        # 输出格式
        parser.add_argument(
            "--format",
            "-f",
            choices=["html", "pdf", "csv", "both"],
            default="html",
            help="输出格式：html(交互式报告)/pdf(PDF报告)/csv(清单导出)/both(全部)（默认：html）",
            metavar="FORMAT",
        )

        # 输出目录
        parser.add_argument(
            "--output",
            "-o",
            default="output",
            help="输出目录路径（默认：output）",
            metavar="DIR",
        )

        # 求解器超时时间
        parser.add_argument(
            "--timeout",
            type=int,
            default=60,
            help="求解器超时时间（秒，默认：60）",
            metavar="SECONDS",
        )

        # 床位搜索范围
        parser.add_argument(
            "--beds-range",
            type=int,
            nargs=2,
            default=[5, 200],
            help="床位搜索范围（最小 最大，默认：5 200）",
            metavar=("MIN", "MAX"),
        )

        # 求解模式
        parser.add_argument(
            "--solve-mode",
            "-m",
            choices=["standard", "sensitivity", "pareto"],
            default="standard",
            help="求解模式：standard(标准)/sensitivity(灵敏度分析)/pareto(帕累托前沿)（默认：standard）",
            metavar="MODE",
        )

        # 启用PuLP备用求解器
        parser.add_argument(
            "--no-pulp-fallback", action="store_true", help="禁用PuLP备用求解器"
        )

        # 静默模式
        parser.add_argument(
            "--quiet", "-q", action="store_true", help="静默模式，减少输出信息"
        )

        # 版本信息
        parser.add_argument(
            "--version", "-v", action="version", version="%(prog)s 0.1.0"
        )

        # 配置文件路径
        parser.add_argument(
            "--config",
            "-c",
            default=None,
            help="配置文件路径（支持 YAML/JSON 格式）",
            metavar="FILE",
        )

        return parser

    def validate_args(self) -> bool:
        """验证命令行参数的有效性"""
        errors = []

        # 检查数据文件是否存在
        if not os.path.exists(self.args.data):
            errors.append(f"数据文件不存在: {self.args.data}")

        # 检查输出目录
        if not os.path.exists(self.args.output):
            try:
                os.makedirs(self.args.output, exist_ok=True)
            except Exception as e:
                errors.append(f"无法创建输出目录: {self.args.output} - {e}")

        # 验证数值参数
        if self.args.beds and self.args.beds <= 0:
            errors.append("床位数必须为正整数")

        if self.args.target_turnover is not None:
            if self.args.target_turnover <= 0 or self.args.target_turnover > 10:
                errors.append("目标周转率应在0-10之间")

        if self.args.avg_los is not None:
            if self.args.avg_los <= 0 or self.args.avg_los > 365:
                errors.append("平均住院日上限应在0-365天之间")

        if self.args.max_los is not None:
            if self.args.max_los <= 0 or self.args.max_los > 365:
                errors.append("最大住院日上限应在0-365天之间")

        if self.args.max_utilization is not None:
            if self.args.max_utilization <= 0 or self.args.max_utilization > 1:
                errors.append("床位利用率应在0-1之间")

        if self.args.nurse_ratio is not None:
            if self.args.nurse_ratio <= 0 or self.args.nurse_ratio > 2:
                errors.append("护患比应在0-2之间")

        if self.args.emergency_capacity is not None:
            if self.args.emergency_capacity <= 0:
                errors.append("急诊入口容量必须为正整数")

        if errors:
            print("错误:", file=sys.stderr)
            for error in errors:
                print(f"  - {error}", file=sys.stderr)
            return False

        return True

    def _is_interactive_mode(self) -> bool:
        """检查是否应进入交互模式（无参数时）"""
        # 如果没有任何参数，或只有 --version/-v，返回交互模式
        if len(sys.argv) <= 1:
            return True
        # 检查是否只有 --version 或 --help
        args_to_check = [
            a
            for a in sys.argv[1:]
            if not a.startswith(("-v", "--version", "-h", "--help"))
        ]
        return len(args_to_check) == 0

    def _print_header(self) -> None:
        """打印欢迎头部"""
        print("=" * 60)
        print("  ICU床位需求约束反演优化器")
        print("  OR-Tools CP-SAT 约束求解器")
        print("=" * 60)
        print()

    def _print_step(self, step: int, total: int, description: str) -> None:
        """打印步骤信息"""
        print(f"\n[{step}/{total}] {description}")
        print("-" * 40)

    def _prompt_data_path(self) -> Optional[str]:
        """交互询问数据文件路径"""
        print("请提供 ICU 入出科数据文件路径")
        print("  支持格式: CSV (.csv), Excel (.xlsx), JSON (.json)")
        print("  按 Enter 使用示例数据: data/icu_admissions_2024.csv")
        print()

        while True:
            try:
                path = input("数据文件路径: ").strip()
                if not path:
                    # 默认使用示例数据
                    default_path = os.path.join(
                        project_root, "data", "icu_admissions_2024.csv"
                    )
                    if os.path.exists(default_path):
                        print(f"  使用示例数据: {default_path}")
                        return default_path
                    else:
                        print("  错误: 示例数据文件不存在，请手动指定路径")
                        continue

                # 检查文件是否存在
                full_path = (
                    path if os.path.isabs(path) else os.path.join(os.getcwd(), path)
                )
                if os.path.exists(path) or os.path.exists(full_path):
                    return path if os.path.exists(path) else full_path
                else:
                    print("  错误: 文件不存在，请重新输入")
            except KeyboardInterrupt:
                print("\n\n操作已取消")
                return None

    def _prompt_scenario(self) -> str:
        """交互选择场景"""
        print("\n请选择分析场景:")
        print("  [1] normal    - 标准运营场景（周转率≥2.5，住院日≤7天）")
        print("  [2] high      - 高负荷场景（周转率≥3.0，住院日≤5天）")
        print("  [3] emergency - 应急场景（周转率≥3.5，住院日≤4天）")
        print("  [4] relaxed   - 宽松场景（周转率≥2.0，住院日≤10天）")
        print("  [5] custom    - 自定义参数")
        print()

        scenario_map = {
            "1": "normal",
            "2": "high",
            "3": "emergency",
            "4": "relaxed",
            "5": "custom",
        }

        while True:
            try:
                choice = input("请输入选项 [1-5，默认1]: ").strip() or "1"
                if choice in scenario_map:
                    scenario_name = scenario_map[choice]
                    print(f"  已选择场景: {scenario_name}")
                    return scenario_name
                else:
                    print("  错误: 无效选项，请输入 1-5")
            except KeyboardInterrupt:
                print("\n\n操作已取消")
                return "normal"

    def _prompt_target_params(self, scenario: str) -> Dict[str, Any]:
        """交互输入目标参数"""
        params = {}

        if scenario == "custom":
            print("\n请设置自定义参数（直接按 Enter 使用默认值）:")
            print()

            while True:
                try:
                    val = input("  目标周转率 [默认: 2.5]: ").strip()
                    if not val:
                        params["target_turnover"] = 2.5
                    else:
                        params["target_turnover"] = float(val)
                        if params["target_turnover"] <= 0:
                            print("    错误: 周转率必须为正数")
                            continue
                    break
                except ValueError:
                    print("    错误: 请输入有效数字")
                except KeyboardInterrupt:
                    print("\n\n操作已取消")
                    return {}

            while True:
                try:
                    val = input("  最大住院日上限(天) [默认: 7]: ").strip()
                    if not val:
                        params["max_los"] = 7.0
                    else:
                        params["max_los"] = float(val)
                        if params["max_los"] <= 0:
                            print("    错误: 住院日必须为正数")
                            continue
                    break
                except ValueError:
                    print("    错误: 请输入有效数字")
                except KeyboardInterrupt:
                    print("\n\n操作已取消")
                    return {}

            while True:
                try:
                    val = input("  床位利用率上限(0-1) [默认: 0.85]: ").strip()
                    if not val:
                        params["max_utilization"] = 0.85
                    else:
                        params["max_utilization"] = float(val)
                        if (
                            params["max_utilization"] <= 0
                            or params["max_utilization"] > 1
                        ):
                            print("    错误: 利用率必须在 0-1 之间")
                            continue
                    break
                except ValueError:
                    print("    错误: 请输入有效数字")
                except KeyboardInterrupt:
                    print("\n\n操作已取消")
                    return {}

        else:
            # 非 custom 场景，使用预设值
            print("\n  将使用预设参数，无需额外配置")

        return params

    def _prompt_output_config(self) -> Tuple[str, str]:
        """交互配置输出格式和路径"""
        print("\n请选择输出格式:")
        print("  [1] html - 交互式HTML分析报告（推荐）")
        print("  [2] pdf  - PDF报告导出（需要安装 weasyprint）")
        print("  [3] csv  - CSV清单导出")
        print("  [4] both - 同时生成HTML报告和CSV清单")
        print()

        format_map = {"1": "html", "2": "pdf", "3": "csv", "4": "both"}
        output_format = "html"

        while True:
            try:
                choice = input("请输入选项 [1-3，默认1]: ").strip() or "1"
                if choice in format_map:
                    output_format = format_map[choice]
                    print(f"  已选择格式: {output_format}")
                    break
                else:
                    print("  错误: 无效选项，请输入 1-3")
            except KeyboardInterrupt:
                print("\n\n操作已取消")
                return ("html", "output")

        print()
        default_output = os.path.join(os.getcwd(), "output")
        val = input(f"输出目录 [默认: {default_output}]: ").strip()
        output_dir = val if val else default_output

        print(f"  输出目录: {output_dir}")

        return output_format, output_dir

    def _confirm_and_execute(self) -> bool:
        """确认并执行分析"""
        print("\n" + "=" * 60)
        print("  配置完成，确认执行分析")
        print("=" * 60)
        print()

        try:
            choice = input("确认执行? [Y/n]: ").strip().lower()
            if choice == "n":
                print("已取消分析")
                return False
        except KeyboardInterrupt:
            print("\n\n操作已取消")
            return False

        return True

    def _display_result(self, result, stats_report: Dict[str, Any]) -> None:
        """在终端即时展示结果"""
        print("\n" + "=" * 60)
        print("  分析结果摘要")
        print("=" * 60)
        print()

        # 显示统计数据
        if stats_report:
            print("【历史数据统计】")
            if "total_admissions" in stats_report:
                print(f"  入科总人数: {stats_report['total_admissions']}")
            if "total_discharges" in stats_report:
                print(f"  出科总人数: {stats_report['total_discharges']}")
            if "avg_length_of_stay" in stats_report:
                print(f"  平均住院日: {stats_report['avg_length_of_stay']:.2f} 天")
            if "bed_utilization" in stats_report:
                print(f"  床位利用率: {stats_report['bed_utilization'] * 100:.1f}%")
            if "avg_turnover_rate" in stats_report:
                print(f"  平均周转率: {stats_report['avg_turnover_rate']:.2f}")
            print()

        # 显示求解结果
        if result:
            print("【优化求解结果】")
            print(f"  求解状态: {result.status.value}")
            print(f"  求解耗时: {result.solve_time:.3f} 秒")

            if hasattr(result, "num_beds") and result.num_beds:
                recommended = result.num_beds + max(int(result.num_beds * 0.15), 2)
                print(f"  最低所需床位: {result.num_beds} 张")
                print(f"  推荐床位数: {recommended} 张（含15%安全余量）")

            if hasattr(result, "sensitivity_data") and result.sensitivity_data:
                print(f"  灵敏度数据: {len(result.sensitivity_data)} 个数据点")

            if hasattr(result, "warnings") and result.warnings:
                print("\n  警告信息:")
                for warning in result.warnings[:3]:
                    print(f"    - {warning}")

        print()

    def _run_interactive(self) -> int:
        """运行交互式引导模式"""
        self._print_header()

        # Step 1: 数据文件路径
        self._print_step(1, 4, "配置数据源")
        data_path = self._prompt_data_path()
        if data_path is None:
            return 130
        self.args.data = data_path

        # Step 2: 场景选择
        self._print_step(2, 4, "选择分析场景")
        scenario_name = self._prompt_scenario()
        self.args.scenario = scenario_name

        # Step 3: 目标参数
        self._print_step(3, 4, "设置目标参数")
        target_params = self._prompt_target_params(scenario_name)
        if not target_params and scenario_name == "custom":
            return 130

        # 应用自定义参数到 args
        if "target_turnover" in target_params:
            self.args.target_turnover = target_params["target_turnover"]
        if "max_los" in target_params:
            self.args.max_los = target_params["max_los"]
        if "max_utilization" in target_params:
            self.args.max_utilization = target_params["max_utilization"]

        # Step 4: 输出配置
        self._print_step(4, 4, "配置输出")
        output_format, output_dir = self._prompt_output_config()
        self.args.format = output_format
        self.args.output = output_dir

        # 设置其他默认参数
        self.args.beds = 30
        self.args.beds_range = [5, 200]
        self.args.timeout = 60
        self.args.solve_mode = "standard"
        self.args.no_pulp_fallback = False
        self.args.quiet = False

        # 确认执行
        if not self._confirm_and_execute():
            return 0

        # 执行分析流程
        print("\n开始执行分析...")
        print("-" * 40)

        # 加载数据
        if not self.load_data():
            return 1

        # 执行分析
        result = None
        scenario_params = None
        if not self.run_analysis():
            return 1

        # 获取结果用于显示
        try:
            self.scenario_generator = ScenarioGenerator()
            scenario_params = self.build_scenario()
            result = self.solver_engine.solve(
                scenario=scenario_params,
                objective=ObjectiveType.MINIMIZE_BEDS,
                mode=SolveMode.STANDARD,
                enable_pulp_fallback=not self.args.no_pulp_fallback,
            )
        except Exception:
            pass

        # 获取统计数据
        stats_report = {}
        try:
            if self.stats_engine:
                stats_report = self.stats_engine.full_report() or {}
        except Exception:
            pass

        # 终端展示结果
        self._display_result(result, stats_report)

        # 生成输出文件
        print("正在生成输出文件...")
        print("-" * 40)

        if scenario_params:
            if not self.generate_outputs(scenario_params):
                return 1
        else:
            print("  警告: 无法生成输出，缺少场景参数")

        print("\n分析完成！")
        return 0

    def load_data(self) -> bool:
        """加载并处理数据"""
        try:
            if not self.args.quiet:
                print(f"[1/5] 加载数据: {self.args.data}")

            # 加载数据
            self.data_processor = DataProcessor()
            self.data_processor.load(self.args.data)
            self.data_processor.clean()
            self.data_processor.add_derived_fields()

            # 验证数据
            is_valid, errors = self.data_processor.validate()
            if not is_valid:
                print("警告: 数据验证发现问题:", file=sys.stderr)
                for error in errors[:5]:  # 只显示前5个错误
                    print(f"  - {error}", file=sys.stderr)

            # 初始化统计引擎
            df = self.data_processor.get_data()
            self.stats_engine = StatisticsEngine(df=df, num_beds=self.args.beds)

            if not self.args.quiet:
                stats = self.data_processor.get_stats()
                print(f"       加载完成: {stats.get('rows', 0)} 条记录")

            return True

        except DataFormatError as e:
            print(f"数据格式错误: {e}", file=sys.stderr)
            return False
        except Exception as e:
            print(f"数据加载失败: {e}", file=sys.stderr)
            return False

    def build_scenario(self) -> ScenarioParams:
        """构建场景参数"""
        # 获取基础场景
        scenario = self.scenario_generator.get_scenario(self.args.scenario)

        # 应用自定义参数覆盖
        overrides = {}
        if self.args.target_turnover is not None:
            overrides["target_turnover"] = self.args.target_turnover
        if self.args.avg_los is not None:
            overrides["avg_los_constraint"] = self.args.avg_los
        if self.args.max_los is not None:
            overrides["max_los_constraint"] = self.args.max_los
        if self.args.max_utilization is not None:
            overrides["max_utilization"] = self.args.max_utilization
        if self.args.emergency_capacity is not None:
            overrides["emergency_capacity"] = self.args.emergency_capacity
        if self.args.nurse_ratio is not None:
            overrides["nurse_to_patient_ratio"] = self.args.nurse_ratio

        if overrides:
            scenario = self.scenario_generator.get_scenario(
                self.args.scenario, **overrides
            )
            # 更新场景名称为custom（如果使用了自定义参数）
            if self.args.scenario != "custom":
                scenario.name = f"{self.args.scenario}_custom"
                scenario.description = f"{self.args.scenario}场景（自定义参数）"

        return scenario

    def run_analysis(self) -> bool:
        """执行分析流程"""
        try:
            if not self.args.quiet:
                print("[2/5] 初始化分析引擎...")

            # 初始化组件
            self.scenario_generator = ScenarioGenerator()
            self.solver_engine = SolverEngine(
                num_beds_range=tuple(self.args.beds_range),
                timeout_seconds=self.args.timeout,
            )
            self.result_processor = ResultProcessor()

            # 构建场景
            scenario = self.build_scenario()

            if not self.args.quiet:
                print(f"[3/5] 执行优化求解 ({self.args.scenario}场景)...")
                print(f"       目标周转率: {scenario.target_turnover}")
                print(f"       平均住院日上限: {scenario.avg_los_constraint} 天")
                print(f"       床位利用率上限: {scenario.max_utilization * 100:.0f}%")

            # 确定求解模式
            solve_mode_map = {
                "standard": SolveMode.STANDARD,
                "sensitivity": SolveMode.SENSITIVITY,
                "pareto": SolveMode.PARETO,
            }
            solve_mode = solve_mode_map.get(self.args.solve_mode, SolveMode.STANDARD)

            # 执行求解
            result = self.solver_engine.solve(
                scenario=scenario,
                objective=ObjectiveType.MINIMIZE_BEDS,
                mode=solve_mode,
                enable_pulp_fallback=not self.args.no_pulp_fallback,
            )

            # 显示求解结果
            if not self.args.quiet:
                print(f"       求解状态: {result.status.value}")
                print(f"       求解耗时: {result.solve_time:.3f} 秒")

                if result.status.value in ["optimal", "feasible"]:
                    print(f"       最低所需床位: {result.num_beds} 张")
                    print(
                        f"       推荐床位: {result.num_beds + max(int(result.num_beds * 0.15), 2)} 张"
                    )

                if result.warnings:
                    print("       警告:")
                    for warning in result.warnings[:3]:
                        print(f"         - {warning}")

            # 生成结果摘要
            self.result_processor.generate_summary(result, scenario)

            if not self.args.quiet:
                print("[4/5] 生成输出...")

            return True

        except Exception as e:
            print(f"分析执行失败: {e}", file=sys.stderr)
            import traceback

            traceback.print_exc()
            return False

    def generate_outputs(self, scenario: ScenarioParams) -> bool:
        """生成输出文件"""
        try:
            if not self.args.quiet:
                print("[5/5] 输出结果...")

            # 获取统计数据和求解结果
            stats_report = self.stats_engine.full_report() if self.stats_engine else {}
            result = self.solver_engine.solve(
                scenario=scenario,
                objective=ObjectiveType.MINIMIZE_BEDS,
                mode=SolveMode.STANDARD,
                enable_pulp_fallback=not self.args.no_pulp_fallback,
            )
            summary = self.result_processor.generate_summary(result, scenario)

            output_files = []

            # 生成HTML报告
            if self.args.format in ["html", "pdf", "both"]:
                if not self.args.quiet:
                    print("       生成HTML报告...")

                self.html_generator = HtmlReportGenerator(output_dir=self.args.output)
                html_path = self.html_generator.generate_report(
                    stats_report=stats_report,
                    solve_result=summary,
                    scenario_name=scenario.name,
                )
                output_files.append(html_path)
                if not self.args.quiet:
                    print(f"       HTML报告: {html_path}")

                # 生成PDF报告（如果格式包含 pdf 或 both）
                if self.args.format in ["pdf", "both"]:
                    if not self.args.quiet:
                        print("       生成PDF报告...")

                    try:
                        pdf_path = self.html_generator.export_to_pdf(html_path)
                        output_files.append(pdf_path)
                        if not self.args.quiet:
                            print(f"       PDF报告: {pdf_path}")
                    except ImportError as e:
                        if not self.args.quiet:
                            print(f"       PDF导出跳过: {e}")
                    except Exception as pdf_err:
                        if not self.args.quiet:
                            print(f"       PDF导出失败: {pdf_err}")

            # 生成CSV导出
            if self.args.format in ["csv", "both"]:
                if not self.args.quiet:
                    print("       导出CSV清单...")

                csv_config = ExportConfig(
                    output_dir=self.args.output, include_timestamp=True
                )
                self.csv_exporter = CsvExporter(config=csv_config)

                # 导出统计数据
                stats_path = self.csv_exporter.export_statistics_summary(
                    self.stats_engine
                )
                output_files.append(stats_path)

                # 导出场景结果
                metrics = self.result_processor.extract_metrics(result, scenario)
                critical = None
                if result.sensitivity_data:
                    critical = self.result_processor.identify_critical_point(
                        result.sensitivity_data, scenario
                    )

                scenario_path = self.csv_exporter.export_scenario_results(
                    scenario, result, metrics, critical
                )
                output_files.append(scenario_path)

                # 导出推荐方案
                rec_path = self.csv_exporter.export_recommendation(
                    scenario, metrics, critical
                )
                output_files.append(rec_path)

                if not self.args.quiet:
                    print(
                        f"       CSV清单: {', '.join([os.path.basename(p) for p in output_files])}"
                    )

            if not self.args.quiet:
                print(f"\n分析完成！共生成 {len(output_files)} 个文件")
                print(f"输出目录: {os.path.abspath(self.args.output)}")

            return True

        except Exception as e:
            print(f"输出生成失败: {e}", file=sys.stderr)
            import traceback

            traceback.print_exc()
            return False

    def run(self, args: Optional[List[str]] = None) -> int:
        """
        运行CLI主流程

        Args:
            args: 命令行参数列表（None则使用sys.argv）

        Returns:
            退出码（0=成功，非0=失败）
        """
        # 加载配置
        if args is None:
            args = sys.argv[1:]

        # 检查是否有 --config 参数
        config_file = None
        if "--config" in args or "-c" in args:
            try:
                config_idx = (
                    args.index("--config") if "--config" in args else args.index("-c")
                )
                if config_idx + 1 < len(args):
                    config_file = args[config_idx + 1]
            except (ValueError, IndexError):
                pass

        # 加载配置（优先使用配置文件，否则使用默认配置）
        try:
            self.config_manager = load_config(config_file)
        except Exception as e:
            print(f"配置加载失败: {e}", file=sys.stderr)
            # 使用默认配置继续
            self.config_manager = ConfigManager()

        # 检查是否进入交互模式
        if self._is_interactive_mode():
            # 初始化默认参数对象（用于交互模式）
            self.args = argparse.Namespace(
                data=None,
                scenario="normal",
                beds=30,
                target_turnover=None,
                avg_los=None,
                max_los=None,
                max_utilization=None,
                emergency_capacity=None,
                nurse_ratio=None,
                format="html",
                output="output",
                timeout=60,
                beds_range=[5, 200],
                solve_mode="standard",
                no_pulp_fallback=False,
                quiet=False,
                config=config_file,
            )
            return self._run_interactive()

        # 解析参数
        self.parser = self.setup_parser()
        self.args = self.parser.parse_args(args)

        # 将配置与参数合并（命令行参数优先）
        merged = merge_args_with_config(self.config_manager, vars(self.args))
        for key, value in merged.items():
            setattr(self.args, key, value)

        # 验证参数
        if not self.validate_args():
            return 1

        # 加载数据
        if not self.load_data():
            return 1

        # 执行分析
        if not self.run_analysis():
            return 1

        # 生成输出
        scenario = self.build_scenario()
        if not self.generate_outputs(scenario):
            return 1

        return 0


def main(args: Optional[List[str]] = None) -> int:
    """
    CLI主入口函数

    Args:
        args: 命令行参数列表（None则使用sys.argv）

    Returns:
        退出码
    """
    cli = ICUAnalysisCLI()
    return cli.run(args)


if __name__ == "__main__":
    sys.exit(main())
