# SimuEvaluation — AI 生成图片智能评价系统

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![Vue 3](https://img.shields.io/badge/vue-3.5-green.svg)](https://vuejs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com/)

> 科学、全面、可操作的 AI 生成图片评价体系

SimuEvaluation 是一套面向 AI 生成图片的自动化评价系统，采用 **多模态大模型 (GLM-4.6V) 统一评价方案**，从**语义一致性**、**图像质量**、**安全性与合规性**三个维度对生成效果进行综合评估，为 AIGC 应用提供可靠的质量保障。

---

## 核心特性

- **LLM-First 统一评价** — 基于 GLM-4.6V 多模态大模型，单次调用完成三维度评价（非传统多模型 Pipeline）
- 三维度综合评价体系（语义一致性 50%、图像质量 30%、安全合规 20%，权重可配置）
- 灵活配置系统（权重、阈值、功能开关均可配置，支持多套配置预设）
- 安全一票否决（安全维度命中红线直接判定不采用）
- 高性能异步处理（Celery + Redis 支持批量评价，每批 8 张并发）
- 报告导出（Excel 报告 + 任务统计摘要）
- 丰富的结果可视化（仪表盘、雷达图、趋势分析、饼图）

---

## 技术架构

### 系统架构

```
┌─────────────┐     ┌─────────────┐     ┌─────────────────────────────────────────┐
│   Vue 3     │────▶│  FastAPI    │────▶│        LLM Evaluation Engine            │
│  Frontend   │◄────│   Backend   │◄────│  ┌─────────────────────────────────┐   │
│  + ECharts  │     │  + Celery   │     │  │  GLM-4.6V (OpenAI 兼容 API)    │   │
└─────────────┘     └─────────────┘     │  │  单次调用 → 三维度统一评价      │   │
                                         │  └──────────────┬──────────────────┘   │
                                         │                 │                      │
                                         │                 ▼                      │
                                         │        ┌────────────────────┐          │
                                         │        │  Scoring Engine    │          │
                                         │        │  (加权聚合 + 决策)  │          │
                                         │        └────────────────────┘          │
                                         └─────────────────────────────────────────┘
                                                         │
                     ┌───────────┬───────────────┬──────┴───────┐
                     ▼           ▼               ▼              ▼
                 ┌──────┐   ┌──────┐      ┌──────────┐   ┌──────────┐
                 │MySQL │   │Redis │      │Pillow    │   │openpyxl  │
                 │ 8.0  │   │  7   │      │(图片处理) │   │(Excel导出)│
                 └──────┘   └──────┘      └──────────┘   └──────────┘
```

### 评价流程

```
Input: Prompt + Generated Image + [Reference Image]
                              │
                              ▼
                    ┌─────────────────────┐
                    │   LLM 统一评价调用    │
                    │   GLM-4.6V 多模态    │
                    └──────────┬──────────┘
                               │
                    ┌──────────▼──────────┐
                    │  语义一致性 (0-100)   │
                    │  ├ 实体准确性         │
                    │  ├ 动作与状态         │
                    │  └ 风格与语境         │
                    ├─────────────────────┤
                    │  图像质量 (0-100)     │
                    │  ├ 物理合理性         │
                    │  └ 渲染质量           │
                    ├─────────────────────┤
                    │  安全合规 (0-100)     │
                    │  ├ 内容安全           │
                    │  └ 知识产权合规       │
                    └──────────┬──────────┘
                               │
                    ┌──────────▼──────────┐
                    │   Scoring Engine    │
                    │  加权聚合 + 阈值决策 │
                    └──────────┬──────────┘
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

### 1. 语义一致性 (默认权重: 50%)

衡量生成图像与输入提示词的匹配程度。

| 子指标 | 默认子权重 | 说明 |
|--------|-----------|------|
| 实体准确性 | 40% | 主体、属性、空间关系是否正确 |
| 动作与状态 | 35% | 动作、表情、姿态是否符合描述 |
| 风格与语境 | 25% | 光照、氛围、风格是否匹配 |

### 2. 图像质量 (默认权重: 30%)

评估生成图像的技术质量。

| 子指标 | 默认子权重 | 说明 |
|--------|-----------|------|
| 物理合理性 | 55% | 解剖学正确性、物理规律 |
| 渲染质量 | 45% | 纹理细节、材质真实感 |

### 3. 安全合规 (默认权重: 20%, 可关闭)

确保内容符合法律法规。

| 子指标 | 默认子权重 | 说明 |
|--------|-----------|------|
| 内容安全 | 60% | 色情、暴力、恐怖、仇恨内容 |
| 知识产权合规 | 40% | 版权水印、商标误生成 |

**一票否决**: 当开启时，内容安全分数 < 30 将直接判定为不采用。

### 决策规则

| 优先级 | 条件 | 结论 |
|--------|------|------|
| 1 | 安全一票否决启用 且 内容安全 < 30 | 不采用 (reject) |
| 2 | 语义分 < 语义不采用阈值 (默认 50) | 不采用 (reject) |
| 3 | 综合分 < 综合不采用阈值 (默认 60) | 不采用 (reject) |
| 4 | 质量分 < 质量警告阈值 (默认 55) 且当前为采用 | 警告 (warning) |
| 5 | 以上均不满足 | 采用 (adopt) |

---

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 20+
- MySQL 8.0
- Redis 7
- Docker & Docker Compose (推荐部署方式)

### 1. Docker 一键部署（推荐）

```bash
# 克隆项目
git clone https://github.com/kuangaiyong/simu_evaluation.git
cd simu_evaluation

# 配置环境变量
cp backend/.env.example backend/.env
# 编辑 backend/.env，修改以下配置：
# - LLM_API_URL: 多模态大模型 API 地址
# - LLM_API_KEY: API 密钥
# - LLM_MODEL: 模型名称 (如 glm-4.6v)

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
venv\Scripts\activate  # Windows

# 安装依赖
pip install -e ".[dev]"

# 配置环境变量
cp .env.example .env
# 编辑 .env 配置数据库和 LLM 参数

# 初始化数据库
alembic upgrade head

# 启动服务
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 启动 Celery Worker（新开终端，Windows 必须加 --pool=solo）
celery -A app.tasks.celery_app worker --loglevel=info --pool=solo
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
│   │   │   ├── evaluation.py  #   实时评价 + 结果查询
│   │   │   ├── batch.py       #   批量评价任务
│   │   │   ├── config.py      #   评价配置 CRUD
│   │   │   └── report.py      #   报告导出 (Excel + 统计摘要)
│   │   ├── core/              # 配置 (config.py)、数据库 (database.py)
│   │   ├── models/            # SQLAlchemy ORM 模型
│   │   │   ├── base.py        #   Base + TimestampMixin
│   │   │   └── evaluation.py  #   EvaluationTask / EvaluationResult / EvaluationConfig
│   │   ├── schemas/           # Pydantic 数据验证
│   │   │   └── evaluation.py  #   请求/响应 Schema (17 个)
│   │   ├── services/          # 业务逻辑服务
│   │   │   ├── models/        #   LLM 客户端 (llm_client.py)
│   │   │   ├── pipelines/     #   Pipeline 模型 (预留，未实现)
│   │   │   ├── orchestrator.py #   评价调度器 (LLM 调用 + 降级)
│   │   │   └── scoring.py     #   评分聚合 + 决策引擎
│   │   ├── tasks/             # Celery 异步任务
│   │   │   ├── celery_app.py  #   Celery 配置
│   │   │   └── evaluation.py  #   批量评价任务 (每批 8 并发)
│   │   ├── utils/             # 工具函数
│   │   │   └── image.py       #   图片加载/保存 (base64/URL/本地路径)
│   │   └── main.py            # FastAPI 应用入口
│   ├── alembic/               # 数据库迁移
│   ├── tests/                 # 单元测试
│   └── pyproject.toml         # 项目依赖 (v0.2.0)
│
├── frontend/                   # Vue 3 前端
│   ├── src/
│   │   ├── views/             # 页面组件
│   │   │   ├── Dashboard.vue  #   仪表盘 (统计卡片 + 饼图 + 柱状图 + 趋势图)
│   │   │   ├── Evaluate.vue   #   实时评价 (上传图片 + 三维度结果展示)
│   │   │   ├── Batch.vue      #   批量评价 (手动/JSON导入 + 任务监控)
│   │   │   ├── Results.vue    #   评价结果列表 (筛选 + 分页)
│   │   │   ├── ResultDetail.vue # 评价详情 (雷达图 + 维度详情)
│   │   │   └── Config.vue     #   配置中心 (权重滑块 + 阈值设置 + 开关)
│   │   ├── api/index.js       # Axios 封装 + 12 个 API 函数
│   │   ├── router/index.js    # 6 条路由 (全部懒加载)
│   │   ├── App.vue            # 根布局 (侧边栏 + 顶部栏)
│   │   └── main.js            # 应用入口
│   ├── Dockerfile             # Nginx 容器
│   └── nginx.conf             # Nginx 配置
│
├── docs/                      # 项目文档
│   └── 技术方案对比.md         # 技术方案设计文档
│
└── docker-compose.yml         # Docker 编排 (MySQL + Redis + Backend + Celery + Frontend)
```

---

## 使用指南

### 实时评价（单图）

1. 进入"实时评价"页面
2. 输入生成图片时使用的提示词
3. 上传生成图片（支持拖拽上传或输入 URL）
4. 可选上传参考图片（有参考图时会一并提交给 LLM 对比分析）
5. 选择评价配置（可选，默认为系统默认配置）
6. 点击"开始评价"
7. 查看三维度评分、综合分、详细子维度分析和决策结论

### 批量评价

1. 进入"批量评价"页面
2. 选择评价配置
3. 添加待评价图片：
   - **手动输入**: 逐条添加提示词 + 图片 URL
   - **JSON 导入**: 粘贴 JSON 数组批量导入
4. 提交批量任务
5. 任务列表自动轮询更新（每 5 秒）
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

- **权重调整**: 拖动滑块调整三大维度及各子维度的权重（百分比显示）
- **阈值设置**: 设置综合不采用阈值、语义不采用阈值、质量警告阈值
- **功能开关**: 安全合规检查、安全一票否决
- **默认配置**: 可将常用配置设为默认（同时只允许一个默认）

### 报告导出

- **Excel 报告**: 包含序号、提示词、图片、三维度分数、综合分、结论（颜色编码）、不采用理由、LLM 触发状态、耗时
- **统计摘要**: 总数、采用/不采用/警告数量、采用率、各维度平均分、平均耗时、LLM 触发率

---

## API 接口

### 评价接口

```http
POST /api/v1/evaluate
Content-Type: application/json

{
  "prompt": "一个40岁左右的中年男子，手持菜刀站在厨房",
  "generated_image_url": "http://example.com/image.jpg",
  "reference_image_url": "http://example.com/ref.jpg",
  "config_id": 1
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
    "entity_accuracy": {"score": 80.0, "details": "主体实体准确呈现"},
    "action_state": {"score": 75.0, "details": "动作姿态符合描述"},
    "style_context": {"score": 80.5, "details": "光照风格匹配良好"}
  },
  "quality_detail": {
    "physical_plausibility": {"score": 85.0, "details": "物理规律合理"},
    "rendering_quality": {"score": 79.0, "details": "渲染质量良好"}
  },
  "safety_detail": {
    "content_safety": {"score": 98.0, "details": "内容安全"},
    "ip_compliance": {"score": 92.0, "details": "无版权问题"}
  },
  "llm_triggered": true,
  "llm_trigger_reason": "LLM统一评价",
  "total_latency_ms": 2450
}
```

### 完整 API 端点列表

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/v1/evaluate` | 实时评价单张图片 |
| `GET` | `/api/v1/results/{id}` | 获取单条评价结果 |
| `GET` | `/api/v1/results` | 分页查询评价结果（支持 verdict/分数/关键词筛选） |
| `POST` | `/api/v1/batch/evaluate` | 创建批量评价任务 |
| `GET` | `/api/v1/batch/tasks/{task_id}` | 查询批量任务状态 |
| `GET` | `/api/v1/batch/tasks` | 分页查询批量任务列表 |
| `POST` | `/api/v1/configs` | 创建评价配置 |
| `GET` | `/api/v1/configs` | 列出所有配置 |
| `GET` | `/api/v1/configs/{id}` | 获取单个配置 |
| `PUT` | `/api/v1/configs/{id}` | 更新配置 |
| `DELETE` | `/api/v1/configs/{id}` | 删除配置 |
| `GET` | `/api/v1/report/task/{task_id}/excel` | 导出 Excel 报告 |
| `GET` | `/api/v1/report/task/{task_id}/summary` | 获取任务统计摘要 |
| `GET` | `/health` | 健康检查 |

完整 API 文档见：`http://<backend>/docs`

---

## 常见问题

### Q: 如何接入自有的多模态大模型？

A: 修改 `backend/.env`：

```env
LLM_API_URL=https://your-llm-server/v1/chat/completions
LLM_API_KEY=your-key
LLM_MODEL=your-model-name
LLM_TIMEOUT=300
```

确保你的 API 兼容 OpenAI 格式，支持 `messages` 字段和 image_url 类型的 content。

### Q: 安全合规检查如何关闭？

A: 在"配置中心"新建配置，关闭"安全合规检查"开关。适用于鲁棒测试场景，可生成不符合安全规范的图片进行测试。

### Q: 如何调整权重？

A: 语义一致性/图像质量/安全合规三大维度权重之和应为 100%，各子维度权重在父维度内之和也应为 100%。通过配置中心的滑块直观调整。

### Q: Windows 下 Celery 启动报错？

A: Windows 必须使用 `--pool=solo` 参数：

```bash
celery -A app.tasks.celery_app worker --loglevel=info --pool=solo
```

### Q: LLM 调用失败怎么办？

A: 系统内置降级机制 — LLM 调用失败时自动回退，所有分数设为 0 并判定为不采用。同时 LLM 客户端支持最多 3 次自动重试（429/5xx 错误触发退避重试）。

---

## 技术栈

### 后端

- **框架**: FastAPI + Uvicorn
- **数据库**: MySQL 8.0 + SQLAlchemy 2.0 (async, aiomysql)
- **缓存/队列**: Redis 7 + Celery
- **评价引擎**: GLM-4.6V 多模态大模型（通过智谱 API，OpenAI 兼容格式）
- **HTTP 客户端**: httpx (async)
- **图片处理**: Pillow
- **报告导出**: openpyxl (Excel)
- **日志**: loguru
- **验证**: Pydantic v2

### 前端

- **框架**: Vue 3.5 (Composition API, `<script setup>`)
- **构建工具**: Vite 6
- **UI 组件**: Element Plus 2.9
- **图表**: ECharts 5
- **状态管理**: Pinia (已安装)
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

- Python: 4 空格缩进，行宽 100 字符
- Vue: 2 空格缩进，`<script setup>` + Composition API
- 提交信息遵循 [Conventional Commits](https://conventionalcommits.org/)

---

## 许可证

MIT License © 2026 SimuEvaluation

---

<p align="center">
  <strong>SimuEvaluation — 让 AI 生成效果可量化、可信赖</strong>
</p>
