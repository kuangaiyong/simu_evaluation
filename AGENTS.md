# AGENTS.md — SimuEvaluation

本文件为 AI 编程助手提供项目特定的构建命令、代码风格和开发规范。

## 项目概述

SimuEvaluation —— AI 生成图片智能评价系统
- **后端**: Python 3.11+, FastAPI, SQLAlchemy 2.0, Celery
- **前端**: Vue 3 + Vite + Element Plus
- **数据库**: MySQL 8.0 + Redis 7
- **部署**: Docker + Docker Compose

## 构建/运行命令

### 后端 (backend/)

```bash
# 安装依赖
cd backend
pip install -e ".[dev]"

# 本地开发运行
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 启动 Celery Worker
# Windows:
celery -A app.tasks.celery_app worker --loglevel=info --pool=solo
# Linux/Mac:
celery -A app.tasks.celery_app worker --loglevel=info --concurrency=4

# 数据库迁移
alembic upgrade head
alembic revision --autogenerate -m "描述"
```

### 测试命令

```bash
# 运行所有测试
cd backend
pytest

# 运行单个测试文件
pytest tests/test_evaluation.py

# 运行单个测试函数
pytest tests/test_evaluation.py::test_aggregate_scores

# 带覆盖率
pytest --cov=app --cov-report=html
```

### 前端 (frontend/)

```bash
# 安装依赖
cd frontend
npm install

# 开发模式
npm run dev

# 生产构建
npm run build

# 预览生产构建
npm run preview
```

### Docker 部署

```bash
# 完整启动
sudo docker-compose up -d

# 查看日志
sudo docker-compose logs -f backend
sudo docker-compose logs -f celery-worker

# 重启服务
sudo docker-compose restart backend
```

## 代码风格规范

### Python

**导入顺序**:
```python
# 1. 标准库
import os
from typing import Optional

# 2. 第三方库
from fastapi import FastAPI
from pydantic import BaseModel

# 3. 本地模块
from app.core.config import get_settings
from app.models.base import Base
```

**命名约定**:
- 变量/函数: `snake_case` (例: `aggregate_scores`, `get_settings`)
- 类: `PascalCase` (例: `Settings`, `BaseModel`)
- 常量: `UPPER_SNAKE_CASE`
- 私有成员: 前缀 `_` (例: `_weighted_sum`)

**类型提示**: 必须添加类型注解，使用 `typing` 模块
```python
def calculate_score(
    semantic_detail: dict,
    weights: dict,
    safety_enabled: bool = True,
) -> dict:
    ...
```

**文档字符串**: 所有公共函数和类必须包含文档字符串
```python
"""
聚合评分并给出决策。

Args:
    semantic_detail: 语义一致性详细评分
    weights: 权重配置
    safety_enabled: 安全维度是否启用

Returns:
    包含评分和决策结果的字典
"""
```

**格式化**:
- 使用 4 空格缩进
- 行长度限制 100 字符
- 操作符两侧空格: `x = y + z`

### Vue/前端

**脚本风格**: 使用 Composition API + `<script setup>`
```vue
<script setup>
import { ref, onMounted } from 'vue'

const count = ref(0)

function increment() {
  count.value++
}
</script>
```

**导入顺序**:
1. Vue 核心 (`vue`, `vue-router`)
2. 第三方库 (`element-plus`, `echarts`, `axios`)
3. 本地模块 (`@/api`, `@/components`)

**命名约定**:
- 组件文件: `PascalCase.vue` (例: `Dashboard.vue`)
- 组合式函数: `useXxx` (例: `useEvaluation`)
- API 函数: 动词开头 (例: `listResults`, `createConfig`)

**模板规范**:
- 属性使用 kebab-case: `:page-size="10"`
- 事件处理使用 camelCase: `@click="handleClick"`
- 组件自闭合: `<el-input />`

## 错误处理

### Python
- 捕获具体异常，避免裸 `except:`
- 使用 `try/except/else/finally` 结构
- API 异常使用 FastAPI HTTPException

```python
from fastapi import HTTPException

try:
    result = await process_image(image_url)
except ValueError as e:
    raise HTTPException(status_code=400, detail=f"参数错误: {e}")
except Exception as e:
    logger.error(f"处理失败: {e}")
    raise HTTPException(status_code=500, detail="内部服务器错误")
```

### 前端
- Promise 使用 `try/catch` 或 `.catch()`
- API 错误统一封装处理
- 用户友好错误提示

## Git 提交规范

遵循 [Conventional Commits](https://conventionalcommits.org/):

```
feat(api): 添加批量评价接口
fix(pipeline): 修复 CLIP 分数计算错误
docs(readme): 更新部署说明
refactor(scoring): 重构评分聚合逻辑
test(evaluation): 添加评分边界测试
```

## 项目结构

```
simu_evaluation/
├── backend/                 # Python FastAPI 后端
│   ├── app/
│   │   ├── api/            # REST API 路由
│   │   ├── core/           # 配置、数据库
│   │   ├── models/         # SQLAlchemy ORM
│   │   ├── schemas/        # Pydantic 模型
│   │   ├── services/       # 业务逻辑
│   │   │   ├── pipelines/  # 评价 Pipeline
│   │   │   └── models/     # 模型客户端
│   │   └── tasks/          # Celery 任务
│   ├── tests/              # 单元测试
│   ├── alembic/            # 数据库迁移
│   └── pyproject.toml      # 依赖配置
├── frontend/               # Vue 3 前端
│   ├── src/
│   │   ├── views/          # 页面组件
│   │   ├── api/            # API 封装
│   │   └── router/         # 路由配置
│   └── vite.config.js
└── docker-compose.yml      # Docker 编排
```

## 环境配置

复制 `backend/.env.example` 为 `backend/.env` 并配置:
- `LLM_API_URL`: 多模态大模型 API 地址
- `LLM_API_KEY`: API 密钥
- MySQL/Redis 连接信息

## 常见问题

1. **Windows 上 Celery 报错**: 添加 `--pool=solo` 参数
2. **GPU 内存不足**: 修改 `.env` 中 `DEVICE=cpu` 或降低并发数
3. **模型下载慢**: 设置 `HF_ENDPOINT=https://hf-mirror.com`
