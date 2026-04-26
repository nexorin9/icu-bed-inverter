"""
ICU床位需求约束反演优化器 - 安装配置
"""

from setuptools import setup, find_packages
from pathlib import Path

# 读取 README
readme_file = Path(__file__).parent / "README.md"
long_description = readme_file.read_text(encoding="utf-8") if readme_file.exists() else ""

# 读取版本
version_file = Path(__file__).parent / "src" / "__init__.py"
version = "0.1.0"
if version_file.exists():
    for line in version_file.read_text(encoding="utf-8").splitlines():
        if line.startswith("__version__"):
            version = line.split("=")[1].strip().strip('"').strip("'")
            break

setup(
    name="icu-bed-inverter",
    version=version,
    description="ICU床位需求约束反演优化器 - 用OR-Tools CP-SAT求解床位-周转率关系",
    long_description=long_description,
    long_description_content_type="text/markdown",
    author="ICU Bed Optimizer Team",
    python_requires=">=3.8",
    packages=find_packages(),
    package_data={
        "": ["templates/*.html", "data/*"],
    },
    include_package_data=True,
    install_requires=[
        "or-tools>=9.4.0",
        "pulp>=2.7.0",
        "pandas>=2.0.0",
        "openpyxl>=3.1.0",
        "matplotlib>=3.7.0",
        "jinja2>=3.1.0",
        "termcolor>=2.3.0",
        "tabulate>=0.9.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.4.0",
            "pytest-cov>=4.1.0",
            "ruff>=0.1.0",
            "mypy>=1.5.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "icu-bed-inverter=icu-bed-inverter.src.main:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Healthcare Industry",
        "Topic :: Scientific/Engineering :: Medical Science Apps.",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
    keywords="icu bed optimization OR-Tools CP-SAT healthcare hospital",
    url="https://github.com/your-repo/icu-bed-inverter",
    project_urls={
        "Bug Tracker": "https://github.com/your-repo/icu-bed-inverter/issues",
        "Documentation": "https://github.com/your-repo/icu-bed-inverter#readme",
    },
)
