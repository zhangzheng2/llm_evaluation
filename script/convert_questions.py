#!/usr/bin/env python3
"""
将 question.md 转换为 result/questions.json。

question.md 格式：
  - 每行一道题。空行和 # 开头的注释行会被忽略。
  - 如需附带图片，在行内使用 [img:path/to/image.png] 语法引用图片。
    路径相对于项目根目录。

示例：
  这张图里有什么？ [img:images/cat.jpg]
  请对比以下两张图片的区别 [img:images/a.png] [img:images/b.png]
"""

import json
import os
import re
import sys

# 匹配 [img:相对路径] ，路径不能包含空格
IMG_RE = re.compile(r"\[img:([^\]]+)\]")


def parse_questions(filepath: str) -> list[dict]:
    """读取 question.md，返回 [{"id": ..., "question": ..., "images": [...]}, ...]"""
    with open(filepath, "r", encoding="utf-8") as f:
        lines = f.readlines()

    questions = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        # 提取图片引用
        images = [m.strip() for m in IMG_RE.findall(stripped)]
        # 从问题文本中移除 [img:...] 标记
        text = IMG_RE.sub("", stripped).strip()

        # 图片路径校验
        for img in images:
            if not os.path.splitext(img)[1].lower() in (
                ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp",
            ):
                print(f"⚠️  警告: 图片格式可能不支持 — {img}")

        questions.append({"question": text, "images": images})

    if not questions:
        sys.exit("❌ question.md 中没有有效的问题行（空行和 # 注释行会被跳过）")
    return questions


def main() -> None:
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    md_path = os.path.join(root_dir, "question.md")

    if not os.path.exists(md_path):
        sys.exit(f"❌ 未找到 question.md: {md_path}")

    raw = parse_questions(md_path)

    result = []
    for i, item in enumerate(raw):
        entry: dict = {
            "id": f"Q{i + 1}",
            "question": item["question"],
        }
        if item["images"]:
            entry["images"] = item["images"]
        result.append(entry)

    result_dir = os.path.join(root_dir, "result")
    os.makedirs(result_dir, exist_ok=True)
    output_path = os.path.join(result_dir, "questions.json")

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({"questions": result}, f, ensure_ascii=False, indent=2)

    print(f"✅ 已从 question.md 生成 {len(result)} 道题目 → {output_path}")
    for q in result:
        preview = q["question"][:60] + "..." if len(q["question"]) > 60 else q["question"]
        imgs = f" 🖼️ x{len(q['images'])}" if q.get("images") else ""
        print(f"   {q['id']}  {preview}{imgs}")


if __name__ == "__main__":
    main()
