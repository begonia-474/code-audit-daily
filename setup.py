from setuptools import setup, find_packages

setup(
    name="code-audit-daily",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "openai>=1.0.0",
    ],
    entry_points={
        "console_scripts": [
            "code-audit-daily=code_audit_daily.cli:main",
        ],
    },
    python_requires=">=3.8",
    author="code-audit-daily",
    description="Daily code audit tool powered by DeepSeek API",
)
