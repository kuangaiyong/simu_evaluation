<template>
  <div class="result-detail-page" v-loading="loading">
    <el-page-header @back="$router.back()" style="margin-bottom: 20px">
      <template #content>
        <div style="display: flex; align-items: center; gap: 12px">
          <span>评价详情 #{{ resultId }}</span>
          <el-button type="danger" size="small" @click="handleDelete">删除</el-button>
        </div>
      </template>
    </el-page-header>

    <template v-if="result">
      <!-- 顶部概览 -->
      <el-row :gutter="20">
        <el-col :span="8">
          <el-card>
            <template #header>生成图片</template>
            <el-image
              v-if="result.generated_image_url"
              :src="result.generated_image_url"
              fit="contain"
              style="width: 100%; max-height: 400px"
              :preview-src-list="[result.generated_image_url]"
              preview-teleported
            />
            <el-empty v-else description="图片不可预览" :image-size="80" />
          </el-card>
        </el-col>

        <el-col :span="8" v-if="referenceUrls.length">
          <el-card>
            <template #header>参考图片{{ referenceUrls.length > 1 ? ` (${referenceUrls.length} 张)` : '' }}</template>
            <!-- 单张参考图 -->
            <el-image
              v-if="referenceUrls.length === 1"
              :src="referenceUrls[0]"
              fit="contain"
              style="width: 100%; max-height: 400px"
              :preview-src-list="referenceUrls"
              preview-teleported
            />
            <!-- 多张参考图网格 -->
            <div v-else class="ref-images-grid">
              <el-image
                v-for="(url, idx) in referenceUrls"
                :key="idx"
                :src="url"
                fit="cover"
                class="ref-image-item"
                :preview-src-list="referenceUrls"
                :initial-index="idx"
                preview-teleported
              />
            </div>
          </el-card>
        </el-col>

        <el-col :span="referenceUrls.length ? 8 : 16">
          <el-card>
            <template #header>
              <div class="verdict-header">
                <span>评价结论</span>
                <el-tag :type="verdictTag(result.verdict)" size="large">
                  {{ verdictLabel(result.verdict) }}
                </el-tag>
              </div>
            </template>

            <div class="overall-score-box" :style="{ color: scoreColor(result.overall_score) }">
              {{ result.overall_score?.toFixed(1) }}
              <div class="score-sub">综合分</div>
            </div>

            <!-- 三维度 -->
            <el-row :gutter="12" style="margin-top: 16px">
              <el-col :span="8">
                <div class="mini-dim">
                  <el-progress
                    type="circle"
                    :percentage="Math.round(result.semantic_score)"
                    :color="scoreColor(result.semantic_score)"
                    :width="70"
                    :stroke-width="6"
                  />
                  <div class="mini-label">语义</div>
                </div>
              </el-col>
              <el-col :span="8">
                <div class="mini-dim">
                  <el-progress
                    type="circle"
                    :percentage="Math.round(result.quality_score)"
                    :color="scoreColor(result.quality_score)"
                    :width="70"
                    :stroke-width="6"
                  />
                  <div class="mini-label">质量</div>
                </div>
              </el-col>
              <el-col :span="8">
                <div class="mini-dim">
                  <el-progress
                    type="circle"
                    :percentage="Math.round(result.safety_score || 0)"
                    :color="scoreColor(result.safety_score || 0)"
                    :width="70"
                    :stroke-width="6"
                  />
                  <div class="mini-label">安全</div>
                </div>
              </el-col>
            </el-row>

            <el-alert
              v-if="result.reject_reasons"
              :title="result.verdict === 'reject' ? '不采用理由' : '警告信息'"
              :type="result.verdict === 'reject' ? 'error' : 'warning'"
              :description="result.reject_reasons"
              show-icon
              :closable="false"
              style="margin-top: 16px"
            />
          </el-card>
        </el-col>
      </el-row>

      <!-- 提示词 -->
      <el-card style="margin-top: 20px">
        <template #header>输入提示词</template>
        <div class="prompt-text">{{ result.prompt }}</div>
      </el-card>

      <!-- 维度详情 -->
      <el-row :gutter="20" style="margin-top: 20px">
        <el-col :span="8">
          <el-card>
            <template #header>语义一致性 — {{ result.semantic_score?.toFixed(1) }}</template>
            <div v-for="item in semanticItems" :key="item.key" class="detail-row">
              <span class="detail-label">{{ item.label }}</span>
              <div class="detail-right">
                <el-tag size="small" :type="(result.semantic_detail?.[item.key]?.score || 0) >= 60 ? 'success' : 'danger'">
                  {{ result.semantic_detail?.[item.key]?.score?.toFixed(1) ?? '-' }}
                </el-tag>
                <div class="detail-desc">{{ result.semantic_detail?.[item.key]?.details || '' }}</div>
              </div>
            </div>
          </el-card>
        </el-col>
        <el-col :span="8">
          <el-card>
            <template #header>图像质量 — {{ result.quality_score?.toFixed(1) }}</template>
            <div v-for="item in qualityItems" :key="item.key" class="detail-row">
              <span class="detail-label">{{ item.label }}</span>
              <div class="detail-right">
                <el-tag size="small" :type="(result.quality_detail?.[item.key]?.score || 0) >= 60 ? 'success' : 'danger'">
                  {{ result.quality_detail?.[item.key]?.score?.toFixed(1) ?? '-' }}
                </el-tag>
                <div class="detail-desc">{{ result.quality_detail?.[item.key]?.details || '' }}</div>
              </div>
            </div>
          </el-card>
        </el-col>
        <el-col :span="8">
          <el-card v-if="result.safety_detail">
            <template #header>安全合规 — {{ result.safety_score?.toFixed(1) }}</template>
            <div v-for="item in safetyItems" :key="item.key" class="detail-row">
              <span class="detail-label">{{ item.label }}</span>
              <div class="detail-right">
                <el-tag size="small" :type="(result.safety_detail?.[item.key]?.score || 0) >= 60 ? 'success' : 'danger'">
                  {{ result.safety_detail?.[item.key]?.score?.toFixed(1) ?? '-' }}
                </el-tag>
                <div class="detail-desc">{{ result.safety_detail?.[item.key]?.details || '' }}</div>
              </div>
            </div>
          </el-card>
          <el-card v-else>
            <template #header>安全合规</template>
            <el-empty description="安全检查已关闭" :image-size="60" />
          </el-card>
        </el-col>
      </el-row>

      <!-- 雷达图 -->
      <el-row :gutter="20" style="margin-top: 20px">
        <el-col :span="24">
          <el-card>
            <template #header>维度雷达图</template>
            <div ref="radarRef" class="chart-box"></div>
          </el-card>
        </el-col>
      </el-row>

      <!-- 元数据 -->
      <el-card style="margin-top: 20px">
        <template #header>评价元数据</template>
        <el-descriptions :column="2" border>
          <el-descriptions-item label="评价时间">{{ formatTime(result.created_at) || '-' }}</el-descriptions-item>
          <el-descriptions-item label="总耗时">{{ result.total_latency_ms }} ms</el-descriptions-item>
          <el-descriptions-item label="决策结论">
            <el-tag :type="verdictTag(result.verdict)" size="small">{{ verdictLabel(result.verdict) }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item v-if="result.reject_reasons" label="决策原因" :span="2">
            {{ result.reject_reasons }}
          </el-descriptions-item>
        </el-descriptions>
      </el-card>
    </template>

    <el-empty v-else-if="!loading" description="未找到评价结果" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import * as echarts from 'echarts'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getResult, deleteResult } from '@/api'
import {
  scoreColor,
  verdictTag,
  verdictLabel,
  formatTime,
  semanticItems,
  qualityItems,
  safetyItems,
} from '@/composables/useEvaluation'

const route = useRoute()
const router = useRouter()
const resultId = route.params.id

const result = ref(null)
const loading = ref(true)
const radarRef = ref(null)
let radarChart = null

// 参考图片列表: 优先使用新 reference_image_urls 数组，回退到旧 reference_image_url
const referenceUrls = computed(() => {
  if (!result.value) return []
  if (result.value.reference_image_urls?.length) return result.value.reference_image_urls
  if (result.value.reference_image_url) return [result.value.reference_image_url]
  return []
})

// 子维度配置 — 从 composable 导入

async function handleDelete() {
  try {
    await ElMessageBox.confirm('确定要删除这条评价结果吗？删除后不可恢复。', '确认删除', {
      type: 'warning',
    })
    await deleteResult(resultId)
    ElMessage.success('删除成功')
    router.push('/results')
  } catch {
    // 用户取消
  }
}

async function loadResult() {
  loading.value = true
  try {
    result.value = await getResult(resultId)
    await nextTick()
    renderRadar()
  } catch {
    result.value = null
  } finally {
    loading.value = false
  }
}

function renderRadar() {
  if (!radarRef.value || !result.value) return
  radarChart = echarts.init(radarRef.value)

  // 收集子维度分数
  const sd = result.value.semantic_detail || {}
  const qd = result.value.quality_detail || {}
  const safd = result.value.safety_detail || {}

  const indicators = [
    { name: '实体准确性', max: 100 },
    { name: '动作状态', max: 100 },
    { name: '风格语境', max: 100 },
    { name: '物理合理性', max: 100 },
    { name: '渲染质量', max: 100 },
  ]
  const values = [
    sd.entity_accuracy?.score || 0,
    sd.action_state?.score || 0,
    sd.style_context?.score || 0,
    qd.physical_plausibility?.score || 0,
    qd.rendering_quality?.score || 0,
  ]

  if (safd.content_safety) {
    indicators.push({ name: '内容安全', max: 100 }, { name: '知识产权', max: 100 })
    values.push(safd.content_safety?.score || 0, safd.ip_compliance?.score || 0)
  }

  radarChart.setOption({
    tooltip: {},
    radar: { indicator: indicators, shape: 'polygon' },
    series: [{
      type: 'radar',
      data: [{
        value: values,
        name: '各维度评分',
        areaStyle: { opacity: 0.2 },
      }],
    }],
  })
}

// scoreColor, verdictTag, verdictLabel, formatTime — 从 composable 导入

function handleResize() {
  radarChart?.resize()
}

onMounted(() => {
  loadResult()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  radarChart?.dispose()
})
</script>

<style scoped>
.verdict-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.overall-score-box {
  text-align: center;
  font-size: 48px;
  font-weight: 700;
  line-height: 1;
  margin: 12px 0 4px;
}
.score-sub {
  font-size: 13px;
  color: #999;
  font-weight: 400;
  margin-top: 4px;
}
.mini-dim {
  text-align: center;
}
.mini-label {
  margin-top: 6px;
  font-size: 13px;
  color: #606266;
}
.prompt-text {
  font-size: 15px;
  line-height: 1.6;
  color: #303133;
  white-space: pre-wrap;
}
.chart-box {
  height: 320px;
}
.detail-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  padding: 10px 0;
  border-bottom: 1px solid #f0f0f0;
}
.detail-row:last-child {
  border-bottom: none;
}
.detail-label {
  font-weight: 500;
  min-width: 80px;
}
.detail-right {
  text-align: right;
}
.detail-desc {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
  max-width: 240px;
  text-align: right;
}
.ref-images-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
  gap: 8px;
}
.ref-image-item {
  width: 100%;
  height: 120px;
  border-radius: 4px;
  cursor: pointer;
}
</style>
