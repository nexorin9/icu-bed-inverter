# ICU床位需求约束反演优化器 - Web API

提供 REST API 接口，支持远程调用 ICU 床位分析功能。

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 启动服务

```bash
# 使用 uvicorn 直接启动
uvicorn api.api:app --host 0.0.0.0 --port 8000 --reload

# 或使用 Python 模块
python -m api.api
```

### Docker 部署

```bash
docker-compose up -d
```

## API 端点

### 健康检查

```
GET /health
```

返回服务状态信息。

**响应示例：**
```json
{
  "status": "healthy",
  "service": "icu-bed-inverter-api",
  "version": "1.0.0",
  "timestamp": "2026-04-19T13:30:00"
}
```

### 提交分析任务

```
POST /analyze
```

上传 ICU 入出科数据文件和参数，提交分析任务。

**请求表单参数：**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| data_file | File | 是 | ICU 入出科数据文件（CSV/Excel/JSON） |
| scenario | string | 否 | 分析场景：`normal`/`high`/`emergency`/`relaxed`/`custom`，默认 `normal` |
| beds | integer | 否 | ICU 总床位数，默认 30 |
| target_turnover | float | 否 | 目标周转率 |
| avg_los | float | 否 | 平均住院日上限（天） |
| max_los | float | 否 | 最大住院日上限（天） |
| max_utilization | float | 否 | 床位利用率上限（0-1），默认 0.85 |
| emergency_capacity | integer | 否 | 急诊入口容量（人/天） |
| nurse_ratio | float | 否 | 护患比（如 0.4） |
| solve_mode | string | 否 | 求解模式：`standard`/`sensitivity`/`pareto`，默认 `standard` |
| timeout | integer | 否 | 求解器超时时间（秒），默认 60 |
| beds_range_min | integer | 否 | 床位搜索范围最小值，默认 5 |
| beds_range_max | integer | 否 | 床位搜索范围最大值，默认 200 |
| output_format | string | 否 | 输出格式：`html`/`csv`/`both`，默认 `both` |

**响应示例：**
```json
{
  "task_id": "a1b2c3d4",
  "status": "completed",
  "message": "分析完成",
  "result": {
    "data_summary": {
      "total_admissions": 500,
      "date_range": "2024-01-01 ~ 2024-12-31",
      "scenario": "normal"
    },
    "recommendation": {
      "min_beds": 25,
      "recommended_beds": 30,
      "expected_turnover": 2.5,
      "constraint_satisfaction": {}
    },
    "output_files": {
      "html_report": "output/api_results/icu_report_normal_20260419_133000.html",
      "csv_recommendation": "output/api_results/recommendation_normal_20260419_133000.csv"
    }
  }
}
```

### 获取分析结果

```
GET /result/{task_id}
```

根据任务 ID 返回分析结果。

**路径参数：**

| 参数 | 类型 | 说明 |
|------|------|------|
| task_id | string | 任务 ID |

**响应示例：**
```json
{
  "task_id": "a1b2c3d4",
  "status": "completed",
  "created_at": "2026-04-19T13:30:00",
  "scenario": "normal",
  "data_summary": {
    "total_admissions": 500,
    "date_range": "2024-01-01 ~ 2024-12-31",
    "scenario": "normal"
  },
  "recommendation": {
    "min_beds": 25,
    "recommended_beds": 30,
    "expected_turnover": 2.5,
    "constraint_satisfaction": {}
  },
  "output_files": {
    "html_report": "output/api_results/icu_report_normal_20260419_133000.html",
    "csv_recommendation": "output/api_results/recommendation_normal_20260419_133000.csv"
  },
  "error": null
}
```

### 查询历史记录

```
GET /history
```

返回最近的 N 条分析记录。

**查询参数：**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| limit | integer | 否 | 返回记录数量，默认 10，最大 100 |
| offset | integer | 否 | 偏移量，默认 0 |

**响应示例：**
```json
{
  "total": 50,
  "limit": 10,
  "offset": 0,
  "records": [
    {
      "id": "a1b2c3d4",
      "status": "completed",
      "created_at": "2026-04-19T13:30:00",
      "scenario": "normal"
    }
  ]
}
```

### 下载结果文件

```
GET /download/{file_type}/{task_id}
```

下载分析结果文件。

**路径参数：**

| 参数 | 类型 | 说明 |
|------|------|------|
| file_type | string | 文件类型：`html_report` / `csv_recommendation` |
| task_id | string | 任务 ID |

## 使用示例

### cURL

```bash
# 健康检查
curl http://localhost:8000/health

# 提交分析任务
curl -X POST http://localhost:8000/analyze \
  -F "data_file=@data/icu_admissions_2024.csv" \
  -F "scenario=normal" \
  -F "beds=30" \
  -F "output_format=both"

# 获取结果
curl http://localhost:8000/result/a1b2c3d4

# 查询历史
curl "http://localhost:8000/history?limit=10&offset=0"
```

### Python

```python
import requests

# 提交分析任务
files = {'data_file': open('data/icu_admissions_2024.csv', 'rb')}
data = {
    'scenario': 'normal',
    'beds': '30',
    'output_format': 'both'
}
response = requests.post('http://localhost:8000/analyze', files=files, data=data)
result = response.json()
task_id = result['task_id']

# 获取结果
response = requests.get(f'http://localhost:8000/result/{task_id}')
print(response.json())
```

### JavaScript

```javascript
// 提交分析任务
const formData = new FormData();
formData.append('data_file', fileInput.files[0]);
formData.append('scenario', 'normal');
formData.append('beds', '30');

const response = await fetch('http://localhost:8000/analyze', {
  method: 'POST',
  body: formData
});
const result = await response.json();
console.log(result.task_id);
```

## 部署

### Docker Compose

```yaml
version: '3.8'

services:
  api:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./data:/app/data
      - ./output:/app/output
    environment:
      - PYTHONUNBUFFERED=1
```

### 生产环境

建议使用以下方式部署：
- **Gunicorn + Uvicorn workers**: `gunicorn api.api:app -w 4 -k uvicorn.workers.UvicornWorker`
- **Nginx 反向代理**: 配置 HTTPS 和负载均衡
- **外部数据库**: 将分析结果存储到 PostgreSQL/MySQL

## 注意事项

1. **文件大小限制**: 默认 FastAPI 不限制上传大小，需在生产环境配置
2. **异步处理**: 长时间分析任务建议使用后台任务队列（如 Celery）
3. **结果存储**: 当前实现使用内存存储，重启服务后会丢失，建议使用数据库
4. **安全**: 生产环境请配置 CORS、认证和 HTTPS
