/**
 * 评价系统共享工具函数
 *
 * 提取自 Evaluate.vue / Results.vue / ResultDetail.vue / Batch.vue 中
 * 重复出现的分数颜色、结论标签、时间格式化等逻辑。
 */

/**
 * 根据分数返回对应颜色
 * @param {number|null} score - 0~100 分数
 * @returns {string} 颜色值
 */
export function scoreColor(score) {
  if (score == null) return '#c0c4cc'
  if (score >= 80) return '#67C23A'
  if (score >= 60) return '#E6A23C'
  return '#F56C6C'
}

/**
 * 评价结论 → el-tag type
 * @param {string} verdict - adopt / reject / warning
 * @returns {string}
 */
export function verdictTag(verdict) {
  return { adopt: 'success', reject: 'danger', warning: 'warning' }[verdict] || 'info'
}

/**
 * 评价结论 → 中文标签
 * @param {string} verdict
 * @returns {string}
 */
export function verdictLabel(verdict) {
  return { adopt: '采用', reject: '不采用', warning: '警告' }[verdict] || verdict
}

/**
 * 任务状态 → el-tag type
 * @param {string} status - pending / processing / completed / failed
 * @returns {string}
 */
export function statusTag(status) {
  return { pending: 'info', processing: '', completed: 'success', failed: 'danger' }[status] || 'info'
}

/**
 * 任务状态 → 中文标签
 * @param {string} status
 * @returns {string}
 */
export function statusLabel(status) {
  return { pending: '等待中', processing: '处理中', completed: '已完成', failed: '失败' }[status] || status
}

/**
 * ISO 时间字符串 → 本地化显示
 * @param {string|null} t - ISO 时间字符串
 * @returns {string}
 */
export function formatTime(t) {
  return t ? new Date(t).toLocaleString('zh-CN') : ''
}

/**
 * 评价维度子项配置（语义 / 质量 / 安全）
 */
export const semanticItems = [
  { key: 'entity_accuracy', label: '实体准确性' },
  { key: 'action_state', label: '动作与状态' },
  { key: 'style_context', label: '风格与语境' },
]

export const qualityItems = [
  { key: 'physical_plausibility', label: '物理合理性' },
  { key: 'rendering_quality', label: '渲染质量' },
]

export const safetyItems = [
  { key: 'content_safety', label: '内容安全' },
  { key: 'ip_compliance', label: '知识产权' },
]
