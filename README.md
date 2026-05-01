# Code Audit Daily

基于 AI 的每日自动化代码审计工具，自动扫描 Git 仓库、分析代码质量、生成专业报告。

## 核心功能

- **自动扫描** — 扫描指定目录下所有 Git 仓库，检测 24 小时内的代码变更
- **AI 分析** — 通过 DeepSeek API 从安全性、代码冗长度、潜在 Bug 三个维度分析代码
- **智能节流** — 单文件改动超过 200 行时自动切换为 diff 分析，节省 API 用量
- **本地缓存** — 使用 SQLite 存储审计结果，按日去重，支持 --force 重新分析
- **Markdown 报告** — 自动生成带评分、问题表格、改进建议的专业报告
- **增量运行** — 当日已分析的仓库自动跳过，适合定时任务每日执行

## 安装

```bash
git clone https://github.com/begonia-474/code-audit-daily.git
cd code-audit-daily
pip install -e .
```

需要 Python 3.8+ 和 `openai` 包（安装时自动处理）。

## 配置

设置 DeepSeek API Key 为环境变量：

```bash
export DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

API Key 可在 [DeepSeek 平台](https://platform.deepseek.com/) 获取。

## 使用

### 扫描分析

```bash
# 扫描 ~/projects 下所有仓库（默认目录）
code-audit-daily scan

# 扫描指定目录
code-audit-daily scan --dir /path/to/projects

# 强制重新分析（忽略缓存）
code-audit-daily scan --force

# 查看详细日志
code-audit-daily scan --verbose
```

### 生成报告

```bash
# 输出到终端
code-audit-daily report

# 保存为 Markdown 文件
code-audit-daily report -o ./audit-report-$(date +%F).md

# 查看指定日期的历史报告
code-audit-daily report --date 2026-05-01

# 只查看某个仓库的报告
code-audit-daily report --filter yolov8
```

## 报告示例

```
# Code Audit Report — 2026-05-02

## 概览 Summary

| 指标       | 数值                |
|------------|---------------------|
| 仓库数     | 1                   |
| 审查文件数 | 9                   |
| 平均得分   | 65.6/100 (C 及格)   |
| 发现的问题 | 4 个                |

## 仓库概览 Repositories Overview

| 仓库   | 文件数 | 平均分 | 最低分 | 最高分 |
|--------|--------|--------|--------|--------|
| yolov8 | 9      | 65.6   | 0      | 100    |

## yolov8 — 66/100

### .gitignore

[#########.] 90/100  |  Grade: A (优秀)

#### 发现的问题 Issues

| 严重程度 | 类型 | 描述 |
|----------|------|------|
| [LOW] low | bug | uploads/results 目录未在版本控制中，启动时可能缺失 |

**改进建议:**

> 确保在运行脚本开始时自动创建这些需要的目录。
```

## 每日自动化

```bash
# Linux / macOS — 添加到 crontab
0 8 * * * export DEEPSEEK_API_KEY=sk-... && \
  code-audit-daily scan && \
  code-audit-daily report -o ~/reports/$(date +\%F).md

# Windows — 使用任务计划程序，执行：
set DEEPSEEK_API_KEY=sk-...
code-audit-daily scan
code-audit-daily report -o %USERPROFILE%\reports\%DATE%.md
```

## 项目结构

```
code-audit-daily/
├── code_audit_daily/
│   ├── __init__.py      # 包信息
│   ├── __main__.py      # python -m 入口
│   ├── cli.py           # CLI 参数解析、工作流编排
│   ├── scanner.py       # Git 仓库扫描与 diff 提取
│   ├── analyzer.py      # DeepSeek API 调用与 JSON 解析
│   ├── storage.py       # SQLite 持久化
│   └── reporter.py      # Markdown 报告生成
├── requirements.txt
└── setup.py
```

## 技术栈

- **Python 3.8+** — 运行时
- **DeepSeek API** — AI 代码分析（OpenAI 兼容接口）
- **SQLite** — 本地结果缓存
- **openai** — API 客户端库

## License

MIT
