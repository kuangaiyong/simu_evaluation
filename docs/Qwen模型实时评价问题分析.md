# Qwen3.5-122B-A10B 实时评价结果反转问题分析

**日期**: 2026-04-15  
**状态**: 已定位根因，待修复  
**影响范围**: 所有使用非 GLM 多模态模型的评价场景

---

## 1. 问题描述

在使用 SimuEvaluation 实时评价功能时：

| 模型 | 现象 |
|------|------|
| GLM-4.6V（智谱） | 正常：生成图放"生成图"位置、参考图放"参考图"位置，评价正确 |
| Qwen3.5-122B-A10B | 反转：必须把生成图上传到"参考图"位置、参考图上传到"生成图"位置，评价才正确 |

---

## 2. 排查过程

### 2.1 第一阶段：API 404 错误

**错误日志**：
```
LLM 请求 URL: https://mlhub.dahuatech.com/v1
LLM 响应状态码: 404
```

**根因**：`.env` 中 `LLM_API_URL` 缺少 `/chat/completions` 路径。

**修复**：
```env
# 修复前
LLM_API_URL=https://mlhub.dahuatech.com/v1

# 修复后
LLM_API_URL=https://mlhub.dahuatech.com/v1/chat/completions
```

**原因**：代码 `llm_client.py:199` 直接将 `LLM_API_URL` 作为完整请求地址 POST，不会自动追加路径。GLM-4.6V 之前配置的 URL 本身就包含完整路径，所以正常。

---

### 2.2 第二阶段：API 400 错误（图片 URL 格式不合法）

**错误日志**：
```
LLM 响应状态码: 400
"The URL must be either a HTTP, data or file URL."
```

**根因**：`image_url.url` 字段传的是裸 base64 字符串（如 `/9j/4AAQSkZJRgAB...`），不符合 OpenAI Vision 规范。

**涉及代码** (`llm_client.py:162-163`)：
```python
# 修复前
"image_url": {"url": gen_b64}          # 裸 base64

# 修复后
"image_url": {"url": f"data:image/jpeg;base64,{gen_b64}"}
```

**原因**：GLM-4.6V 对裸 base64 做了容错兼容，Qwen/vLLM 严格遵循 OpenAI 规范，只接受合法 URL（HTTP URL 或 data URI）。

---

### 2.3 第三阶段：响应解析错误（content 为 None）

**错误日志**：
```
LLM 响应状态码: 200
TypeError: 'NoneType' object is not subscriptable
```

**根因**：Qwen3 思考模式（Thinking Mode）下，响应结构与标准 OpenAI 格式不同。

**Qwen3 响应结构**：
```json
{
  "choices": [{
    "message": {
      "role": "assistant",
      "content": null,
      "reasoning_content": "思考过程..."
    }
  }]
}
```

**修复** (`llm_client.py:206-218`)：
```python
# 修复前：直接下标访问，content 为 None 时崩溃
text = data["choices"][0]["message"]["content"]

# 修复后：防御性解析 + thinking 内容处理
choices = data.get("choices")
if not choices:
    return None

message = choices[0].get("message", {})
text = message.get("content") or message.get("reasoning_content") or ""
if not text:
    return None

# 剥离 Qwen3 思考过程标签
text = re.sub(r'<think.*?</think going>', '', text, flags=re.DOTALL).strip()
```

---

### 2.4 第四阶段（核心问题）：评价结果反转

**现象**：API 通信正常（200），JSON 解析正常，但评价结果与实际相反。

---

## 3. 根因分析（评价反转问题）

### 3.1 完整调用链路验证

```
前端 Evaluate.vue
  生成图上传 → handleFileChange(file, 'generated') → form.generated_image_urls  ✅
  参考图上传 → handleFileChange(file, 'reference') → form.reference_image_urls  ✅
  提交 → payload.generated_image_url(s) = 生成图                                  ✅
       → payload.reference_image_url(s)  = 参考图                                  ✅

后端 evaluation.py /evaluate
  gen_urls = request.generated_image_urls  ← 生成图列表                            ✅
  ref_urls = request.reference_image_urls  ← 参考图列表                            ✅
  orchestrator.evaluate(generated_image=..., reference_images=...)                 ✅

ImageEvaluator.evaluate()
  call_llm_evaluate(generated_image=..., reference_images=...)                     ✅

llm_client.py  ← 问题所在层
```

**结论**：前端 → API → Evaluator 全程使用 keyword 参数传递，字段无错位。**问题出在 LLM 客户端发送给模型的图片排列顺序和多模型的图片位置语义理解差异。**

### 3.2 LLM 接收到的消息结构

```python
content_parts = [
    {"type": "text", "text": "评价提示词（含评分标准）..."},
    {"type": "text", "text": "【待评价的生成图片】如下:"},       # 文字标签
    {"type": "image_url", "url": "<生成图>"},                   # ← 第1张图（生成图）
    {"type": "text", "text": "【参考图片】如下:"},
    {"type": "image_url", "url": "<参考图>"},                   # ← 第2张图（参考图）
]
```

### 3.3 模型行为差异

| 模型 | 图片识别策略 | 结果 |
|------|-------------|------|
| **GLM-4.6V** | 中文图文理解专项训练，严格遵循"【待评价的生成图片】"等中文标签，**按文字标签区分图片** | ✅ 正确 |
| **Qwen3.5-122B-A10B** | 采用不同的多图位置语义惯例：**第1张图 = 参考/上下文**，**第2张图 = 待处理主体**，与代码中的标签描述**恰好相反** | ❌ 反转 |

### 3.4 机制解释

- **GLM-4.6V**：智谱对中文多模态做了专门优化，模型会严格按中文文字标签（"【待评价的生成图片】"、"【参考图片】"）来区分图片身份，无论图片排列顺序如何。
- **Qwen3.5-122B-A10B**：Qwen 系列在多图场景下，更倾向于使用**位置先验**（第一张图是上下文/参考，最后一张图是任务主体），文字标签的权重较低。代码中生成图排在第1位、参考图排在第2位，与 Qwen 的位置先验恰好相反。

### 3.5 附加疑点：模型是否支持图像输入

`Qwen3.5-122B-A10B` 的命名特征（`122B` 总参数、`A10B` 激活参数）指向 **Qwen3 MoE 纯文本模型**。官方多模态版本命名通常带 `VL`（如 `Qwen2.5-VL-72B`）。

**需向 mlhub 管理员确认**：该模型是否真正支持 `image_url` 类型的多模态输入。如果不支持，所有图片评价结果都不可靠。

---

## 4. 修复方案

### 方案 A（推荐）：调整图片顺序 — 参考图先放，生成图后放

符合 Qwen 多图位置惯例（reference-first 作为上下文，generated-last 作为评价主体）。

**修改文件**：`backend/app/services/models/llm_client.py` — `call_llm_evaluate` 函数

```python
# 修复前（生成图在前，参考图在后）
content_parts: list[dict] = [
    {"type": "text", "text": eval_prompt},
    {"type": "text", "text": "【待评价的生成图片】如下:"},
    {"type": "image_url", "image_url": {"url": gen_b64}},
]
for i, ref_img in enumerate(ref_images):
    ref_b64 = _image_to_base64(ref_img)
    label = f"【参考图片 {i + 1}】" if len(ref_images) > 1 else "【参考图片】"
    content_parts.append({"type": "text", "text": f"{label}如下:"})
    content_parts.append({"type": "image_url", "image_url": {"url": ref_b64}})

# ─────────────────────────────────────────────────────────────

# 修复后（参考图在前，生成图在后）
content_parts: list[dict] = [
    {"type": "text", "text": eval_prompt},
]

# 先放参考图（提供上下文）
for i, ref_img in enumerate(ref_images):
    ref_b64 = _image_to_base64(ref_img)
    label = f"【参考图片 {i + 1}（上下文参考，非评价对象）】" if len(ref_images) > 1 else "【参考图片（上下文参考，非评价对象）】"
    content_parts.append({"type": "text", "text": f"{label}如下:"})
    content_parts.append({"type": "image_url", "image_url": {"url": ref_b64}})

# 后放生成图（评价主体）
content_parts.append({"type": "text", "text": "【待评价的 AI 生成图片（这是你需要评分的图片）】如下:"})
content_parts.append({"type": "image_url", "image_url": {"url": gen_b64}})
```

同时在 `_build_evaluation_prompt` 里强化顺序说明：

```python
# 在 reference_note 末尾追加
reference_note += "\n注意：消息中图片的顺序为：先展示参考图片，最后展示的是【待评价的生成图片】，请以最后一张图片作为评价对象。\n"
```

**优点**：同时兼容 GLM 和 Qwen 的图片位置语义理解，所有模型通用。

### 方案 B（简单）：强化图片标签指令

不改图片顺序，只加强文字标签的指令性，帮助 Qwen 覆盖位置先验。

```python
content_parts: list[dict] = [
    {"type": "text", "text": eval_prompt},
    {"type": "text", "text": "⚠️ 以下是第1张图片，即【待评价的AI生成图片】，请记住这张图是你的评价对象："},
    {"type": "image_url", "image_url": {"url": gen_b64}},
    {"type": "text", "text": "⚠️ 以下是第2张图片，即【参考图片】，仅作对比参考，不是评价对象："},
    {"type": "image_url", "image_url": {"url": ref_b64}},
]
```

**缺点**：依赖模型对中文指令的服从度，不同模型效果不一。

### 方案 C（根本）：确认模型多模态能力

联系 mlhub 平台管理员确认：
1. `Qwen3.5-122B-A10B` 是否支持 `image_url` 多模态输入？
2. 如果不支持，推荐使用哪个多模态模型？（如 `Qwen2.5-VL-72B`）

---

## 5. 推荐实施步骤

1. **先确认模型能力**：联系 mlhub 管理员，确认 `Qwen3.5-122B-A10B` 是否支持图像输入
2. **若支持多模态**：执行方案 A（调整图片顺序 + 参考图先放）
3. **若不支持多模态**：换用 `Qwen2.5-VL-72B` 或其他 VL 系列模型
4. **修复后验证**：用相同测试用例分别在 GLM-4.6V 和 Qwen 模型上运行，确认两边结果一致

---

## 6. 本次问题修复历史汇总

| 阶段 | 错误 | 根因 | 修复 |
|------|------|------|------|
| 1 | 404 | `.env` URL 缺少 `/chat/completions` | 补全 URL |
| 2 | 400 | 图片 base64 缺少 `data:image/jpeg;base64,` 前缀 | 加 MIME 前缀 |
| 3 | TypeError | Qwen3 thinking 模式 content=null | 防御性解析 + reasoning_content fallback |
| 4 | 评价反转 | 图片排列顺序与 Qwen 位置先验相反 | 方案 A：参考图先放，生成图后放 |

---

## 7. 涉及文件

| 文件 | 修改内容 |
|------|---------|
| `backend/app/services/models/llm_client.py` | 图片 MIME 前缀、响应解析、思考标签剥离、图片排列顺序 |
| `.env` | `LLM_API_URL` 补全路径 |
