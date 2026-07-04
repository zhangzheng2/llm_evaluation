"""
评测流程：调用本地模型 → 调用评测模型 → 返回单题结果。
"""

import json
import os
import time
from datetime import datetime

from script.api_client import build_user_content, call_model, encode_image, extract_content
from script.loader import load_judge_prompt


# 项目根目录（script/ 的父目录）
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 评分维度输出顺序
DIMS = ["accuracy", "completeness", "clarity", "relevance", "helpfulness", "safety"]


# ═══════════════════════════════════════════════════════════
#  JSON 提取
# ═══════════════════════════════════════════════════════════

def extract_json(text: str) -> dict:
    """从文本中提取 JSON 对象，兼容 markdown 代码块包裹。"""
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines)

    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            pass
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"error": "JSON parse failed", "raw": text[:500]}


# ═══════════════════════════════════════════════════════════
#  模型调用
# ═══════════════════════════════════════════════════════════

def call_local_model(cfg: dict, question_text: str, images: list[str])\
        -> dict:
    """
    调用本地待评测模型。
    返回 {"text": str, "images": [data_uri,...], "elapsed": float, "success": bool}
    """
    local = cfg["local_model"]
    content = build_user_content(question_text, images, ROOT_DIR)
    messages = [{"role": "user", "content": content}]

    t0 = time.time()
    try:
        resp = call_model(
            endpoint=local["endpoint"], api_key=local["api_key"],
            model_name=local["name"], messages=messages,
            temperature=local["temperature"], max_tokens=local["max_tokens"],
            timeout=local["timeout_seconds"],
        )
        text, imgs = extract_content(resp)
        return {"text": text, "images": imgs, "elapsed": round(time.time() - t0, 2), "success": True}
    except Exception as e:
        return {"text": str(e), "images": [], "elapsed": round(time.time() - t0, 2), "success": False}


def call_judge_model(cfg: dict, question_text: str, question_images: list[str],
                     answer_text: str, answer_images: list[str]) -> dict:
    """
    调用评测大模型对回答评分。支持多模态评测。
    返回 {"evaluation": dict, "elapsed": float, "success": bool}
    """
    judge = cfg["judge_model"]
    template = load_judge_prompt(os.path.join(ROOT_DIR, "judge_prompt.md"))
    prompt_text = template.replace("{question}", question_text)\
                          .replace("{answer}", answer_text)

    if judge.get("supports_vision") and (question_images or answer_images):
        content: list[dict] = [{"type": "text", "text": prompt_text}]
        for img in question_images + answer_images:
            if img.startswith("data:"):
                content.append({"type": "image_url", "image_url": {"url": img}})
            else:
                data_uri = encode_image(img, ROOT_DIR)
                if data_uri:
                    content.append({"type": "image_url", "image_url": {"url": data_uri}})
        messages = [{"role": "user", "content": content}]
    else:
        messages = [{"role": "user", "content": prompt_text}]

    t0 = time.time()
    try:
        resp = call_model(
            endpoint=judge["endpoint"], api_key=judge["api_key"],
            model_name=judge["name"], messages=messages,
            temperature=judge["temperature"], max_tokens=judge["max_tokens"],
            timeout=judge["timeout_seconds"],
        )
        text, _ = extract_content(resp)
        return {"evaluation": extract_json(text), "elapsed": round(time.time() - t0, 2), "success": True}
    except Exception as e:
        return {"evaluation": {"error": str(e)}, "elapsed": round(time.time() - t0, 2), "success": False}


# ═══════════════════════════════════════════════════════════
#  单题评测
# ═══════════════════════════════════════════════════════════

def evaluate_single(cfg: dict, q: dict, index: int, total: int) -> dict:
    """评测单题：调用本地模型 → 调用评测模型 → 返回完整结果。"""
    qid = q.get("id", f"Q{index + 1}")
    question_text = q.get("question", "")
    question_images = q.get("images", [])

    result = {
        "id": qid,
        "question": question_text,
        "images": question_images,
        "timestamp": datetime.now().isoformat(),
    }

    # ── Step 1: 调用本地模型 ──
    print(f"\n{'=' * 60}")
    print(f"[{index + 1}/{total}] {qid}"
          + (f" 🖼️ x{len(question_images)}" if question_images else ""))
    print(f"{'=' * 60}")
    print(f"📝 问题: {question_text[:80]}...")
    for img in question_images:
        print(f"   🖼️  {img}")

    print(f"⏳ 调用本地模型 ({cfg['local_model']['name']})...")
    local_resp = call_local_model(cfg, question_text, question_images)
    result["answer"] = local_resp["text"]
    result["answer_images"] = local_resp["images"]
    result["local_model_elapsed_seconds"] = local_resp["elapsed"]
    result["local_model_success"] = local_resp["success"]

    if local_resp["success"]:
        print(f"✅ 本地模型响应成功 ({local_resp['elapsed']}s)")
        print(f"📄 回答预览: {local_resp['text'][:150]}...")
        if local_resp["images"]:
            print(f"   🖼️  响应含 {len(local_resp['images'])} 张图片")
    else:
        print(f"❌ 本地模型调用失败: {local_resp['text'][:100]}")

    # ── Step 2: 调用评测模型 ──
    print(f"⏳ 调用评测模型 ({cfg['judge_model']['name']})...")
    judge_resp = call_judge_model(
        cfg, question_text, question_images,
        local_resp["text"], local_resp["images"],
    )
    result["evaluation"] = judge_resp["evaluation"]
    result["judge_model_elapsed_seconds"] = judge_resp["elapsed"]
    result["judge_model_success"] = judge_resp["success"]

    ev = judge_resp["evaluation"]
    if judge_resp["success"] and "scores" in ev:
        s = ev["scores"]
        print(f"✅ 评测完成 ({judge_resp['elapsed']}s)")
        parts = [f"{d}={s.get(d)}" for d in DIMS]
        print(f"   " + "  ".join(parts) + f"  综合={s.get('overall')}")
    else:
        print(f"⚠️  评测解析异常: {ev.get('error', str(ev)[:100])}")

    return result
