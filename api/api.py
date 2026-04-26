"""
ICU床位需求约束反演优化器 - Web API 服务

使用 FastAPI 提供 REST API 接口，支持远程调用 ICU 床位分析功能。
"""

import os
import uuid
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional, List
from enum import Enum

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Query
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# 导入项目核心模块
import sys
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.data_loader import DataProcessor, DataFormatError
from src.scenario_generator import ScenarioGenerator, ScenarioParams, ScenarioType
from src.solver import SolverEngine, SolveMode, ObjectiveType, SolveResult
from src.result_processor import ResultProcessor
from src.html_report import HtmlReportGenerator
from src.csv_exporter import CsvExporter
from src.stats import StatisticsEngine
from src.error_handler import SolveError


# ============== API 数据模型 ==============

class ScenarioType(str, Enum):
    """场景类型枚举"""
    NORMAL = "normal"
    HIGH = "high"
    EMERGENCY = "emergency"
    RELAXED = "relaxed"
    CUSTOM = "custom"


class OutputFormat(str, Enum):
    """输出格式枚举"""
    HTML = "html"
    CSV = "csv"
    BOTH = "both"


# ============== 全局状态 ==============

# 存储分析结果（内存中，生产环境应使用数据库）
analysis_results: dict = {}
analysis_history: list = []

# 输出目录
OUTPUT_DIR = Path(project_root) / "output"
API_OUTPUT_DIR = OUTPUT_DIR / "api_results"
API_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ============== FastAPI 应用 ==============

app = FastAPI(
    title="ICU床位需求约束反演优化器 API",
    description="""
## ICU床位需求约束反演优化器

提供 REST API 接口，支持远程调用 ICU 床位分析功能。

### 功能
- **/analyze**: 提交新的分析任务
- **/result/{id}**: 获取指定分析结果
- **/history**: 查询历史分析记录
- **/health**: 健康检查

### 支持格式
- CSV
- Excel (.xlsx)
- JSON
    """,
    version="1.0.0"
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============== API 端点 ==============

@app.get("/health")
async def health_check():
    """健康检查端点"""
    return {
        "status": "healthy",
        "service": "icu-bed-inverter-api",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat()
    }


@app.post("/analyze")
async def analyze(
    data_file: UploadFile = File(..., description="ICU 入出科数据文件（CSV/Excel/JSON）"),
    scenario: str = Form("normal", description="分析场景：normal/high/emergency/relaxed/custom"),
    beds: int = Form(30, description="ICU 总床位数"),
    target_turnover: Optional[float] = Form(None, description="目标周转率"),
    avg_los: Optional[float] = Form(None, description="平均住院日上限（天）"),
    max_los: Optional[float] = Form(None, description="最大住院日上限（天）"),
    max_utilization: float = Form(0.85, description="床位利用率上限（0-1）"),
    emergency_capacity: Optional[int] = Form(None, description="急诊入口容量（人/天）"),
    nurse_ratio: Optional[float] = Form(None, description="护患比（如 0.4）"),
    solve_mode: str = Form("standard", description="求解模式：standard/sensitivity/pareto"),
    timeout: int = Form(60, description="求解器超时时间（秒）"),
    beds_range_min: int = Form(5, description="床位搜索范围最小值"),
    beds_range_max: int = Form(200, description="床位搜索范围最大值"),
    output_format: str = Form("both", description="输出格式：html/csv/both")
):
    """
    提交分析任务

    上传 ICU 入出科数据文件和参数，返回分析任务 ID。
    使用返回的 ID 通过 /result/{id} 端点查询结果。
    """
    # 生成任务 ID
    task_id = str(uuid.uuid4())[:8]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    try:
        # 保存上传的文件
        file_ext = Path(data_file.filename).suffix.lower()
        temp_data_path = API_OUTPUT_DIR / f"temp_{task_id}{file_ext}"

        with open(temp_data_path, "wb") as f:
            content = await data_file.read()
            f.write(content)

        # 加载数据
        processor = DataProcessor()
        data = processor.load(str(temp_data_path))

        # 计算统计数据
        stats_engine = StatisticsEngine(data)
        data_summary = stats_engine.get_summary()

        # 生成场景参数
        scenario_gen = ScenarioGenerator()
        if scenario == "custom":
            scenario_params = ScenarioParams(
                target_turnover=target_turnover or 2.5,
                avg_los_constraint=avg_los or 7.0,
                max_los=max_los or 10.0,
                max_utilization=max_utilization,
                emergency_capacity=emergency_capacity,
                nurse_to_patient_ratio=nurse_ratio
            )
        else:
            scenario_type = ScenarioType(scenario)
            scenario_params = scenario_gen.get_preset(scenario_type.value)

        # 执行求解
        solver_engine = SolverEngine(
            num_beds_range=(beds_range_min, beds_range_max),
            timeout_seconds=timeout
        )

        # 选择求解模式
        if solve_mode == "sensitivity":
            solve_mode_enum = SolveMode.SENSITIVITY
        elif solve_mode == "pareto":
            solve_mode_enum = SolveMode.PARETO
        else:
            solve_mode_enum = SolveMode.STANDARD

        # 执行求解
        solve_result = solver_engine.solve(
            scenario=scenario_params,
            objective=ObjectiveType.MINIMIZE_BEDS,
            mode=solve_mode_enum
        )

        # 处理结果
        result_processor = ResultProcessor()
        result_data = result_processor.process(solve_result, data, scenario_params)

        # 生成输出文件
        output_files = {}
        scenario_filename = f"{scenario}_{timestamp}"

        if output_format in ("html", "both"):
            # 生成 HTML 报告
            report_gen = HtmlReportGenerator()
            html_path = API_OUTPUT_DIR / f"icu_report_{scenario_filename}.html"
            report_gen.generate(
                data=data,
                scenario_params=scenario_params,
                result=result_data,
                output_path=str(html_path)
            )
            output_files["html_report"] = str(html_path)

        if output_format in ("csv", "both"):
            # 生成 CSV 导出
            csv_exporter = CsvExporter()
            csv_path = API_OUTPUT_DIR / f"recommendation_{scenario_filename}.csv"
            csv_exporter.export_recommendation(
                result_data,
                scenario_params,
                str(csv_path)
            )
            output_files["csv_recommendation"] = str(csv_path)

        # 清理临时文件
        if temp_data_path.exists():
            temp_data_path.unlink()

        # 存储结果
        result = {
            "task_id": task_id,
            "status": "completed",
            "created_at": datetime.now().isoformat(),
            "scenario": scenario,
            "data_summary": data_summary,
            "solve_result": {
                "status": solve_result.status.value,
                "num_beds": solve_result.num_beds,
                "avg_los": solve_result.avg_los,
                "max_los": solve_result.max_los,
                "bed_utilization": solve_result.bed_utilization,
                "objective_value": solve_result.objective_value,
                "solve_time": solve_result.solve_time,
                "solver_name": solve_result.solver_name,
                "warnings": solve_result.warnings,
                "sensitivity_data": solve_result.sensitivity_data,
                "pareto_frontier": solve_result.pareto_frontier
            },
            "recommendation": result_data,
            "output_files": output_files
        }

        analysis_results[task_id] = result
        analysis_history.insert(0, {
            "id": task_id,
            "status": "completed",
            "created_at": result["created_at"],
            "scenario": scenario
        })

        return result

    except DataFormatError as e:
        raise HTTPException(status_code=400, detail=f"数据格式错误: {str(e)}")
    except SolveError as e:
        raise HTTPException(status_code=422, detail=f"求解失败: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"服务器内部错误: {str(e)}")


@app.get("/result/{task_id}")
async def get_result(task_id: str):
    """
    获取指定分析任务的结果

    根据任务 ID 返回分析结果。
    """
    if task_id not in analysis_results:
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 不存在")

    return analysis_results[task_id]


@app.get("/history")
async def get_history(
    limit: int = Query(10, ge=1, le=100, description="返回记录数量"),
    offset: int = Query(0, ge=0, description="偏移量")
):
    """
    查询历史分析记录

    返回最近的 N 条分析记录。
    """
    history = analysis_history[offset:offset + limit]
    total = len(analysis_history)

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "records": history
    }


@app.get("/download/{file_type}/{task_id}")
async def download_file(file_type: str, task_id: str):
    """
    下载分析结果文件

    file_type: html_report / csv_recommendation
    """
    if task_id not in analysis_results:
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 不存在")

    result = analysis_results[task_id]
    file_key = f"{file_type}"

    if file_key not in result["output_files"]:
        raise HTTPException(status_code=404, detail=f"文件类型 {file_type} 不存在")

    file_path = Path(result["output_files"][file_key])
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在，可能已被清理")

    return FileResponse(
        path=file_path,
        filename=file_path.name,
        media_type="application/octet-stream"
    )


# ============== 主程序 ==============

def main():
    """启动 API 服务"""
    uvicorn.run(
        "api.api:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )


if __name__ == "__main__":
    main()
