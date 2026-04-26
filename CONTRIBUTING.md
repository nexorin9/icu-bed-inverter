# 贡献指南

感谢您对 ICU床位需求约束反演优化器项目的兴趣！我们欢迎各种形式的贡献，包括但不限于代码改进、Bug 修复、文档完善、问题报告等。

## 如何贡献

### 1. 报告问题

如果您发现 Bug 或有问题要报告，请：

1. 在 GitHub Issues 中搜索是否已有类似问题
2. 如果没有，创建一个新的 Issue，包含：
   - 清晰的问题描述
   - 复现步骤
   - 预期行为 vs 实际行为
   - 环境信息（Python 版本、操作系统、依赖版本）
   - 错误日志或截图（如有）

### 2. 提交代码

#### 开发流程

1. **Fork 仓库**到您的 GitHub 账户
2. **克隆**您 Fork 的仓库到本地：
   ```bash
   git clone https://github.com/<your-username>/icu-bed-inverter.git
   cd icu-bed-inverter
   ```
3. **创建分支**进行开发：
   ```bash
   git checkout -b feature/your-feature-name
   # 或
   git checkout -b fix/your-bug-fix-name
   ```
4. **设置开发环境**：
   ```bash
   python -m venv venv
   source venv/bin/activate  # Linux/macOS
   # 或
   venv\Scripts\activate  # Windows
   pip install -r requirements.txt
   pip install -e .  # 开发模式安装
   ```
5. **编写代码**，确保：
   - 遵循现有代码风格
   - 添加适当的单元测试
   - 更新相关文档
6. **运行测试**：
   ```bash
   pytest tests/ -v
   ```
7. **提交更改**：
   ```bash
   git add .
   git commit -m "feat: 添加您的新功能"
   # 或
   git commit -m "fix: 修复某个问题"
   ```
8. **推送分支**：
   ```bash
   git push origin feature/your-feature-name
   ```
9. **创建 Pull Request**

#### Commit 消息规范

请使用语义化的 commit 消息：

```
feat: 新功能
fix: Bug 修复
docs: 文档变更
style: 代码格式（不影响功能）
refactor: 重构（既不修复也不添加功能）
perf: 性能优化
test: 测试相关
chore: 构建/工具变更
```

示例：
```
feat: 添加急诊-ICU联动分析模块
fix: 修复CP-SAT求解器UNBOUNDED状态误判
docs: 完善INSTALLATION.md安装指南
```

### 3. 代码规范

#### Python 代码风格

- 遵循 PEP 8 规范
- 使用 ruff 进行代码检查：
  ```bash
  ruff check src/
  ```
- 使用 black 进行格式化：
  ```bash
  black src/
  ```
- 使用 mypy 进行类型检查：
  ```bash
  mypy src/
  ```

#### 命名规范

- 类名：`PascalCase`（如 `ConstraintModel`）
- 函数/方法名：`snake_case`（如 `solve()`）
- 常量：`UPPER_SNAKE_CASE`（如 `MAX_BEDS`）
- 私有成员：以 `_` 开头（如 `_internal_method()`）

#### 文档要求

- 所有公共类和函数需要 docstring
- docstring 使用中文描述（项目主要面向中文用户）
- 复杂算法应在 docstring 中说明

### 4. 测试要求

- 新功能必须包含单元测试
- Bug 修复必须包含回归测试
- 测试覆盖率不应低于当前水平（59%）
- 运行完整测试：
  ```bash
  pytest tests/ -v --cov=src --cov-report=term-missing
  ```

### 5. 文档更新

如果您的更改涉及：

- **新功能**：更新 README.md
- **API 变更**：更新 docs/ARCHITECTURE.md
- **算法变更**：更新 docs/ALGORITHM.md
- **安装问题**：更新 docs/INSTALLATION.md

## 项目结构

```
src/
├── __init__.py           # 包初始化
├── data_loader.py        # 数据加载器
├── stats.py              # 统计模块
├── constraint_model.py   # 约束模型
├── solver.py             # 求解器
├── scenario_generator.py # 场景生成器
├── result_processor.py   # 结果处理器
├── visualizer.py         # 可视化
├── html_report.py        # HTML报告
├── csv_exporter.py       # CSV导出
├── cli.py                # CLI程序
├── terminal_output.py    # 终端输出
├── main.py               # 主入口
├── error_handler.py      # 错误处理
├── emergency_queue.py    # 急诊队列分析
├── benchmark.py          # 基准测试
├── config.py             # 配置管理
├── i18n.py               # 国际化
└── synthetic_data.py     # 合成数据生成
```

## Pull Request 审核

提交 PR 后，项目维护者会审核您的代码。审核可能包括：

- 代码质量和风格
- 测试覆盖率
- 文档完整性
- 边界情况处理
- 性能影响

请耐心等待审核结果，如有需要会根据反馈进行修改。

## 许可证

通过贡献代码，您同意将您的作品按照项目的 MIT 许可证发布。

## 问题与帮助

如果您在贡献过程中遇到问题：

1. 在 GitHub Issues 中搜索
2. 创建新的 Issue 描述您的问题
3. 可以通过微信（项目维护者）联系

再次感谢您的贡献！
