# ICU床位需求约束反演优化器 - Docker 构建文件
FROM python:3.11-slim

# 设置工作目录
WORKDIR /app

# 安装系统依赖（OR-Tools 需要 glpk，curl 用于健康检查）
RUN apt-get update && apt-get install -y \
    glpk-utils \
    glpk-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制项目文件
COPY . .

# 创建 output 目录（用于存放分析结果）
RUN mkdir -p output

# 设置环境变量
ENV PYTHONUNBUFFERED=1

# 默认入口点
# 使用 icu-bed-inverter（目录名），Python 会自动找到 __main__.py
ENTRYPOINT ["python", "-m", "icu-bed-inverter"]
CMD ["--help"]
