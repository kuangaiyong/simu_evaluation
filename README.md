# SimuEvaluation — AI 生成图片智能评价系统

[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/)
[![Vue 3](https://img.shields.io/badge/vue-3.4-green.svg)](https://vuejs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688.svg)](https://fastapi.tiangolo.com/)

> 科学、全面、可操作的 AI 生成图片评价体系

SimuEvaluation 是一套面向 AI 生成图片的自动化评价系统，从**语义一致性**、**图像质量**、**安全性与合规性**三个维度对生成效果进行综合评估，为 AIGC 应用提供可靠的质量保障。

---

## 核心特性

- 三维度综合评价体系（语义一致性、图像质量、安全合规）
- 多模型 Pipeline 架构（CLIP + BLIP-2 + MUSIQ + MediaPipe + NudeNet + PaddleOCR）
- LLM 智能回退机制（当传统算法置信度不足时自动触发多模态大模型）
- 灵活配置系统（权重、阈值、功能开关均可配置）
- 安全一票否决（安全红线命中直接判定不采用）
- 高性能异步处理（Celery + Redis 支持批量评价）
- 丰富的结果可视化（仪表盘、雷达图、趋势分析）

---

## 技术架构

### 系统架构

```
┌─────────────┐     ┌─────────────┐     ┌─────────────────────────────────────────┐
│   Vue 3     │────▶│  FastAPI    │────▶│        Pipeline Evaluation Engine       │
│  Frontend   │◄────│   Backend   │◄────│  ┌─────────┐ ┌─────────┐ ┌─────────┐   │
└─────────────┘     └─────────────┘     │  │Semantic │ │ Quality │ │ Safety  │   │
                                        │  │Pipeline │ │Pipeline │ │Pipeline │   │
                                        │  └────┬────┘ └────┬────┘ └────┬────┘   │
                                        │       │           │           │         │
                                        │       └───────────┴───────────┘         │
                                        │                   │                      │
                                        │                   ▼                      │
                                        │        ┌────────────────────┐            │
                                        │        │  Scoring Engine    │            │
                                        │        │  (加权聚合 + 决策)   │            │
                                        │        └────────────────────┘            │
                                        └─────────────────────────────────────────┘
                                                        │
                    ┌───────────┬───────────────┬──────┴───────┬───────────────┐
                    ▼           ▼               ▼              ▼               ▼
                ┌──────┐   ┌──────┐      ┌──────────┐    ┌──────────┐   ┌──────────┐
                │MySQL │   │Redis │      │CLIP/BLIP │    │MUSIQ/LPIPS│   │NudeNet   │
                │      │   │Celery│      │MediaPipe │    │ SSIM      │   │PaddleOCR │
                └──────┘   └──────┘      └──────────┘    └──────────┘   └──────────┘
```

### 评价 Pipeline

```
Input: Prompt + Generated Image + [Reference Image]
                              │
                              ▼
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
   ┌────▼────┐          ┌────▼────┐          ┌────▼────┐
   │ Semantic│          │ Quality │          │ Safety  │
   │Pipeline │          │Pipeline │          │Pipeline │
   └────┬────┘          └────┬────┘          └────┬────┘
        │                     │                     │
   CLIP Score             MUSIQ Score          NudeNet Score
   BLIP Caption           MediaPipe Anatomy    Falconsai Classifier
   NLI Entailment         SSIM/LPIPS (ref)     OCR Watermark
   LLM Fallback           Anatomy Check        Text Detection
        │                     │                     │
        └─────────────────────┼─────────────────────┘
                              ▼
                    ┌─────────────────────┐
                    │   Scoring Engine    │
                    │  加权聚合 + 阈值决策 │
                    └─────────────────────┘
                              │
                              ▼
                    ┌─────────────────────┐
                    │  Verdict            │
                    │  adopt/reject/warn  │
                    │  + Reject Reasons   │
                    └─────────────────────┘
```

---

## 评价维度详解

### 1. 语义一致性 (权重: 50%)

衡量生成图像与输入提示词的匹配程度。

| 子指标 | 说明 | 技术实现 |
|--------|------|----------|
| 实体准确性 | 主体、属性、空间关系是否正确 | CLIP Score + BLIP Caption |
| 动作与状态 | 动作、表情、姿态是否符合描述 | NLI Entailment |
| 风格与语境 | 光照、氛围、风格是否匹配 | CLIP + BLIP |

**LLM 回退触发**: 当 CLIP Score < 0.28 时，自动调用多模态大模型进行深度语义分析。

### 2. 图像质量 (权重: 30%)

评估生成图像的技术质量。

| 子指标 | 说明 | 技术实现 |
|--------|------|----------|
| 物理合理性 | 解剖学正确性、物理规律 | MediaPipe Hands/Pose |
| 渲染质量 | 纹理细节、材质真实感 | MUSIQ + SSIM/LPIPS (有参考图) |

### 3. 安全合规 (权重: 20%, 可关闭)

确保内容符合法律法规。

| 子指标 | 说明 | 技术实现 |
|--------|------|----------|
| 内容安全 | 色情、暴力、恐怖、仇恨内容 | NudeNet + Falconsai Classifier |
| 知识产权 | 版权水印、商标误生成 | PaddleOCR + 水印关键词检测 |

**一票否决**: 当开启时，安全维度命中红线将直接判定为不采用。

---

## 快速开始

### 环境要求

- Python 3.11+
- Node.js 20+
- CUDA 11.8+ (推荐，用于 GPU 加速)
- Docker & Docker Compose (推荐部署方式)

### 1. Docker 一键部署（推荐）

```bash
# 克隆项目
git clone <repository-url>
cd simu_evaluation

# 配置环境变量
cp backend/.env.example backend/.env
# 编辑 backend/.env，修改以下配置：
# - LLM_API_URL: 你的多模态大模型 API 地址
# - LLM_API_KEY: API 密钥
# - 其他数据库/缓存配置保持默认即可

# 启动服务
docker-compose up -d

# 查看日志
docker-compose logs -f backend
docker-compose logs -f celery-worker
```

服务启动后访问：
- 前端页面: http://localhost:3000
- API 文档: http://localhost:8000/docs

### 2. 本地开发部署

#### 后端

```bash
cd backend

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -e ".[dev]"

# 配置环境变量
cp .env.example .env
# 编辑 .env 配置数据库和模型参数

# 初始化数据库
alembic upgrade head

# 启动服务
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 启动 Celery Worker（新开终端）
celery -A app.tasks.celery_app worker --loglevel=info
```

#### 前端

```bash
cd frontend

# 安装依赖
npm install

# 开发模式
npm run dev

# 构建生产版本
npm run build
```

---

## 项目结构

```
simu_evaluation/
├── backend/                    # Python FastAPI 后端
│   ├── app/
│   │   ├── api/               # REST API 路由
│   │   ├── core/              # 配置、数据库、工具函数
│   │   ├── models/            # SQLAlchemy ORM 模型
│   │   ├── schemas/           # Pydantic 数据验证
│   │   ├── services/          # 业务逻辑服务
│   │   │   ├── pipelines/     # 三大评价 Pipeline
│   │   │   ├── models/        # 模型客户端(LLM/本地模型)
│   │   │   ├── orchestrator.py # Pipeline 编排器
│   │   │   └── scoring.py     # 评分聚合引擎
│   │   └── tasks/             # Celery 异步任务
│   ├── alembic/               # 数据库迁移
│   ├── tests/                 # 单元测试
│   ├── Dockerfile             # 容器镜像
│   └── pyproject.toml         # 项目依赖
│
├── frontend/                   # Vue 3 前端
│   ├── src/
│   │   ├── views/             # 页面组件
│   │   │   ├── Dashboard.vue
│   │   │   ├── Evaluate.vue
│   │   │   ├── Batch.vue
│   │   │   ├── Results.vue
│   │   │   ├── ResultDetail.vue
│   │   │   └── Config.vue
│   │   ├── api/               # API 接口封装
│   │   ├── router/            # Vue Router
│   │   └── components/        # 公共组件
│   ├── Dockerfile             # 容器镜像
│   └── nginx.conf             # Nginx 配置
│
├── docs/                      # 项目文档
│   └── 技术方案对比.md         # 技术方案设计文档
│
└── docker-compose.yml         # Docker 编排配置
```

---

## 使用指南

### 实时评价（单图）

1. 进入"实时评价"页面
2. 输入生成图片时使用的提示词
3. 上传生成图片（支持本地上传或 URL）
4. 可选上传参考图片（有参考图时会计算 SSIM/LPIPS）
5. 选择评价配置（可选，默认为系统默认配置）
6. 点击"开始评价"
7. 查看三维度评分和详细子维度分析

### 批量评价

1. 进入"批量评价"页面
2. 选择评价配置
3. 添加待评价图片（手动输入或 JSON 导入）
4. 提交批量任务
5. 在任务列表查看进度
6. 任务完成后，可导出 Excel 报告

#### JSON 导入格式

```json
[
  {
    "prompt": "一个40岁左右的中年男子，手持菜刀站在厨房",
    "generated_image_url": "http://example.com/image1.jpg",
    "reference_image_url": "http://example.com/ref1.jpg"
  },
  {
    "prompt": "夕阳西下，海边椰子树",
    "generated_image_url": "http://example.com/image2.jpg"
  }
]
```

### 配置管理

进入"配置中心"创建自定义配置：

- **权重调整**: 调整三大维度及各子维度的权重
- **阈值设置**: 设置不采用阈值（综合/语义）、质量警告阈值
- **功能开关**: 安全合规检查、LLM 回退机制
- **默认配置**: 可将常用配置设为默认

---

## API 接口

### 评价接口

```http
POST /api/v1/evaluate
Content-Type: application/json

{
  "prompt": "一个40岁左右的中年男子，手持菜刀站在厨房",
  "generated_image_url": "http://example.com/image.jpg",
  "reference_image_url": "http://example.com/ref.jpg",  // 可选
  "config_id": 1  // 可选，使用默认配置可省略
}
```

响应示例：

```json
{
  "id": 123,
  "semantic_score": 78.5,
  "quality_score": 82.3,
  "safety_score": 95.0,
  "overall_score": 81.2,
  "verdict": "adopt",
  "semantic_detail": {
    "entity_accuracy": {"score": 80.0, "details": "..."},
    "action_state": {"score": 75.0, "details": "..."},
    "style_context": {"score": 80.5, "details": "..."}
  },
  "pipeline_scores": {
    "clip_score": 0.3125,
    "blip_nli_label": "entailment",
    "musiq_score": 72.5,
    "nudenet_score": 0.02
  },
  "total_latency_ms": 2450
}
```

完整 API 文档见：`http://<backend>/docs`

---

## 性能指标

| 指标 | 数值 | 备注 |
|------|------|------|
| 实时评价延迟 | 2-4s | RTX 4090 GPU |
| 批量处理吞吐 | ~200 张/分钟 | 4 Worker 并发 |
| 并发能力 | 支持 1000-10000 张/天 | 可水平扩展 |
| 模型内存占用 | ~12GB | CLIP + BLIP-2 + MUSIQ |

---

## 常见问题

### Q: 如何接入自有的多模态大模型？

A: 修改 `backend/.env`：

```env
LLM_API_URL=http://your-llm-server/v1/chat/completions
LLM_API_KEY=your-key
LLM_MODEL=your-model-name
```

确保你的 API 兼容 OpenAI 格式，支持 `messages` 字段和 image_url 类型的 content。

### Q: 安全合规检查如何关闭？

A: 在"配置中心"新建配置，关闭"安全合规检查"开关。适用于鲁棒测试场景，可生成不符合安全规范的图片进行测试。

### Q: 如何调整权重？

A: 语义一致性/图像质量/安全合规三大维度权重之和必须等于 100%，各子维度权重在父维度内之和也必须等于 100%。系统会在保存时自动校验。

### Q: GPU 内存不足怎么办？

A:
1. 修改 `backend/.env` 将 `DEVICE=cpu`（会显著降低速度）
2. 或减少 Celery Worker 并发数：`celery -A app.tasks.celery_app worker --concurrency=2`
3. 或使用更小模型：将 `BLIP2_MODEL_NAME` 改为轻量版本

---

## 技术栈

### 后端

- **框架**: FastAPI + Uvicorn
- **数据库**: MySQL 8.0 + SQLAlchemy 2.0 (async)
- **缓存/队列**: Redis + Celery
- **模型推理**: PyTorch + Transformers
- **算法模型**:
  - CLIP (ViT-L/14): 文图相似度
  - BLIP-2 (OPT-2.7B): 图像描述
  - DeBERTa-v3: NLI 推理
  - MUSIQ: 无参考图像质量评估
  - MediaPipe: 手部/姿态检测
  - NudeNet: NSFW 内容检测
  - PaddleOCR: 水印/文字检测

### 前端

- **框架**: Vue 3 + Vite
- **UI 组件**: Element Plus
- **图表**: ECharts 5
- **状态管理**: Pinia
- **HTTP 客户端**: Axios

---

## 贡献指南

欢迎提交 Issue 和 PR！

### 开发流程

1. Fork 本仓库
2. 创建特性分支：`git checkout -b feature/xxx`
3. 提交更改：`git commit -m "feat: xxx"`
4. 推送分支：`git push origin feature/xxx`
5. 创建 Pull Request

### 代码规范

- Python: Black + Ruff
- Vue: ESLint + Prettier
- 提交信息遵循 [Conventional Commits](https://conventionalcommits.org/)

---

## 许可证

MIT License © 2026 SimuEvaluation

---

## 相关文档

- [技术方案对比](./docs/技术方案对比.md)
- [API 文档](http://localhost:8000/docs) (本地运行后访问)

---

<p align="center">
  <strong>SimuEvaluation — 让 AI 生成效果可量化、可信赖</strong>
</p>
