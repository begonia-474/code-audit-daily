"""Generate Markdown reports from audit data."""

import json
import logging
from datetime import date
from typing import Dict, List

from code_audit_daily.storage import get_repo_stats, get_today_audits

logger = logging.getLogger(__name__)

SEVERITY_LABEL = {"high": "[HIGH]", "medium": "[MED]", "low": "[LOW]"}


def _severity_sort_key(issue: Dict) -> int:
    return {"high": 0, "medium": 1, "low": 2}.get(issue.get("severity", "low"), 3)


def _score_bar(score: int) -> str:
    """Generate a simple text bar for a score."""
    filled = max(1, score // 10)
    empty = 10 - filled
    bar = "#" * filled + "." * empty
    return f"[{bar}] {score}/100"


def _grade(score: int) -> str:
    if score >= 90:
        return "A (优秀)"
    if score >= 80:
        return "B (良好)"
    if score >= 60:
        return "C (及格)"
    return "D (需改进)"


def generate_report(
    conn,
    audit_date: str = None,
    repo_filter: str = None,
) -> str:
    """Generate a Markdown report for the given date."""
    if audit_date is None:
        audit_date = date.today().isoformat()

    stats = get_repo_stats(conn, audit_date)
    audits = get_today_audits(conn, audit_date)

    if repo_filter:
        stats = [s for s in stats if repo_filter.lower() in s["repo_name"].lower()]
        audits = [a for a in audits if repo_filter.lower() in a["repo_name"].lower()]

    if not audits:
        return f"# Code Audit Report - {audit_date}\n\n*No audit data found for this date.*\n"

    # Header
    total_scores = [a["score"] for a in audits if a["score"] is not None]
    avg_score = sum(total_scores) / len(total_scores) if total_scores else 0
    total_issues = sum(
        len(json.loads(a["issues"])) for a in audits if a["issues"]
    )

    lines = [
        f"# Code Audit Report — {audit_date}",
        "",
        "## 概览 Summary",
        "",
        f"| 指标 | 数值 |",
        f"|------|------|",
        f"| 仓库数 | {len(stats)} |",
        f"| 审查文件数 | {len(audits)} |",
        f"| 平均得分 | {avg_score:.1f}/100 ({_grade(int(avg_score))}) |",
        f"| 发现的问题 | {total_issues} 个 |",
        "",
    ]

    # Per-repo stats
    if stats:
        lines.append("## 仓库概览 Repositories Overview")
        lines.append("")
        lines.append("| 仓库 | 文件数 | 平均分 | 最低分 | 最高分 |")
        lines.append("|------|--------|--------|--------|--------|")
        for s in stats:
            lines.append(
                f"| {s['repo_name']} | {s['file_count']} | "
                f"{s['avg_score']} | {s['min_score']} | {s['max_score']} |"
            )
        lines.append("")

    # Group audits by repo
    by_repo: Dict[str, List] = {}
    for a in audits:
        by_repo.setdefault(a["repo_name"], []).append(a)

    for repo_name, repo_audits in by_repo.items():
        lines.append(f"---")
        lines.append("")
        repo_avg = sum(a["score"] for a in repo_audits if a["score"] is not None)
        repo_count = sum(1 for a in repo_audits if a["score"] is not None)
        repo_avg_score = repo_avg / repo_count if repo_count else 0
        lines.append(f"## {repo_name} — {repo_avg_score:.0f}/100")
        lines.append("")

        for audit in sorted(repo_audits, key=lambda x: x["score"] or 0):
            score = audit["score"] or 0
            lines.append(f"### {audit['file_path']}")
            lines.append("")
            lines.append(f"{_score_bar(score)}  |  Grade: {_grade(score)}")
            lines.append("")

            issues_raw = audit["issues"]
            try:
                issues = json.loads(issues_raw) if isinstance(issues_raw, str) else issues_raw
            except (json.JSONDecodeError, TypeError):
                issues = []

            if issues:
                sorted_issues = sorted(issues, key=_severity_sort_key)
                lines.append("#### 发现的问题 Issues")
                lines.append("")
                lines.append("| 严重程度 | 类型 | 描述 |")
                lines.append("|----------|------|------|")
                for issue in sorted_issues:
                    sev = issue.get("severity", "low")
                    icon = SEVERITY_LABEL.get(sev, "[???]")
                    lines.append(
                        f"| {icon} {sev} | {issue.get('type', 'unknown')} | "
                        f"{issue.get('description', '')} |"
                    )
                lines.append("")

            suggestion = audit["suggestion"]
            if suggestion:
                lines.append("**改进建议:**")
                lines.append("")
                # Ensure suggestion is on a new line after the bold text
                lines.append(f"> {suggestion}")
                lines.append("")
                lines.append("")

    return "\n".join(lines)
