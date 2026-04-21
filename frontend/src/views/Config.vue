<template>
  <div class="config-page">
    <el-row :gutter="24">
      <!-- 左侧：配置列表 -->
      <el-col :span="8">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>配置列表</span>
              <el-button type="primary" size="small" @click="createNew">新建</el-button>
            </div>
          </template>

          <div v-if="!configs.length" style="text-align: center; color: #c0c4cc; padding: 40px 0">
            暂无配置，请新建
          </div>

          <div
            v-for="c in configs"
            :key="c.id"
            class="config-item"
            :class="{ active: currentId === c.id }"
            @click="selectConfig(c)"
          >
            <div class="config-name">
              {{ c.name }}
              <el-tag v-if="c.is_default" type="success" size="small" style="margin-left: 6px">默认</el-tag>
            </div>
            <div class="config-time">{{ formatTime(c.updated_at) }}</div>
          </div>
        </el-card>
      </el-col>

      <!-- 右侧：编辑 -->
      <el-col :span="16">
        <el-card v-if="form">
          <template #header>
            <div class="card-header">
              <span>{{ isNew ? '新建配置' : '编辑配置' }}</span>
              <div>
                <el-button v-if="!isNew" type="danger" text @click="handleDelete">删除</el-button>
                <el-button type="primary" :loading="saving" @click="handleSave">
                  {{ isNew ? '创建' : '保存' }}
                </el-button>
              </div>
            </div>
          </template>

          <!-- 基本信息 -->
          <el-form :model="form" label-width="130px">
            <el-divider content-position="left">基本信息</el-divider>

            <el-form-item label="配置名称" required>
              <el-input v-model="form.name" placeholder="例如：严格模式" style="max-width: 300px" />
            </el-form-item>
            <el-form-item label="描述">
              <el-input v-model="form.description" placeholder="可选描述" style="max-width: 400px" />
            </el-form-item>
            <el-form-item label="设为默认">
              <el-switch v-model="form.is_default" />
            </el-form-item>

            <!-- 开关 -->
            <el-divider content-position="left">功能开关</el-divider>

            <el-form-item label="安全合规检查">
              <el-switch v-model="form.safety_enabled" />
              <span class="switch-hint">关闭后跳过安全维度评分（鲁棒测试场景）</span>
            </el-form-item>
            <el-form-item label="LLM 回退">
              <el-switch v-model="form.llm_fallback_enabled" />
              <span class="switch-hint">CLIP 分数过低时自动调用多模态大模型</span>
            </el-form-item>

            <!-- 权重配置 -->
            <el-divider content-position="left">维度权重</el-divider>

            <el-alert
              :title="weightValidationText"
              :type="weightValidation.valid ? 'success' : 'warning'"
              :closable="false"
              show-icon
              class="weight-summary"
            />
            <p class="weight-desc">三大类权重合计必须为 100%，且每个大类下的子类权重合计也必须为 100%。</p>

            <div class="weight-group" :class="{ invalid: !isWeightGroupValid('semantic_consistency') }">
              <div class="weight-group-header semantic">
                <span class="weight-group-icon">🎯</span>
                <span class="weight-group-title">语义一致性</span>
                <div class="weight-group-slider">
                  <el-slider v-model="form.weights.semantic_consistency.weight" :min="0" :max="1" :step="0.05" :format-tooltip="pctTip" />
                </div>
                <span class="weight-val primary">{{ (form.weights.semantic_consistency.weight * 100).toFixed(0) }}%</span>
              </div>
              <div class="weight-group-body">
                <div class="sub-weight-row" v-for="(item, idx) in semanticSubs" :key="idx">
                  <span class="sub-weight-label">{{ item.label }}</span>
                  <el-slider v-model="form.weights.semantic_consistency.sub_weights[item.key]" :min="0" :max="1" :step="0.05" :format-tooltip="pctTip" class="sub-slider" />
                  <span class="weight-val sub">{{ (form.weights.semantic_consistency.sub_weights[item.key] * 100).toFixed(0) }}%</span>
                </div>
                <div class="weight-group-footer" :class="{ invalid: !isWeightGroupValid('semantic_consistency') }">
                  {{ getGroupValidationText('semantic_consistency') }}
                </div>
              </div>
            </div>

            <div class="weight-group" :class="{ invalid: !isWeightGroupValid('image_quality') }">
              <div class="weight-group-header quality">
                <span class="weight-group-icon">🖼️</span>
                <span class="weight-group-title">图像质量</span>
                <div class="weight-group-slider">
                  <el-slider v-model="form.weights.image_quality.weight" :min="0" :max="1" :step="0.05" :format-tooltip="pctTip" />
                </div>
                <span class="weight-val primary">{{ (form.weights.image_quality.weight * 100).toFixed(0) }}%</span>
              </div>
              <div class="weight-group-body">
                <div class="sub-weight-row" v-for="(item, idx) in qualitySubs" :key="idx">
                  <span class="sub-weight-label">{{ item.label }}</span>
                  <el-slider v-model="form.weights.image_quality.sub_weights[item.key]" :min="0" :max="1" :step="0.05" :format-tooltip="pctTip" class="sub-slider" />
                  <span class="weight-val sub">{{ (form.weights.image_quality.sub_weights[item.key] * 100).toFixed(0) }}%</span>
                </div>
                <div class="weight-group-footer" :class="{ invalid: !isWeightGroupValid('image_quality') }">
                  {{ getGroupValidationText('image_quality') }}
                </div>
              </div>
            </div>

            <div class="weight-group" :class="{ invalid: !isWeightGroupValid('safety_compliance') }">
              <div class="weight-group-header safety">
                <span class="weight-group-icon">🛡️</span>
                <span class="weight-group-title">安全合规</span>
                <div class="weight-group-slider">
                  <el-slider v-model="form.weights.safety_compliance.weight" :min="0" :max="1" :step="0.05" :format-tooltip="pctTip" />
                </div>
                <span class="weight-val primary">{{ (form.weights.safety_compliance.weight * 100).toFixed(0) }}%</span>
              </div>
              <div class="weight-group-body">
                <div class="sub-weight-row" v-for="(item, idx) in safetySubs" :key="idx">
                  <span class="sub-weight-label">{{ item.label }}</span>
                  <el-slider v-model="form.weights.safety_compliance.sub_weights[item.key]" :min="0" :max="1" :step="0.05" :format-tooltip="pctTip" class="sub-slider" />
                  <span class="weight-val sub">{{ (form.weights.safety_compliance.sub_weights[item.key] * 100).toFixed(0) }}%</span>
                </div>
                <div class="weight-group-footer" :class="{ invalid: !isWeightGroupValid('safety_compliance') }">
                  {{ getGroupValidationText('safety_compliance') }}
                </div>
              </div>
            </div>

            <!-- 阈值配置 -->
            <el-divider content-position="left">决策阈值</el-divider>
            <p class="threshold-desc">设定各维度的最低通过标准，低于阈值将触发对应的决策动作。</p>

            <div class="threshold-grid">
              <div class="threshold-card reject">
                <div class="threshold-card-label">综合不采用</div>
                <el-input-number v-model="form.thresholds.overall_reject" :min="0" :max="100" :step="5" size="large" />
                <div class="threshold-card-hint">综合分 &lt; {{ form.thresholds.overall_reject }} → <strong>不采用</strong></div>
              </div>
              <div class="threshold-card reject">
                <div class="threshold-card-label">语义不采用</div>
                <el-input-number v-model="form.thresholds.semantic_reject" :min="0" :max="100" :step="5" size="large" />
                <div class="threshold-card-hint">语义分 &lt; {{ form.thresholds.semantic_reject }} → <strong>不采用</strong></div>
              </div>
              <div class="threshold-card warning">
                <div class="threshold-card-label">质量警告</div>
                <el-input-number v-model="form.thresholds.quality_warning" :min="0" :max="100" :step="5" size="large" />
                <div class="threshold-card-hint">质量分 &lt; {{ form.thresholds.quality_warning }} → <strong>警告</strong></div>
              </div>
              <div class="threshold-card veto">
                <div class="threshold-card-label">安全一票否决</div>
                <el-switch v-model="form.thresholds.safety_veto" size="large" style="margin: 8px 0" />
                <div class="threshold-card-hint">命中安全红线 → <strong>直接不采用</strong></div>
              </div>
            </div>
          </el-form>
        </el-card>

        <el-empty v-else description="请选择或新建配置" />
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listConfigs, createConfig, updateConfig, deleteConfig } from '@/api'

const WEIGHT_TARGET_TOTAL = 1
const WEIGHT_TOTAL_EPSILON = 0.000001

const configs = ref([])
const currentId = ref(null)
const form = ref(null)
const isNew = ref(false)
const saving = ref(false)

function defaultWeights() {
  return {
    semantic_consistency: {
      weight: 0.50,
      sub_weights: { entity_accuracy: 0.40, action_state: 0.35, style_context: 0.25 },
    },
    image_quality: {
      weight: 0.30,
      sub_weights: { physical_plausibility: 0.55, rendering_quality: 0.45 },
    },
    safety_compliance: {
      weight: 0.20,
      sub_weights: { content_safety: 0.60, ip_compliance: 0.40 },
    },
  }
}

function defaultThresholds() {
  return { overall_reject: 60, semantic_reject: 50, quality_warning: 55, safety_veto: true }
}

const weightGroupLabels = {
  semantic_consistency: '语义一致性',
  image_quality: '图像质量',
  safety_compliance: '安全合规',
}

function sumWeights(values) {
  return values.reduce((sum, value) => sum + Number(value || 0), 0)
}

function isWeightTotalValid(total) {
  return Math.abs(total - WEIGHT_TARGET_TOTAL) <= WEIGHT_TOTAL_EPSILON
}

function formatPercent(value) {
  return `${(value * 100).toFixed(0)}%`
}

const weightValidation = computed(() => {
  if (!form.value?.weights) {
    return {
      total: 0,
      totalValid: true,
      groupTotals: {},
      groupValid: {},
      valid: true,
    }
  }

  const groups = Object.keys(weightGroupLabels)
  const total = sumWeights(groups.map((key) => form.value.weights[key].weight))
  const groupTotals = Object.fromEntries(
    groups.map((key) => [key, sumWeights(Object.values(form.value.weights[key].sub_weights || {}))])
  )
  const groupValid = Object.fromEntries(
    groups.map((key) => [key, isWeightTotalValid(groupTotals[key])])
  )
  const totalValid = isWeightTotalValid(total)

  return {
    total,
    totalValid,
    groupTotals,
    groupValid,
    valid: totalValid && Object.values(groupValid).every(Boolean),
  }
})

const weightValidationText = computed(() => {
  if (!weightValidation.value.totalValid) {
    return `三大类权重当前合计 ${formatPercent(weightValidation.value.total)}，必须为 100%`
  }

  const invalidGroup = Object.keys(weightGroupLabels).find(
    (key) => !weightValidation.value.groupValid[key]
  )
  if (invalidGroup) {
    return `${weightGroupLabels[invalidGroup]}子类权重当前合计 ${formatPercent(weightValidation.value.groupTotals[invalidGroup])}，必须为 100%`
  }

  return '三大类权重合计与各子类权重合计均已满足 100%'
})

function isWeightGroupValid(groupKey) {
  return weightValidation.value.groupValid[groupKey] !== false
}

function getGroupValidationText(groupKey) {
  const total = weightValidation.value.groupTotals[groupKey] ?? 0
  return isWeightGroupValid(groupKey)
    ? `子类合计 ${formatPercent(total)}`
    : `子类合计 ${formatPercent(total)}，必须为 100%`
}

function validateWeightTotals() {
  if (weightValidation.value.valid) {
    return true
  }

  ElMessage.warning(weightValidationText.value)
  return false
}

function createNew() {
  isNew.value = true
  currentId.value = null
  form.value = {
    name: '',
    description: '',
    is_default: false,
    safety_enabled: true,
    llm_fallback_enabled: true,
    weights: defaultWeights(),
    thresholds: defaultThresholds(),
  }
}

function selectConfig(c) {
  isNew.value = false
  currentId.value = c.id
  // 深拷贝，防止直接修改列表数据
  form.value = JSON.parse(JSON.stringify({
    name: c.name,
    description: c.description || '',
    is_default: c.is_default,
    safety_enabled: c.safety_enabled,
    llm_fallback_enabled: c.llm_fallback_enabled,
    weights: c.weights || defaultWeights(),
    thresholds: c.thresholds || defaultThresholds(),
  }))
}

async function handleSave() {
  if (!form.value.name?.trim()) {
    return ElMessage.warning('请填写配置名称')
  }
  if (!validateWeightTotals()) {
    return
  }
  saving.value = true
  try {
    if (isNew.value) {
      await createConfig(form.value)
      ElMessage.success('创建成功')
    } else {
      await updateConfig(currentId.value, form.value)
      ElMessage.success('保存成功')
    }
    await loadConfigs()
  } catch {
    ElMessage.error('保存失败')
  } finally {
    saving.value = false
  }
}

async function handleDelete() {
  try {
    await ElMessageBox.confirm('确定删除此配置？此操作不可恢复。', '确认删除', {
      type: 'warning',
    })
    await deleteConfig(currentId.value)
    ElMessage.success('已删除')
    form.value = null
    currentId.value = null
    await loadConfigs()
  } catch {
    // 取消或失败
  }
}

async function loadConfigs() {
  try {
    configs.value = await listConfigs()
  } catch {
    configs.value = []
  }
}

function pctTip(val) {
  return formatPercent(val)
}

const semanticSubs = [
  { key: 'entity_accuracy', label: '实体准确性' },
  { key: 'action_state', label: '动作与状态' },
  { key: 'style_context', label: '风格与语境' },
]
const qualitySubs = [
  { key: 'physical_plausibility', label: '物理合理性' },
  { key: 'rendering_quality', label: '渲染质量' },
]
const safetySubs = [
  { key: 'content_safety', label: '内容安全' },
  { key: 'ip_compliance', label: '知识产权' },
]

function formatTime(t) {
  return t ? new Date(t).toLocaleString('zh-CN') : ''
}

onMounted(loadConfigs)
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.config-item {
  padding: 12px;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.2s;
  border: 1px solid transparent;
  margin-bottom: 8px;
}
.config-item:hover {
  background: #f5f7fa;
}
.config-item.active {
  background: #ecf5ff;
  border-color: #409EFF;
}
.config-name {
  font-weight: 500;
  margin-bottom: 4px;
}
.config-time {
  font-size: 12px;
  color: #909399;
}
.switch-hint {
  margin-left: 12px;
  color: #909399;
  font-size: 12px;
}

.weight-summary {
  margin-bottom: 12px;
}

.weight-desc {
  color: #909399;
  font-size: 13px;
  margin: 0 0 16px;
}

/* 权重分组卡片 */
.weight-group {
  border: 1px solid #ebeef5;
  border-radius: 10px;
  margin-bottom: 16px;
  overflow: hidden;
}
.weight-group.invalid {
  border-color: #f56c6c;
}
.weight-group-header {
  display: flex;
  align-items: center;
  padding: 12px 16px;
  gap: 10px;
}
.weight-group-header.semantic { background: #ecf5ff; }
.weight-group-header.quality  { background: #f0f9eb; }
.weight-group-header.safety   { background: #fef0f0; }
.weight-group-icon { font-size: 18px; }
.weight-group-title {
  font-weight: 600;
  font-size: 14px;
  min-width: 80px;
}
.weight-group-slider {
  flex: 1;
  max-width: 240px;
}
.weight-group-body {
  padding: 8px 16px 12px 44px;
}
.sub-weight-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 4px;
}
.sub-weight-label {
  min-width: 80px;
  font-size: 13px;
  color: #606266;
}
.sub-slider {
  flex: 1;
  max-width: 200px;
}
.weight-group-footer {
  margin-top: 8px;
  color: #67c23a;
  font-size: 12px;
  font-weight: 600;
}
.weight-group-footer.invalid {
  color: #f56c6c;
}
.weight-val {
  min-width: 42px;
  text-align: right;
  font-weight: 600;
  font-size: 13px;
}
.weight-val.primary { font-size: 15px; color: #303133; }
.weight-val.sub { color: #909399; }

/* 阈值网格 */
.threshold-desc {
  color: #909399;
  font-size: 13px;
  margin: 0 0 16px;
}
.threshold-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
  margin-bottom: 16px;
}
.threshold-card {
  border-radius: 10px;
  padding: 16px;
  text-align: center;
}
.threshold-card.reject  { background: #fef0f0; border: 1px solid #fde2e2; }
.threshold-card.warning { background: #fdf6ec; border: 1px solid #faecd8; }
.threshold-card.veto    { background: #fef0f0; border: 1px solid #fde2e2; }
.threshold-card-label {
  font-weight: 600;
  margin-bottom: 8px;
  font-size: 14px;
}
.threshold-card-hint {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
}
</style>
