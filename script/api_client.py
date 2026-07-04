"""
API 通信层：HTTP 调用、图片编码、消息构建。

支持 OpenAI 兼容的 /v1/chat/completions 接口，纯文本和多模态两种模式。
"""

import base64
import json
import os

import requests

# ═══════════════════════════════════════════════════════════
#  图片编码
# ═══════════════════════════════════════════════════════════

_MIME_MAP = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".gif": "image/gif", ".webp": "image/webp", ".bmp": "image/bmp",
}


def encode_image(image_path: str, root_dir: str) -> str | None:
    """将图片文件编码为 base64 data URI。文件不存在返回 None。"""
    if not os.path.isabs(image_path):
        image_path = os.path.join(root_dir, image_path)
    if not os.path.exists(image_path):
        print(f"  ⚠️  图片不存在: {image_path}")
        return None
    ext = os.path.splitext(image_path)[1].lower()
    mime = _MIME_MAP.get(ext, "image/png")
    with open(image_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


# ═══════════════════════════════════════════════════════════
#  消息构建
# ═══════════════════════════════════════════════════════════

def build_user_content(question_text: str, images: list[str],
                       root_dir: str) -> str | list[dict]:
    """
    构建用户消息的 content 字段。
    - 无图片：返回纯文本字符串
    - 有图片：返回 OpenAI Vision 格式列表
    """
    if not images:
        return question_text
    content: list[dict] = [{"type": "text", "text": question_text}]
    for img in images:
        data_uri = encode_image(img, root_dir)
        if data_uri:
            content.append({"type": "image_url", "image_url": {"url": data_uri}})
    return content


# ═══════════════════════════════════════════════════════════
#  HTTP 调用
# ═══════════════════════════════════════════════════════════

def _headers(api_key: str) -> dict:
    h = {"Content-Type": "application/json"}
    if api_key and api_key != "not-needed":
        h["Authorization"] = f"Bearer {api_key}"
    return h


def call_model(
    endpoint: str,
    api_key: str,
    model_name: str,
    messages: list[dict],
    temperature: float,
    max_tokens: int,
    timeout: int,
) -> dict:
    """
    调用 OpenAI 兼容 API。返回完整响应 JSON。失败抛出 RuntimeError。
    """
    payload = {
        "model": model_name,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    resp = requests.post(
        endpoint, headers=_headers(api_key), json=payload, timeout=timeout,
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"API 返回错误 (status={resp.status_code}): {resp.text[:500]}")
    return resp.json()


# ═══════════════════════════════════════════════════════════
#  响应解析
# ═══════════════════════════════════════════════════════════

def extract_content(response: dict) -> tuple[str, list[str]]:
    """
    从 API 响应中提取 (文本, [图片 data URI 列表])。
    兼容纯文本和多模态两种响应格式。
    """
    try:
        msg = response["choices"][0]["message"]
    except (KeyError, IndexError, TypeError) as e:
        raise RuntimeError(
            f"无法解析 API 响应: {json.dumps(response, ensure_ascii=False)[:500]}"
        ) from e

    content = msg.get("content", "")

    if isinstance(content, str):
        return content, []

    if isinstance(content, list):
        texts, images = [], []
        for part in content:
            if isinstance(part, dict):
                if part.get("type") == "text":
                    texts.append(part.get("text", ""))
                elif part.get("type") == "image_url":
                    url = part.get("image_url", {}).get("url", "")
                    if url:
                        images.append(url)
        return "\n".join(texts), images

    return str(content), []
