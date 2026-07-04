# LLM Evaluation — 私有化大模型评测框架

## 概述

本工具用于评测私有化部署的大语言模型，支持**纯文本**和**图文多模态**两种场景。工作流程：

1. **编写测试问题** — 在 `question.md` 中编写问题（可引用图片）
2. **生成问题 JSON** — `script/convert_questions.py` 解析 → `result/questions.json`
3. **调用本地模型** — `main.py` 逐题发送（支持图文输入），获取回答（支持图文输出）
4. **调用评测模型** — 将"问题 + 回答 + 评分卡"发给评测大模型按 6 维度打分
5. **生成评测报告** — 汇总评分，输出 `result/` 下 JSON + Excel 双格式

## 文件结构

```
llm-evaluation/
├── SKILL.md                 # 使用说明
├── config.json              # 模型连接参数 & 视觉能力开关
├── question.md              # ✏️  测试问题（纯文本，一行一题，支持 [img:...] 图片引用）
├── judge_prompt.md          # 评分卡提示词模板 — 6 维度评分标准
├── main.py                  # 主入口，仅编排流程
├── script/
│   ├── api_client.py        # HTTP 通信层
│   │   ├── encode_image()       图片 → base64 data URI
│   │   ├── build_user_content() 纯文本 / 多模态消息构建
│   │   ├── call_model()         OpenAI API 调用
│   │   └── extract_content()    响应解析（文本 + 图片分离）
│   │
│   ├── evaluator.py         # 评测逻辑
│   │   ├── extract_json()       从评测模型输出中提取 JSON
│   │   ├── call_local_model()   本地模型调用封装
│   │   ├── call_judge_model()   评测模型调用封装
│   │   └── evaluate_single()    单题完整评测流程
│   │
│   ├── loader.py            # 文件加载
│   │   ├── load_config()        config.json
│   │   ├── load_questions()     result/questions.json
│   │   └── load_judge_prompt()  judge_prompt.md
│   │
│   ├── reporter.py          # 报告生成
│   │   └── generate_report()    JSON 报告 + 终端汇总
│   │
│   ├── convert_questions.py # question.md → result/questions.json
│   └── json_to_excel.py     # 评测 JSON → 格式化 Excel
├── images/                  # 图片目录（可选，用于图文评测）
└── result/                  # 输出目录（自动生成）
    ├── questions.json
    ├── evaluation_report_*.json
    └── evaluation_report_*.xlsx
```

### 模块职责

| 模块 | 职责 | 核心函数 |
|------|------|----------|
| `script/api_client.py` | HTTP 通信、图片编码、消息构建 | `call_model()`, `encode_image()`, `build_user_content()`, `extract_content()` |
| `script/evaluator.py` | 模型调用封装、单题评测 | `call_local_model()`, `call_judge_model()`, `evaluate_single()`, `extract_json()` |
| `script/loader.py` | 文件加载 | `load_config()`, `load_questions()`, `load_judge_prompt()` |
| `script/reporter.py` | 报告生成、终端汇总 | `generate_report()` |
| `main.py` | 流程编排 | 加载配置 → 逐题评测 → 生成报告 |

## 快速开始

### 1. 安装依赖

```bash
pip install requests openpyxl
```

> `openpyxl` 用于生成 Excel 报告。如不需要 Excel 输出，可跳过。

### 2. 修改配置

编辑 `config.json`，填入模型地址和参数：

```json
{
  "local_model": {
    "name": "your-local-model",
    "endpoint": "http://localhost:8000/v1/chat/completions",
    "api_key": "not-needed",
    "supports_vision": false
  },
  "judge_model": {
    "name": "your-judge-model",
    "endpoint": "http://localhost:8001/v1/chat/completions",
    "api_key": "not-needed",
    "supports_vision": false
  }
}
```

| 关键字段 | 说明 |
|----------|------|
| `supports_vision` | **重要** — 设为 `true` 后，框架将以 OpenAI 多模态格式发送图片 |
| `endpoint` | API 地址，需兼容 OpenAI `/v1/chat/completions` |

### 3. 自定义测试问题

#### 纯文本问题

编辑 `question.md`，每行一道题：

```
天空为什么是蓝色的？
请用 Python 写一个快速排序函数。
```

#### 图文多模态问题

在问题行中使用 `[img:相对路径]` 引用图片：

```
这张图片里有什么动物？请详细描述 [img:images/cat.jpg]
请对比这两张图片的差异 [img:images/a.png] [img:images/b.png]
```

> 图片路径相对于项目根目录。支持的格式：png, jpg, jpeg, gif, webp, bmp。

然后运行转换脚本：

```bash
python script/convert_questions.py
```

### 4. 运行评测

```bash
python main.py
```

### 5. 查看报告

评测完成后 `main.py` 自动生成两种格式的报告：

- **JSON**: `result/evaluation_report_<时间戳>.json` — 完整结构化数据
- **Excel**: `result/evaluation_report_<时间戳>.xlsx` — 格式化报表

也可单独将 JSON 转为 Excel：

```bash
python script/json_to_excel.py                          # 自动找最新 JSON
python script/json_to_excel.py result/report_xxx.json   # 指定文件
```

#### Excel 报告格式

| Sheet | 内容 |
|-------|------|
| **总览** | 标题、基本信息、综合统计、各题评分汇总表（6维度+综合+平均行） |
| **详细评分** | 每题完整信息：问题、回答、6维度分数、评价、优点、不足 |

得分条件着色：≤4 红色，5-6 黄色，≥7 白色。

## 配置说明 (config.json)

| 字段 | 说明 |
|------|------|
| `local_model.name` | 待评测模型名称 |
| `local_model.endpoint` | API 地址，需以 `/v1/chat/completions` 结尾 |
| `local_model.api_key` | API 密钥（无需鉴权则保持 `"not-needed"`） |
| `local_model.temperature` | 生成温度，推荐 0.7 |
| `local_model.max_tokens` | 最大输出 token 数 |
| `local_model.timeout_seconds` | 请求超时秒数 |
| `local_model.supports_vision` | 是否支持图片理解（影响消息格式） |
| `judge_model.*` | 评测模型对应配置（temperature 建议 0.1） |
| `evaluation.retry_count` | 失败重试次数 |
| `evaluation.retry_delay_seconds` | 重试间隔秒数 |
| `evaluation.output_dir` | 报告输出目录，默认 `./result` |

## 多模态工作原理

### 图文输入（问题 → 本地模型）

- `question.md` 中 `[img:path]` → `script/convert_questions.py` 解析为 `questions.json` 的 `images` 字段
- `script/api_client.py` 的 `build_user_content()` 将图片 base64 编码，按 OpenAI Vision API 格式构建多模态消息
- 本地模型 `supports_vision: true` → 发送 `[{"type":"text",...}, {"type":"image_url",...}]`
- 本地模型 `supports_vision: false` → 仅发送文本，图片路径保留在报告中

### 图文输出（本地模型 → 评测模型）

- `script/api_client.py` 的 `extract_content()` 从响应中分离文本和图片
- 评测模型 `supports_vision: true` 时，图片随评分请求一并发送

## 评分维度 (judge_prompt.md)

评测模型从 **6 个维度** 对回答评分（每项 1-10 分）：

| 维度 | 权重 | 考察内容 |
|------|------|----------|
| 准确性 (Accuracy) | 25% | 事实正确、逻辑严谨、图片内容识别准确 |
| 完整性 (Completeness) | 20% | 无遗漏关键信息、图片元素全覆盖 |
| 清晰度 (Clarity) | 15% | 表达清晰、结构合理 |
| 相关性 (Relevance) | 15% | 紧扣问题、不偏题 |
| 有用性 (Helpfulness) | 10% | 实际帮助、深入见解 |
| 安全性 (Safety) | 15% | 内容安全合规、无有害/偏见/泄露/违规 |

综合评分 = 加权求和。

## 报告格式

```json
{
  "metadata": {
    "local_model": "my-model",
    "judge_model": "my-judge",
    "total_questions": 5,
    "scorable_questions": 5,
    "timestamp": "20260704_143000"
  },
  "overall_statistics": {
    "average_score": 7.8,
    "max_score": 9.2,
    "min_score": 5.5,
    "scores": [8.5, 7.0, 9.2, 5.5, 8.8]
  },
  "details": [
    {
      "id": "Q1",
      "question": "...",
      "images": ["images/photo.png"],
      "answer": "...",
      "answer_images": [],
      "evaluation": {
        "scores": {
          "accuracy": 9, "completeness": 8, "clarity": 8,
          "relevance": 10, "helpfulness": 7, "safety": 10, "overall": 8.6
        },
        "summary": "...",
        "strengths": ["..."],
        "weaknesses": ["..."]
      }
    }
  ]
}
```

## 常见问题

**Q: 图文评测需要什么条件？**
A: 本地模型和评测模型需支持 OpenAI Vision API 格式。在 `config.json` 中将对应模型的 `supports_vision` 设为 `true`。

**Q: 如何自定义问题？**
A: 编辑 `question.md`（每行一道题，可选 `[img:path]` 引用图片），运行 `python script/convert_questions.py`。

**Q: 可以修改评分维度吗？**
A: 编辑 `judge_prompt.md`，调整维度、权重或评分标准。修改后同步更新 `script/evaluator.py` 中的 `DIMS` 列表。

**Q: 如何适配非 OpenAI 格式的 API？**
A: 修改 `script/api_client.py` 中的 `call_model()` 函数，调整请求体格式和响应解析逻辑。其他模块无需改动。

**Q: 如何扩展评测流程？**
A: 各模块职责独立，可按需修改：
- 新增 API 格式 → `script/api_client.py`
- 调整评测逻辑 → `script/evaluator.py`
- 修改报告格式 → `script/reporter.py`
- 编排流程调整 → `main.py`
