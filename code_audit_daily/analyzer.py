"""Analyze code using DeepSeek API via OpenAI-compatible interface."""

import json
import logging
import os
from typing import Dict, Optional

from openai import OpenAI

logger = logging.getLogger(__name__)

ANALYSIS_PROMPT = """你是一个代码审计专家。请从以下三个维度分析提供的代码：

1. 安全性：是否存在 SQL 注入、XSS、命令注入、敏感信息泄露、不安全的认证授权等安全问题
2. 代码冗长度：是否有重复代码、过度复杂的逻辑、不必要的抽象、可简化的表达式
3. 潜在 Bug：是否存在空指针、资源泄露、并发问题、边界条件错误、类型错误等

请以 JSON 格式输出（不要包含其他内容）：
{"score": 0-100, "issues": [{"severity": "high|medium|low", "type": "security|redundancy|bug", "description": "问题描述"}], "suggestion": "改进建议"}

其中 score 代表代码质量评分，越高越好。

以下是需要分析的代码：
```"""


def get_client() -> Optional[OpenAI]:
    """Create an OpenAI-compatible client using the DEEPSEEK_API_KEY env var."""
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        logger.error("DEEPSEEK_API_KEY environment variable is not set")
        return None
    return OpenAI(
        api_key=api_key,
        base_url="https://api.deepseek.com/v1",
    )


def analyze_code(client: OpenAI, file_path: str, content: str) -> Optional[Dict]:
    """Send code to DeepSeek API for analysis.

    Returns parsed JSON result or None on failure.
    """
    prompt = ANALYSIS_PROMPT + content + "\n```"

    try:
        response = client.chat.completions.create(
            model="deepseek-v4-flash",
            max_tokens=1024,
            temperature=0.1,
            messages=[{"role": "user", "content": prompt}],
        )
    except Exception as e:
        logger.error("DeepSeek API call failed for %s: %s", file_path, e)
        return None

    try:
        text = response.choices[0].message.content
        result = _extract_json(text)
        if result is None:
            logger.warning("Could not parse JSON from DeepSeek response for %s", file_path)
            return None
        return result
    except (IndexError, KeyError, json.JSONDecodeError) as e:
        logger.error("Failed to parse DeepSeek response for %s: %s", file_path, e)
        return None


def _extract_json(text: str) -> Optional[Dict]:
    """Extract JSON object from text, handling markdown fences."""
    if "```json" in text:
        start = text.index("```json") + 7
        end = text.index("```", start) if "```" in text[start:] else len(text)
        text = text[start:end].strip()
    elif "```" in text:
        start = text.index("```") + 3
        end = text.index("```", start) if "```" in text[start:] else len(text)
        text = text[start:end].strip()

    brace_start = text.find("{")
    brace_end = text.rfind("}")
    if brace_start != -1 and brace_end > brace_start:
        text = text[brace_start : brace_end + 1]

    return json.loads(text)
