"""Setup configuration for referral-anomaly-detector package."""

from setuptools import setup, find_packages

setup(
    name="referral-anomaly-detector",
    version="0.1.0",
    description="医联体转诊异常行为图检测器 - 用图论建模医联体内真实转诊有向图，自动发现四类异常",
    author="ChaosForge",
    author_email="chaosforge@example.com",
    packages=find_packages(),
    install_requires=[
        "networkx>=3.0",
        "rich>=13.0.0",
        "pandas>=2.0.0",
        "jinja2>=3.0.0",
        "pyvis>=0.3.0",
        "pyyaml>=6.0",
        "click>=8.0.0",
    ],
    entry_points={
        "console_scripts": [
            "referral-anomaly-detector=src.cli.main:main",
        ],
    },
    python_requires=">=3.10",
    classifiers=[
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Operating System :: OS Independent",
    ],
)