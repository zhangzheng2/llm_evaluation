"""
报告生成：将评测结果写入 JSON 并打印终端汇总。
"""

import json
import os
from datetime import datetime


def generate_report(results: list, cfg: dict, output_dir: str) -> str:
    """生成评测 JSON 报告，打印终端汇总。返回报告文件路径。"""
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = os.path.join(output_dir, f"evaluation_report_{timestamp}.json")

    # 提取综合分
    overalls = []
    for r in results:
        ev = r.get("evaluation", {})
        if isinstance(ev, dict) and "scores" in ev:
            ov = ev["scores"].get("overall")
            if isinstance(ov, (int, float)):
                overalls.append(ov)

    summary = {
        "metadata": {
            "local_model": cfg["local_model"]["name"],
            "judge_model": cfg["judge_model"]["name"],
            "total_questions": len(results),
            "scorable_questions": len(overalls),
            "timestamp": timestamp,
        },
        "overall_statistics": {
            "average_score": round(sum(overalls) / len(overalls), 1) if overalls else None,
            "max_score": max(overalls) if overalls else None,
            "min_score": min(overalls) if overalls else None,
            "scores": overalls,
        },
        "details": results,
    }

    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    # ── 终端报告 ──
    print(f"\n{'=' * 70}")
    print("📊 评测报告")
    print(f"{'=' * 70}")
    print(f"  本地模型: {cfg['local_model']['name']}")
    print(f"  评测模型: {cfg['judge_model']['name']}")
    print(f"  问题总数: {len(results)} / 有效评分: {len(overalls)}")
    if overalls:
        print(f"  平均得分: {round(sum(overalls) / len(overalls), 1)} / 10")
        print(f"  最高/最低: {max(overalls)} / {min(overalls)}")
        print(f"  各题得分: {overalls}")
    print(f"\n📁 详细报告已保存至: {report_path}")

    return report_path
