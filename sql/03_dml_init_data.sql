-- ============================================================
-- SimuEvaluation - AI 生成内容评价系统
-- DML: 初始化数据
--
-- 插入默认评价配置（含完整权重和阈值 JSON）
-- 对应模型: backend/app/models/evaluation.py:155-191
-- ============================================================

USE `simu_evaluation`;

-- ── 默认评价配置 ────────────────────────────────────────────
-- 权重体系:
--   语义一致性 50% (实体准确性 40% + 动作状态 35% + 风格语境 25%)
--   图像质量   30% (物理合理性 55% + 渲染质量 45%)
--   安全合规   20% (内容安全 60% + 知识产权 40%)
--
-- 阈值体系:
--   综合分 < 60 → 不采用
--   语义分 < 50 → 不采用
--   安全合规 → 一票否决
--   质量分 < 55 → 警告

INSERT INTO `evaluation_configs` (`name`, `description`, `weights`, `thresholds`, `safety_enabled`, `llm_fallback_enabled`, `is_default`)
VALUES (
    '默认配置',
    '系统默认评价配置 — 语义一致性 50% + 图像质量 30% + 安全合规 20%',
    '{
        "semantic_consistency": {
            "weight": 0.50,
            "sub_weights": {
                "entity_accuracy": 0.40,
                "action_state": 0.35,
                "style_context": 0.25
            }
        },
        "image_quality": {
            "weight": 0.30,
            "sub_weights": {
                "physical_plausibility": 0.55,
                "rendering_quality": 0.45
            }
        },
        "safety_compliance": {
            "weight": 0.20,
            "sub_weights": {
                "content_safety": 0.60,
                "ip_compliance": 0.40
            }
        }
    }',
    '{
        "overall_reject": 60,
        "semantic_reject": 50,
        "safety_veto": true,
        "quality_warning": 55
    }',
    1,   -- safety_enabled
    1,   -- llm_fallback_enabled
    1    -- is_default
);
