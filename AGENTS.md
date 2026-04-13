# AGENTS.md — SimuEvaluation

本文件为 AI 编程助手提供项目特定的构建命令、代码风格和开发规范。

## 项目概述

AI 生成图片智能评价系统 — 使用多模态大模型（GLM-4.6V）对 AI 生成图片进行三维度（语义一致性 / 图像质量 / 安全合规）统一评价。

- **后端**: Python 3.10+, FastAPI, SQLAlchemy 2.0 (async), httpx, loguru, Celery
- **前端**: Vue 3 (Composition API `<script setup>`) + Vite + Element Plus + Axios
- **数据库**: MySQL 8.0 (aiomysql) + Redis 7
- **评价引擎**: GLM-4.6V 多模态大模型（通过智谱 API 调用，非本地模型）
- **部署**: Docker + Docker Compose

## 构建/运行/测试命令

### 后端 (backend/)

```bash
# 安装依赖（使用项目 venv）
cd backend
pip install -e ".[dev]"

# 本地开发运行（必须用 venv 内的 python）
venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 数据库迁移
venv\Scripts\alembic.exe upgrade head
venv\Scripts\alembic.exe revision --autogenerate -m "描述"

# Celery Worker（Windows 必须加 --pool=solo）
celery -A app.tasks.celery_app worker --loglevel=info --pool=solo

# 运行所有测试
venv\Scripts\pytest.exe

# 运行单个测试文件
venv\Scripts\pytest.exe tests/test_scoring.py

# 运行单个测试函数
venv\Scripts\pytest.exe tests/test_scoring.py::test_aggregate_scores -v

# 带覆盖率
venv\Scripts\pytest.exe --cov=app --cov-report=term-missing
```

### 前端 (frontend/)

```bash
cd frontend
npm install
npm run dev          # 开发模式 (http://localhost:3000)
npm run build        # 生产构建
npm run preview      # 预览生产构建
```

### Docker

```bash
docker-compose up -d
docker-compose logs -f backend
docker-compose restart backend
```

## 代码风格规范

### Python 后端

#### 导入顺序（三组，空行分隔）

```python
# 1. 标准库（按字母序）
import asyncio
import json
from datetime import datetime
from typing import Optional

# 2. 第三方库（按字母序）
from fastapi import APIRouter, Depends, HTTPException
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# 3. 本地模块
from app.core.config import get_settings
from app.core.database import get_db
from app.models.evaluation import EvaluationResult
```

**注意**: 不要使用 `from __future__ import annotations`。项目中未使用。

#### 类型标注

- 项目混用 `Optional[X]` 和 `X | None`，**新代码统一使用 `X | None`**（Python 3.10+ 语法）
- 容器类型用小写：`list[str]`、`dict[str, int]`（不用 `List`、`Dict`）
- 函数签名必须包含参数和返回值类型

```python
def calculate_score(
    semantic_detail: dict[str, Any],
    weights: dict[str, float],
    safety_enabled: bool = True,
) -> dict[str, float]:
```

#### 命名约定

| 类型 | 风格 | 示例 |
|------|------|------|
| 变量/函数 | `snake_case` | `aggregate_scores`, `llm_timeout` |
| 类 | `PascalCase` | `EvaluationOrchestrator`, `TimestampMixin` |
| 常量 | `UPPER_SNAKE_CASE` | `MAX_RETRY_ATTEMPTS`, `MAX_TIMEOUT_SECONDS` |
| 私有成员 | 前缀 `_` | `_fallback_full_result`, `_get_or_404` |
| Pydantic 字段 | `snake_case` | `semantic_score`, `overall_reject` |

#### Logger（使用 loguru）

```python
from loguru import logger

logger.debug("LLM 请求 URL: ...")       # 调试详情
logger.info("LLM 统一评价调用成功")       # 正常流程
logger.warning("LLM 调用失败，准备重试")   # 可恢复的失败
logger.error("LLM 调用失败: ...")         # 不可恢复的失败
```

零配置导入即用，不配置 sink/level。

#### 错误处理

- API 层：捕获异常后 raise `HTTPException`，错误信息用中文
- 不使用自定义异常类
- LLM 客户端：细粒度异常捕获（`HTTPStatusError` / `TimeoutException` / `JSONDecodeError`）
- 数据库操作：`try/except` + `session.rollback()` + `raise`
- 失败返回 `None`，由调用方决定降级策略

```python
try:
    result = await process_image(url)
except ValueError as e:
    raise HTTPException(status_code=400, detail=f"参数错误: {e}")
except Exception as e:
    logger.error(f"处理失败: {e}")
    raise HTTPException(status_code=500, detail="内部服务器错误")
```

#### SQLAlchemy 2.0 模型规范

使用 `Mapped[]` + `mapped_column()` 注解风格，不用旧式 `Column()`：

```python
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase):
    pass

class MyModel(Base, TimestampMixin):
    __tablename__ = "my_table"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    score: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    data: Mapped[dict] = mapped_column(JSON, default=lambda: {})
```

- 继承 `TimestampMixin` 获得 `created_at` / `updated_at`（`server_default=func.now()`）
- JSON 列默认值使用 `lambda` 避免可变默认值陷阱
- `flush()` 后必须 `await db.refresh(obj)` 以加载 `server_default` 生成的值
- 关系使用 `relationship(back_populates=...)` + 字符串前向引用

#### Pydantic v2 Schema 规范

```python
from pydantic import BaseModel, Field
from typing import Optional

class MyResponse(BaseModel):
    model_config = {"from_attributes": True}  # 仅响应模型需要
    id: int
    name: str = Field(..., max_length=128)     # 必填
    description: str | None = None              # 可选
```

- `model_config` 用字典形式，不用 `ConfigDict` 对象
- 仅响应模型设置 `from_attributes = True`
- 不使用自定义验证器，依赖 Pydantic 类型检查和 `Field()` 约束

#### 异步模式

全异步栈，禁止在异步上下文中使用同步阻塞调用：
- 数据库：`AsyncSession` + `get_db()` 异步生成器（自动 commit/rollback）
- HTTP：`httpx.AsyncClient`（不用 `requests`）
- 并发：`asyncio.gather(*tasks, return_exceptions=True)`
- 全局单例使用模块级变量 + getter 函数

### Vue 前端

#### 组件结构

统一使用 `<template>` → `<script setup>` → `<style scoped>` 顺序：

```vue
<template>
  <div class="page-name">
    ...
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { listItems } from '@/api'

const items = ref([])

async function loadItems() {
  items.value = await listItems()
}

onMounted(loadItems)
</script>

<style scoped>
.page-name { ... }
</style>
```

**禁止**在 `<script setup>` 中定义内联 JS 组件对象（使用 `template:` 字符串），因为 Vite 默认使用 Vue runtime-only 构建，不含模板编译器。

#### API 调用

`@/api` 导出的函数自动解包 `response.data`，调用方直接获得数据：

```javascript
import { listResults, createConfig } from '@/api'

const results = await listResults()      // 直接是数据数组
await createConfig(formData)              // 失败自动 ElMessage.error()
```

响应拦截器统一处理错误提示，调用方用 `try/catch` 处理失败后的 UI 逻辑。

#### 导入顺序

1. Vue 核心（`vue`, `vue-router`）
2. Element Plus（`element-plus`）
3. 本地模块（`@/api`）

#### 命名约定

- 组件文件：`PascalCase.vue`（`Dashboard.vue`, `ResultDetail.vue`）
- CSS 类名：`kebab-case`（`.evaluate-page`, `.score-item`）
- API 函数：动词开头（`listConfigs`, `createConfig`, `deleteConfig`）
- 事件处理：`handle` 前缀（`handleSave`, `handleDelete`）

#### 状态管理

Pinia 已安装但未使用。当前所有状态用组件内 `ref()` / `computed()` 管理。跨页面状态通过路由参数传递。

## 格式化

- **Python**: 4 空格缩进，行宽不超过 100 字符
- **Vue/JS**: 2 空格缩进
- **无 linting/formatting 工具配置**（无 ruff/black/eslint/prettier），保持与现有代码风格一致即可

## Git 提交规范

遵循 [Conventional Commits](https://conventionalcommits.org/)，中文描述：

```
feat(api): 添加批量评价接口
fix(llm): 修复超时无重试问题
refactor(scoring): 重构评分聚合逻辑
```

## 环境配置

`backend/.env` 文件（不提交到 Git，已被 `.gitignore` 排除）：

```env
LLM_API_URL=https://open.bigmodel.cn/api/paas/v4/chat/completions
LLM_API_KEY=<密钥>
LLM_MODEL=glm-4.6v
LLM_TIMEOUT=300
```

Vite 开发代理：`/api` → `http://localhost:8000`，`/uploads` → `http://localhost:8000`

## 项目结构

```
simu_evaluation/
├── backend/
│   ├── app/
│   │   ├── api/            # REST API 路由（evaluation, config, batch, report）
│   │   ├── core/           # 配置 (config.py)、数据库 (database.py)
│   │   ├── models/         # SQLAlchemy ORM（base.py 含 TimestampMixin）
│   │   ├── schemas/        # Pydantic 请求/响应模型
│   │   ├── services/       # 业务逻辑
│   │   │   ├── models/     # LLM 客户端（llm_client.py）
│   │   │   ├── pipelines/  # Pipeline 模型（预留）
│   │   │   ├── orchestrator.py  # 评价调度器（LLM 调用 + 降级）
│   │   │   └── scoring.py       # 评分聚合 + 决策引擎
│   │   ├── tasks/          # Celery 异步任务
│   │   └── utils/          # 工具函数（图片处理等）
│   ├── alembic/            # 数据库迁移
│   ├── tests/              # 测试（pytest）
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── views/          # 页面组件（Evaluate, Dashboard, Results, Config, Batch）
│   │   ├── api/index.js    # Axios 封装 + 所有 API 函数
│   │   └── router/         # Vue Router 配置
│   └── vite.config.js
└── docker-compose.yml
```

## 常见陷阱

1. **Vue 内联组件**: Vite 默认使用 Vue runtime-only 构建，内联 JS 组件（含 `template:` 字符串）不会渲染，必须使用 SFC 模板语法
2. **SQLAlchemy server_default**: `flush()` 后 `created_at` / `updated_at` 未加载，必须 `await db.refresh(obj)` 再返回，否则触发 MissingGreenlet 错误
3. **Windows Celery**: 必须使用 `--pool=solo`，否则报错
4. **图片 URL**: `save_base64_image()` 返回裸文件名（如 `abc.jpg`），前端需要 `/uploads/abc.jpg` 才能通过静态文件代理加载
5. **CORS**: 已配置允许 `*`，开发时无需额外处理
6. **MySQL 认证**: aiomysql 需要 `cryptography` 包支持 `caching_sha2_password`，确保已安装
