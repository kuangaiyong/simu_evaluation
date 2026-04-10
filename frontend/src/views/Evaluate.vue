<template>
  <div class="evaluate-page">
    <el-row :gutter="24">
      <!-- 左侧：输入表单 -->
      <el-col :span="10">
        <el-card>
          <template #header>提交评价</template>
          <el-form :model="form" label-width="100px" @submit.prevent="handleSubmit">
            <el-form-item label="提示词" required>
              <el-input
                v-model="form.prompt"
                type="textarea"
                :rows="4"
                placeholder="输入生成图片时使用的提示词"
              />
            </el-form-item>

            <el-form-item label="生成图片" required>
              <el-upload
                ref="genUploadRef"
                :auto-upload="false"
                :limit="1"
                accept="image/*"
                :on-change="(file) => handleFileChange(file, 'generated')"
                :on-remove="() => (genPreview = '')"
                list-type="picture-card"
              >
                <el-icon><Plus /></el-icon>
              </el-upload>
              <div style="margin-top: 8px">
                <el-input v-model="form.generated_image_url" placeholder="或输入图片 URL" />
              </div>
            </el-form-item>

            <el-form-item label="参考图片">
              <el-upload
                ref="refUploadRef"
                :auto-upload="false"
                :limit="1"
                accept="image/*"
                :on-change="(file) => handleFileChange(file, 'reference')"
                :on-remove="() => (refPreview = '')"
                list-type="picture-card"
              >
                <el-icon><Plus /></el-icon>
              </el-upload>
              <div style="margin-top: 8px">
                <el-input v-model="form.reference_image_url" placeholder="可选：参考图片 URL" />
              </div>
            </el-form-item>

            <el-form-item label="评价配置">
              <el-select v-model="form.config_id" placeholder="默认配置" clearable style="width: 100%">
                <el-option
                  v-for="c in configs"
                  :key="c.id"
                  :label="c.name + (c.is_default ? ' (默认)' : '')"
                  :value="c.id"
                />
              </el-select>
            </el-form-item>

            <el-form-item>
              <el-button type="primary" :loading="loading" @click="handleSubmit">
                开始评价
              </el-button>
              <el-button @click="resetForm">重置</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>

      <!-- 右侧：评价结果 -->
      <el-col :span="14">
        <el-card v-if="result">
          <template #header>
            <div class="result-header">
              <span>评价结果</span>
              <el-tag :type="verdictTag(result.verdict)" size="large">
                {{ verdictLabel(result.verdict) }}
              </el-tag>
            </div>
          </template>

          <!-- 综合分 -->
          <div class="overall-score" :style="{ color: scoreColor(result.overall_score) }">
            {{ result.overall_score?.toFixed(1) }}
            <span class="score-label">综合分</span>
          </div>

          <!-- 三维度分数 -->
          <el-row :gutter="16" style="margin: 20px 0">
            <el-col :span="8">
              <div class="dim-score">
                <el-progress
                  type="dashboard"
                  :percentage="result.semantic_score"
                  :color="scoreColor(result.semantic_score)"
                  :width="100"
                />
                <div class="dim-label">语义一致性</div>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="dim-score">
                <el-progress
                  type="dashboard"
                  :percentage="result.quality_score"
                  :color="scoreColor(result.quality_score)"
                  :width="100"
                />
                <div class="dim-label">图像质量</div>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="dim-score">
                <el-progress
                  type="dashboard"
                  :percentage="result.safety_score || 0"
                  :color="scoreColor(result.safety_score || 0)"
                  :width="100"
                />
                <div class="dim-label">安全合规</div>
              </div>
            </el-col>
          </el-row>

          <!-- 详细评分 -->
          <el-collapse>
            <el-collapse-item title="语义一致性详情" name="semantic">
              <div v-for="item in semanticItems" :key="item.key" class="score-item">
                <span class="score-item-label">{{ item.label }}</span>
                <div class="score-item-right">
                  <el-tag size="small" :type="(result.semantic_detail?.[item.key]?.score ?? 0) >= 60 ? 'success' : 'danger'">
                    {{ result.semantic_detail?.[item.key]?.score?.toFixed(1) ?? '-' }}
                  </el-tag>
                  <span class="score-item-details">{{ result.semantic_detail?.[item.key]?.details || '' }}</span>
                </div>
              </div>
            </el-collapse-item>
            <el-collapse-item title="图像质量详情" name="quality">
              <div v-for="item in qualityItems" :key="item.key" class="score-item">
                <span class="score-item-label">{{ item.label }}</span>
                <div class="score-item-right">
                  <el-tag size="small" :type="(result.quality_detail?.[item.key]?.score ?? 0) >= 60 ? 'success' : 'danger'">
                    {{ result.quality_detail?.[item.key]?.score?.toFixed(1) ?? '-' }}
                  </el-tag>
                  <span class="score-item-details">{{ result.quality_detail?.[item.key]?.details || '' }}</span>
                </div>
              </div>
            </el-collapse-item>
            <el-collapse-item v-if="result.safety_detail" title="安全合规详情" name="safety">
              <div v-for="item in safetyItems" :key="item.key" class="score-item">
                <span class="score-item-label">{{ item.label }}</span>
                <div class="score-item-right">
                  <el-tag size="small" :type="(result.safety_detail?.[item.key]?.score ?? 0) >= 60 ? 'success' : 'danger'">
                    {{ result.safety_detail?.[item.key]?.score?.toFixed(1) ?? '-' }}
                  </el-tag>
                  <span class="score-item-details">{{ result.safety_detail?.[item.key]?.details || '' }}</span>
                </div>
              </div>
            </el-collapse-item>
            <el-collapse-item title="Pipeline 原始分数" name="pipeline">
              <el-alert
                v-if="!hasPipelineScores"
                type="info"
                :closable="false"
                show-icon
                description="当前为 LLM-First 统一评价模式，不使用传统 Pipeline 模型评分"
                style="margin-bottom: 8px"
              />
              <el-descriptions v-else :column="2" border size="small">
                <el-descriptions-item label="CLIP Score">
                  {{ result.pipeline_scores?.clip_score?.toFixed(4) ?? '-' }}
                </el-descriptions-item>
                <el-descriptions-item label="BLIP NLI">
                  {{ result.pipeline_scores?.blip_nli_label ?? '-' }}
                  ({{ result.pipeline_scores?.blip_nli_score?.toFixed(2) ?? '-' }})
                </el-descriptions-item>
                <el-descriptions-item label="MUSIQ">
                  {{ result.pipeline_scores?.musiq_score?.toFixed(2) ?? '-' }}
                </el-descriptions-item>
                <el-descriptions-item label="SSIM">
                  {{ result.pipeline_scores?.ssim_score?.toFixed(4) ?? '-' }}
                </el-descriptions-item>
                <el-descriptions-item label="LPIPS">
                  {{ result.pipeline_scores?.lpips_score?.toFixed(4) ?? '-' }}
                </el-descriptions-item>
                <el-descriptions-item label="NudeNet">
                  {{ result.pipeline_scores?.nudenet_score?.toFixed(2) ?? '-' }}
                </el-descriptions-item>
              </el-descriptions>
            </el-collapse-item>
          </el-collapse>

          <!-- 不采用理由 -->
          <el-alert
            v-if="result.reject_reasons"
            :title="result.verdict === 'reject' ? '不采用理由' : '警告'"
            :type="result.verdict === 'reject' ? 'error' : 'warning'"
            :description="result.reject_reasons"
            show-icon
            :closable="false"
            style="margin-top: 16px"
          />

          <!-- LLM 评价摘要 -->
          <div v-if="result.llm_triggered" class="llm-info">
            <el-icon><InfoFilled /></el-icon>
            <span>LLM 评价模式: {{ result.llm_trigger_reason }}</span>
          </div>

          <div class="latency">耗时: {{ result.total_latency_ms }} ms</div>
        </el-card>

        <el-empty v-else description="提交评价后查看结果" />
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { evaluateImage, listConfigs } from '@/api'

const form = ref({
  prompt: '',
  generated_image_url: '',
  reference_image_url: '',
  config_id: null,
})

const loading = ref(false)
const result = ref(null)
const configs = ref([])

const genUploadRef = ref(null)
const refUploadRef = ref(null)

// 子维度配置
const semanticItems = [
  { key: 'entity_accuracy', label: '实体准确性' },
  { key: 'action_state', label: '动作与状态' },
  { key: 'style_context', label: '风格与语境' },
]
const qualityItems = [
  { key: 'physical_plausibility', label: '物理合理性' },
  { key: 'rendering_quality', label: '渲染质量' },
]
const safetyItems = [
  { key: 'content_safety', label: '内容安全' },
  { key: 'ip_compliance', label: '知识产权' },
]

import { computed } from 'vue'
const hasPipelineScores = computed(() => {
  const ps = result.value?.pipeline_scores
  if (!ps) return false
  return ps.clip_score != null || ps.musiq_score != null || ps.ssim_score != null
})

function handleFileChange(file, type) {
  // 将本地文件转换为可用的本地路径或 Data URL
  const reader = new FileReader()
  reader.onload = (e) => {
    if (type === 'generated') {
      form.value.generated_image_url = e.target.result
    } else {
      form.value.reference_image_url = e.target.result
    }
  }
  reader.readAsDataURL(file.raw)
}

async function handleSubmit() {
  if (!form.value.prompt.trim()) {
    return ElMessage.warning('请输入提示词')
  }
  if (!form.value.generated_image_url) {
    return ElMessage.warning('请上传或输入生成图片')
  }

  loading.value = true
  result.value = null
  try {
    const payload = {
      prompt: form.value.prompt,
      generated_image_url: form.value.generated_image_url,
    }
    if (form.value.reference_image_url) {
      payload.reference_image_url = form.value.reference_image_url
    }
    if (form.value.config_id) {
      payload.config_id = form.value.config_id
    }
    result.value = await evaluateImage(payload)
    ElMessage.success('评价完成')
  } catch {
    ElMessage.error('评价失败，请检查后端服务')
  } finally {
    loading.value = false
  }
}

function resetForm() {
  form.value = { prompt: '', generated_image_url: '', reference_image_url: '', config_id: null }
  result.value = null
  genUploadRef.value?.clearFiles()
  refUploadRef.value?.clearFiles()
}

function scoreColor(score) {
  if (score >= 80) return '#67C23A'
  if (score >= 60) return '#E6A23C'
  return '#F56C6C'
}

function verdictTag(v) {
  return { adopt: 'success', reject: 'danger', warning: 'warning' }[v] || 'info'
}

function verdictLabel(v) {
  return { adopt: '采用', reject: '不采用', warning: '警告' }[v] || v
}

onMounted(async () => {
  try {
    configs.value = await listConfigs()
  } catch {
    // 配置接口可能未就绪
  }
})
</script>

<style scoped>
.result-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.overall-score {
  text-align: center;
  font-size: 56px;
  font-weight: 700;
  line-height: 1;
  margin: 16px 0 8px;
}
.score-label {
  display: block;
  font-size: 14px;
  color: #999;
  font-weight: 400;
  margin-top: 4px;
}
.dim-score {
  text-align: center;
}
.dim-label {
  margin-top: 8px;
  font-size: 14px;
  color: #606266;
}
.llm-info {
  margin-top: 12px;
  color: #909399;
  font-size: 13px;
  display: flex;
  align-items: center;
  gap: 4px;
}
.latency {
  margin-top: 8px;
  text-align: right;
  color: #c0c4cc;
  font-size: 12px;
}
.score-item {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  padding: 8px 0;
  border-bottom: 1px solid #f0f0f0;
}
.score-item:last-child {
  border-bottom: none;
}
.score-item-label {
  font-weight: 500;
  min-width: 80px;
  flex-shrink: 0;
}
.score-item-right {
  text-align: right;
  flex: 1;
  margin-left: 12px;
}
.score-item-details {
  display: block;
  margin-top: 4px;
  color: #909399;
  font-size: 12px;
  line-height: 1.4;
}
</style>
