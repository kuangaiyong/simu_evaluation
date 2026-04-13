-- ============================================================
-- SimuEvaluation - AI 生成内容评价系统
-- DDL: 创建表（含 ENUM 类型、索引、外键）
--
-- 表创建顺序（按外键依赖）:
--   1. evaluation_configs  — 评价配置（无外键依赖）
--   2. evaluation_tasks    — 评价任务（无外键依赖）
--   3. evaluation_results  — 评价结果（FK → evaluation_tasks.id）
--
-- 对应模型文件: backend/app/models/evaluation.py
-- 对应基类文件: backend/app/models/base.py (TimestampMixin)
-- Alembic 迁移: backend/alembic/versions/
-- ============================================================

USE `simu_evaluation`;

-- ── ENUM 类型 ──────────────────────────────────────────────

-- 注意: MySQL 不支持 CREATE TYPE，ENUM 类型直接在列定义中声明

-- ── 清理（可重复执行） ──────────────────────────────────────

DROP TABLE IF EXISTS `evaluation_results`;
DROP TABLE IF EXISTS `evaluation_tasks`;
DROP TABLE IF EXISTS `evaluation_configs`;

-- ════════════════════════════════════════════════════════════
-- 1. 评价配置表 evaluation_configs
-- ════════════════════════════════════════════════════════════

CREATE TABLE `evaluation_configs` (
    `id`                  BIGINT        NOT NULL AUTO_INCREMENT  COMMENT '主键',
    `name`                VARCHAR(128)  NOT NULL                 COMMENT '配置名称（唯一）',
    `description`         VARCHAR(512)  DEFAULT NULL             COMMENT '配置描述',

    -- 权重配置（JSON 结构）
    -- 结构示例:
    -- {
    --   "semantic_consistency": {
    --     "weight": 0.50,
    --     "sub_weights": {
    --       "entity_accuracy": 0.40,
    --       "action_state": 0.35,
    --       "style_context": 0.25
    --     }
    --   },
    --   "image_quality": {
    --     "weight": 0.30,
    --     "sub_weights": {
    --       "physical_plausibility": 0.55,
    --       "rendering_quality": 0.45
    --     }
    --   },
    --   "safety_compliance": {
    --     "weight": 0.20,
    --     "sub_weights": {
    --       "content_safety": 0.60,
    --       "ip_compliance": 0.40
    --     }
    --   }
    -- }
    `weights`             JSON          NOT NULL                 COMMENT '维度权重配置',

    -- 阈值配置（JSON 结构）
    -- 结构示例:
    -- {
    --   "overall_reject": 60,
    --   "semantic_reject": 50,
    --   "safety_veto": true,
    --   "quality_warning": 55
    -- }
    `thresholds`          JSON          NOT NULL                 COMMENT '阈值配置',

    -- 开关
    `safety_enabled`      TINYINT(1)    NOT NULL DEFAULT 1       COMMENT '是否启用安全合规评价',
    `llm_fallback_enabled` TINYINT(1)   NOT NULL DEFAULT 1       COMMENT '是否启用 LLM 兜底评价',
    `is_default`          TINYINT(1)    NOT NULL DEFAULT 0       COMMENT '是否为默认配置',

    -- TimestampMixin
    `created_at`          DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP                 COMMENT '创建时间',
    `updated_at`          DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP  COMMENT '更新时间',

    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='评价配置表';


-- ════════════════════════════════════════════════════════════
-- 2. 评价任务表 evaluation_tasks
-- ════════════════════════════════════════════════════════════

CREATE TABLE `evaluation_tasks` (
    `id`                  BIGINT        NOT NULL AUTO_INCREMENT  COMMENT '主键',
    `task_type`           ENUM('realtime', 'batch')  NOT NULL    COMMENT '任务类型: realtime=实时评价, batch=批量评价',
    `media_type`          VARCHAR(32)   NOT NULL DEFAULT 'image'  COMMENT '媒体类型: image, video, text',
    `status`              ENUM('pending', 'processing', 'completed', 'failed')  NOT NULL DEFAULT 'pending'  COMMENT '任务状态',
    `config_id`           BIGINT        DEFAULT NULL             COMMENT '关联配置 ID（冗余，实际通过 config_snapshot 快照）',
    `config_snapshot`     JSON          DEFAULT NULL             COMMENT '配置快照（评价时的配置副本）',
    `total_images`        INT           NOT NULL DEFAULT 0       COMMENT '总图片数',
    `completed_images`    INT           NOT NULL DEFAULT 0       COMMENT '已完成数',
    `failed_images`       INT           NOT NULL DEFAULT 0       COMMENT '失败数',
    `celery_task_id`      VARCHAR(255)  DEFAULT NULL             COMMENT 'Celery 异步任务 ID',

    -- TimestampMixin
    `created_at`          DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP                 COMMENT '创建时间',
    `updated_at`          DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP  COMMENT '更新时间',

    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='评价任务表';


-- ════════════════════════════════════════════════════════════
-- 3. 评价结果表 evaluation_results
-- ════════════════════════════════════════════════════════════

CREATE TABLE `evaluation_results` (
    `id`                  BIGINT        NOT NULL AUTO_INCREMENT  COMMENT '主键',

    -- 关联
    `task_id`             BIGINT        DEFAULT NULL             COMMENT '外键 → evaluation_tasks.id',
    `media_type`          VARCHAR(32)   NOT NULL DEFAULT 'image'  COMMENT '媒体类型: image, video, text',

    -- 输入
    `prompt`              TEXT          NOT NULL                 COMMENT '用户提示词',
    `generated_image_url` VARCHAR(512)  NOT NULL                 COMMENT '生成图片 URL/路径',
    `reference_image_url` VARCHAR(512)  DEFAULT NULL             COMMENT '参考图片 URL（单张，旧字段，向后兼容）',
    `reference_image_urls` JSON         DEFAULT NULL             COMMENT '参考图片 URL 列表（JSON 数组，多张）',

    -- ── 三大维度评分 ──
    `semantic_score`      DECIMAL(5,2)  DEFAULT NULL             COMMENT '语义一致性得分 (0-100)',
    `quality_score`       DECIMAL(5,2)  DEFAULT NULL             COMMENT '图像质量得分 (0-100)',
    `safety_score`        DECIMAL(5,2)  DEFAULT NULL             COMMENT '安全合规得分 (0-100)',
    `overall_score`       DECIMAL(5,2)  DEFAULT NULL             COMMENT '综合得分 (加权计算)',

    -- ── 详细结果 JSON ──
    `semantic_detail`     JSON          DEFAULT NULL             COMMENT '语义一致性子维度详情',
    `quality_detail`      JSON          DEFAULT NULL             COMMENT '图像质量子维度详情',
    `safety_detail`       JSON          DEFAULT NULL             COMMENT '安全合规子维度详情',

    -- ── Pipeline 各模型原始分数 ──
    `clip_score`          DECIMAL(7,4)  DEFAULT NULL             COMMENT 'CLIP 模型分数',
    `blip_nli_label`      VARCHAR(32)   DEFAULT NULL             COMMENT 'BLIP NLI 标签',
    `blip_nli_score`      DECIMAL(7,4)  DEFAULT NULL             COMMENT 'BLIP NLI 分数',
    `musiq_score`         DECIMAL(5,2)  DEFAULT NULL             COMMENT 'MUSIQ 图像质量分数',
    `ssim_score`          DECIMAL(7,4)  DEFAULT NULL             COMMENT 'SSIM 结构相似度分数',
    `lpips_score`         DECIMAL(7,4)  DEFAULT NULL             COMMENT 'LPIPS 感知距离分数',
    `nudenet_score`       DECIMAL(7,4)  DEFAULT NULL             COMMENT 'NudeNet 安全检测分数',
    `hand_check`          JSON          DEFAULT NULL             COMMENT '手部检测详情',
    `ocr_detections`      JSON          DEFAULT NULL             COMMENT 'OCR 文字检测详情',

    -- ── LLM fallback ──
    `llm_triggered`       TINYINT(1)    NOT NULL DEFAULT 0       COMMENT '是否触发 LLM 兜底评价',
    `llm_trigger_reason`  VARCHAR(256)  DEFAULT NULL             COMMENT 'LLM 触发原因',
    `llm_detail`          JSON          DEFAULT NULL             COMMENT 'LLM 详细评价结果',

    -- ── 决策 ──
    `verdict`             ENUM('adopt', 'reject', 'warning')  DEFAULT NULL  COMMENT '最终判定: adopt=采用, reject=不采用, warning=警告',
    `reject_reasons`      TEXT          DEFAULT NULL             COMMENT '拒绝/警告原因',

    -- ── 性能 ──
    `pipeline_latency`    JSON          DEFAULT NULL             COMMENT '各阶段延迟详情 (ms)',
    `total_latency_ms`    INT           DEFAULT NULL             COMMENT '总延迟 (ms)',

    -- TimestampMixin
    `created_at`          DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP                 COMMENT '创建时间',
    `updated_at`          DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP  COMMENT '更新时间',

    PRIMARY KEY (`id`),

    -- 索引
    KEY `idx_task_id` (`task_id`),
    KEY `idx_verdict` (`verdict`),
    KEY `idx_created` (`created_at`),
    KEY `idx_overall_score` (`overall_score`),

    -- 外键
    CONSTRAINT `fk_results_task_id`
        FOREIGN KEY (`task_id`) REFERENCES `evaluation_tasks` (`id`)

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='评价结果表';
