"""
文件加载：config.json、questions.json、judge_prompt.md。
"""

import json
import os
import sys


def load_config(path: str) -> dict:
    """加载 config.json，不存在则退出。"""
    if not os.path.exists(path):
        sys.exit(f"❌ 配置文件不存在: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_questions(path: str) -> list[dict]:
    """加载 questions.json，返回问题列表。"""
    if not os.path.exists(path):
        sys.exit(f"❌ 问题文件不存在: {path}")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    questions = data.get("questions", [])
    if not questions:
        sys.exit("❌ 问题文件为空或格式错误")
    return questions


def load_judge_prompt(path: str) -> str:
    """加载评分卡模板，不存在则退出。"""
    if not os.path.exists(path):
        sys.exit(f"❌ 评分卡文件不存在: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return f.read()
