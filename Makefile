# ICU床位需求约束反演优化器 - Makefile
# 简化常用操作的快捷命令

.PHONY: help install test run benchmark clean docker-build docker-run api lint format

# 默认目标：显示帮助
help:
	@echo "ICU床位需求约束反演优化器 - 可用命令"
	@echo ""
	@echo "  make install        - 安装依赖 (pip install -r requirements.txt)"
	@echo "  make test           - 运行测试 (pytest -v)"
	@echo "  make test-cov      - 运行测试并生成覆盖率报告"
	@echo "  make run            - 使用示例数据运行分析"
	@echo "  make run SCENARIO=high  - 使用指定场景运行 (normal/high/emergency/custom)"
	@echo "  make benchmark      - 运行性能基准测试"
	@echo "  make clean          - 清理缓存和临时文件"
	@echo "  make docker-build   - 构建 Docker 镜像"
	@echo "  make docker-run     - 运行 Docker 容器 (docker-compose up)"
	@echo "  make api            - 启动 API 服务 (uvicorn)"
	@echo "  make lint           - 运行代码检查 (ruff)"
	@echo "  make format         - 格式化代码 (ruff)"
	@echo ""

# 安装依赖
install:
	pip install -r requirements.txt

# 安装开发依赖
install-dev:
	pip install -r requirements.txt
	pip install pytest pytest-cov ruff mypy black

# 运行测试
test:
	pytest -v

# 运行测试并生成覆盖率报告
test-cov:
	pytest --cov=src --cov-report=html --cov-report=term-missing --cov-report=json

# 使用示例数据运行分析
run:
	@if [ -z "$(SCENARIO)" ]; then \
		python -m icu-bed-inverter --data data/icu_admissions_2024.csv --scenario normal --format both --output output; \
	else \
		python -m icu-bed-inverter --data data/icu_admissions_2024.csv --scenario $(SCENARIO) --format both --output output; \
	fi

# 运行交互模式
run-interactive:
	python -m icu-bed-inverter

# 运行性能基准测试
benchmark:
	python -m benchmark.run_benchmark

# 清理缓存和临时文件
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type f -name "*.pyo" -delete 2>/dev/null || true
	find . -type f -name "*.log" -delete 2>/dev/null || true
	rm -rf htmlcov/ 2>/dev/null || true
	rm -rf .coverage 2>/dev/null || true
	rm -rf output/* 2>/dev/null || true
	rm -rf output_test* 2>/dev/null || true
	@echo "清理完成"

# 深度清理（包含 docker）
clean-all: clean
	docker-compose down -v --rmi local 2>/dev/null || true
	rm -rf dist/ build/ *.egg-info 2>/dev/null || true

# 构建 Docker 镜像
docker-build:
	docker-compose build

# 运行 Docker 容器
docker-run:
	docker-compose up

# 后台运行 Docker
docker-run-detached:
	docker-compose up -d

# 停止 Docker 容器
docker-stop:
	docker-compose down

# 启动 API 服务
api:
	uvicorn api.api:app --host 0.0.0.0 --port 8000 --reload

# 运行 ruff 代码检查
lint:
	ruff check src/

# 格式化代码
format:
	ruff format src/

# 类型检查
typecheck:
	mypy src/

# 生成示例数据
generate-data:
	python -c "from src.synthetic_data import SyntheticDataGenerator; g = SyntheticDataGenerator(); g.generate_csv('data/test_data.csv', 100); print('示例数据已生成: data/test_data.csv')"

# 显示项目结构
tree:
	@find . -type f -name "*.py" | head -30
	@echo "..."
	@find . -type d -name "__pycache__" -prune -o -type d -print | head -20

# 显示测试覆盖率
cov-report:
	@if [ -f ".coverage" ]; then \
		coverage report; \
	else \
		echo "请先运行: make test-cov"; \
	fi

# 打开 HTML 覆盖率报告
cov-html:
	@if [ -d "htmlcov" ]; then \
		python -m webbrowser htmlcov/index.html; \
	else \
		echo "请先运行: make test-cov"; \
	fi
