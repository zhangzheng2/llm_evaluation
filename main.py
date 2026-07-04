#!/usr/bin/env python3
"""
LLM 评测框架（支持图文多模态）
————————————————————————————
1. 加载 result/questions.json（由 script/convert_questions.py 从 question.md 生成）
2. 逐题调用本地大模型（支持图文输入/输出）
3. 将回答交由评测大模型按 6 维度评分卡打分
4. 生成 JSON + Excel 双格式评测报告到 result/
"""

import os
import sys
import time
from datetime import datetime

from script.loader import load_config, load_questions
from script.evaluator import evaluate_single
from script.reporter import generate_report


def main() -> int:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, "config.json")
    questions_path = os.path.join(script_dir, "result", "questions.json")

    if not os.path.exists(questions_path):
        print("❌ 未找到 result/questions.json")
        print("   请先运行: python script/convert_questions.py")
        return 1

    cfg = load_config(config_path)
    questions = load_questions(questions_path)

    print("=" * 60)
    print("🚀 LLM 评测框架")
    print(f"   本地模型: {cfg['local_model']['name']}  ({cfg['local_model']['endpoint']})")
    print(f"   评测模型: {cfg['judge_model']['name']}  ({cfg['judge_model']['endpoint']})")
    print(f"   问题数量: {len(questions)}")
    print("=" * 60)

    results = []
    retry_count = cfg["evaluation"].get("retry_count", 2)
    retry_delay = cfg["evaluation"].get("retry_delay_seconds", 5)

    for i, q in enumerate(questions):
        for attempt in range(retry_count + 1):
            try:
                entry = evaluate_single(cfg, q, i, len(questions))
                results.append(entry)
                break
            except Exception as e:
                if attempt < retry_count:
                    print(f"⚠️  评测失败 (尝试 {attempt + 1}/{retry_count + 1}): {e}")
                    print(f"⏳ {retry_delay}s 后重试...")
                    time.sleep(retry_delay)
                else:
                    print(f"❌ 评测彻底失败: {e}")
                    results.append({
                        "id": q.get("id", f"Q{i + 1}"),
                        "question": q.get("question", ""),
                        "error": str(e),
                        "timestamp": datetime.now().isoformat(),
                    })
        time.sleep(0.5)

    output_dir = cfg["evaluation"].get("output_dir", "./result")
    json_path = generate_report(results, cfg, output_dir)

    # 自动生成 Excel
    try:
        from script.json_to_excel import json_to_excel
        xlsx_path = json_to_excel(json_path)
        print(f"📁 Excel 报告: {xlsx_path}")
    except ImportError:
        print("⚠️  缺少 openpyxl，跳过 Excel 生成。安装: pip install openpyxl")
    except Exception as e:
        print(f"⚠️  Excel 生成失败: {e}")

    print(f"\n✅ 评测完成!")
    return 0 if results else 1


if __name__ == "__main__":
    sys.exit(main())
