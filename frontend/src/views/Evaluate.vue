<template>
  <div class="evaluate-page">
    <el-row :gutter="24">
      <!-- 左侧：输入表单 -->
      <el-col :span="10">
        <el-card>
          <template #header>
            <span>{{ route.query.re_evaluate ? '重新评价' : '提交评价' }}</span>
          </template>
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
                v-model:file-list="generatedFileList"
                :auto-upload="false"
                :limit="9"
                accept="image/*"
                :on-change="(file) => handleFileChange(file, 'generated')"
                :on-remove="(file) => handleFileRemove(file, 'generated')"
                :on-preview="handlePreview"
                :on-exceed="() => ElMessage.warning('生成图片最多上传 9 张')"
                list-type="picture-card"
                multiple
              >
                <el-icon><Plus /></el-icon>
                <template #tip>
                  <div class="upload-tip">最多 9 张，{{ form.generated_image_urls.length }}/9</div>
                </template>
              </el-upload>
              <div style="margin-top: 8px">
                <el-input
                  v-model="genUrlInput"
                  placeholder="或输入图片 URL（多个用逗号分隔）"
                  @keyup.enter="addUrlsFromInput('generated')"
                >
                  <template #append>
                    <el-button @click="addUrlsFromInput('generated')">添加</el-button>
                  </template>
                </el-input>
                <div v-if="form.generated_image_urls.length" class="url-preview-list">
                  <div v-for="(url, idx) in form.generated_image_urls" :key="'gen-' + idx" class="url-preview-item">
                    <el-image
                      v-if="isImageUrl(url)"
                      :src="url"
                      fit="cover"
                      class="url-preview-thumb"
                      :preview-src-list="[url]"
                      preview-teleported
                    />
                    <span v-else class="url-preview-text">{{ truncateUrl(url) }}</span>
                    <el-icon class="url-preview-close" @click="removeUrl('generated', idx)"><Close /></el-icon>
                  </div>
                </div>
              </div>
            </el-form-item>

            <el-form-item label="参考图片">
              <el-upload
                ref="refUploadRef"
                v-model:file-list="referenceFileList"
                :auto-upload="false"
                :limit="9"
                accept="image/*"
                :on-change="(file) => handleFileChange(file, 'reference')"
                :on-remove="(file) => handleFileRemove(file, 'reference')"
                :on-preview="handlePreview"
                :on-exceed="() => ElMessage.warning('参考图片最多上传 9 张')"
                list-type="picture-card"
                multiple
              >
                <el-icon><Plus /></el-icon>
                <template #tip>
                  <div class="upload-tip">最多 9 张，{{ form.reference_image_urls.length }}/9</div>
                </template>
              </el-upload>
              <div style="margin-top: 8px">
                <el-input
                  v-model="refUrlInput"
                  placeholder="可选：参考图片 URL（多个用逗号分隔）"
                  @keyup.enter="addUrlsFromInput('reference')"
                >
                  <template #append>
                    <el-button @click="addUrlsFromInput('reference')">添加</el-button>
                  </template>
                </el-input>
                <div v-if="form.reference_image_urls.length" class="url-preview-list">
                  <div v-for="(url, idx) in form.reference_image_urls" :key="'ref-' + idx" class="url-preview-item">
                    <el-image
                      v-if="isImageUrl(url)"
                      :src="url"
                      fit="cover"
                      class="url-preview-thumb"
                      :preview-src-list="[url]"
                      preview-teleported
                    />
                    <span v-else class="url-preview-text">{{ truncateUrl(url) }}</span>
                    <el-icon class="url-preview-close" @click="removeUrl('reference', idx)"><Close /></el-icon>
                  </div>
                </div>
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
        <!-- 多图进度条 -->
        <el-card v-if="progressInfo" style="margin-bottom: 16px">
          <div style="display: flex; align-items: center; gap: 12px">
            <el-icon class="is-loading"><Loading /></el-icon>
            <span>{{ progressInfo.message }}</span>
          </div>
          <el-progress
            :percentage="progressInfo.total ? Math.round((progressInfo.completed / progressInfo.total) * 100) : 0"
            :format="() => `${progressInfo.completed || 0}/${progressInfo.total || 0}`"
            style="margin-top: 8px"
          />
        </el-card>

        <el-card v-if="multiResults.length > 0">
          <template #header>
            <div class="result-header">
              <span>评价结果{{ multiResults.length > 1 ? `（共 ${multiResults.length} 张）` : '' }}</span>
              <el-tag :type="verdictTag(currentResult.verdict)" size="large">
                {{ verdictLabel(currentResult.verdict) }}
              </el-tag>
            </div>
          </template>

          <!-- 多图 tabs -->
          <el-tabs
            v-if="multiResults.length > 1"
            v-model="activeResultTab"
            type="card"
            style="margin-bottom: 16px"
          >
            <el-tab-pane
              v-for="(res, idx) in multiResults"
              :key="idx"
              :label="'图片 ' + (idx + 1)"
              :name="String(idx)"
            />
          </el-tabs>

          <!-- 当前结果内容 -->
          <div class="overall-score" :style="{ color: scoreColor(currentResult.overall_score) }">
            {{ currentResult.overall_score?.toFixed(1) }}
            <span class="score-label">综合分</span>
          </div>

          <el-row :gutter="16" style="margin: 20px 0">
            <el-col :span="8">
              <div class="dim-score">
                <el-progress
                  type="dashboard"
                  :percentage="currentResult.semantic_score"
                  :color="scoreColor(currentResult.semantic_score)"
                  :width="100"
                />
                <div class="dim-label">语义一致性</div>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="dim-score">
                <el-progress
                  type="dashboard"
                  :percentage="currentResult.quality_score"
                  :color="scoreColor(currentResult.quality_score)"
                  :width="100"
                />
                <div class="dim-label">图像质量</div>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="dim-score">
                <el-progress
                  type="dashboard"
                  :percentage="currentResult.safety_score || 0"
                  :color="scoreColor(currentResult.safety_score || 0)"
                  :width="100"
                />
                <div class="dim-label">安全合规</div>
              </div>
            </el-col>
          </el-row>

          <el-collapse>
            <el-collapse-item title="语义一致性详情" name="semantic">
              <div v-for="item in semanticItems" :key="item.key" class="score-item">
                <span class="score-item-label">{{ item.label }}</span>
                <div class="score-item-right">
                  <el-tag size="small" :type="(currentResult.semantic_detail?.[item.key]?.score ?? 0) >= 60 ? 'success' : 'danger'">
                    {{ currentResult.semantic_detail?.[item.key]?.score?.toFixed(1) ?? '-' }}
                  </el-tag>
                  <span class="score-item-details">{{ currentResult.semantic_detail?.[item.key]?.details || '' }}</span>
                </div>
              </div>
            </el-collapse-item>
            <el-collapse-item title="图像质量详情" name="quality">
              <div v-for="item in qualityItems" :key="item.key" class="score-item">
                <span class="score-item-label">{{ item.label }}</span>
                <div class="score-item-right">
                  <el-tag size="small" :type="(currentResult.quality_detail?.[item.key]?.score ?? 0) >= 60 ? 'success' : 'danger'">
                    {{ currentResult.quality_detail?.[item.key]?.score?.toFixed(1) ?? '-' }}
                  </el-tag>
                  <span class="score-item-details">{{ currentResult.quality_detail?.[item.key]?.details || '' }}</span>
                </div>
              </div>
            </el-collapse-item>
            <el-collapse-item v-if="currentResult.safety_detail" title="安全合规详情" name="safety">
              <div v-for="item in safetyItems" :key="item.key" class="score-item">
                <span class="score-item-label">{{ item.label }}</span>
                <div class="score-item-right">
                  <el-tag size="small" :type="(currentResult.safety_detail?.[item.key]?.score ?? 0) >= 60 ? 'success' : 'danger'">
                    {{ currentResult.safety_detail?.[item.key]?.score?.toFixed(1) ?? '-' }}
                  </el-tag>
                  <span class="score-item-details">{{ currentResult.safety_detail?.[item.key]?.details || '' }}</span>
                </div>
              </div>
            </el-collapse-item>
          </el-collapse>

          <el-alert
            v-if="currentResult.reject_reasons"
            :title="currentResult.verdict === 'reject' ? '不采用理由' : '警告'"
            :type="currentResult.verdict === 'reject' ? 'error' : 'warning'"
            :description="currentResult.reject_reasons"
            show-icon
            :closable="false"
            style="margin-top: 16px"
          />

          <div v-if="currentResult.llm_triggered" class="llm-info">
            <el-icon><InfoFilled /></el-icon>
            <span>LLM 评价模式: {{ currentResult.llm_trigger_reason }}</span>
          </div>

          <div class="latency">耗时: {{ currentResult.total_latency_ms }} ms</div>
        </el-card>

        <el-empty v-else description="提交评价后查看结果" />
      </el-col>
    </el-row>

    <!-- 图片全屏预览 -->
    <el-image-viewer
      v-if="previewVisible"
      :url-list="previewUrls"
      @close="previewVisible = false"
      teleported
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ElImageViewer } from 'element-plus'
import { evaluateImage, evaluateImageStream, listConfigs, getResult } from '@/api'
import {
  scoreColor,
  verdictTag,
  verdictLabel,
  semanticItems,
  qualityItems,
  safetyItems,
} from '@/composables/useEvaluation'

const route = useRoute()

const form = ref({
  prompt: '',
  generated_image_urls: [],   // 多图: data URLs 或远程 URLs
  reference_image_urls: [],   // 多图: data URLs 或远程 URLs
  config_id: null,
})

// URL 输入框绑定
const genUrlInput = ref('')
const refUrlInput = ref('')

const loading = ref(false)
const multiResults = ref([])        // 存放所有评价结果
const activeResultTab = ref('0')    // 当前 tab 索引
const configs = ref([])
const progressInfo = ref(null)      // SSE 进度: {completed, total, message}
let sseController = null            // SSE AbortController

const genUploadRef = ref(null)
const refUploadRef = ref(null)

// 当前显示的结果（根据 tab 选择）
const currentResult = computed(() => {
  const idx = parseInt(activeResultTab.value) || 0
  return multiResults.value[idx] || {}
})

// 图片预览
const previewVisible = ref(false)
const previewUrls = ref([])
const generatedFileList = ref([])
const referenceFileList = ref([])

// 文件 UID → dataURL 映射，用于移除时定位
const fileMap = new Map()

function normalizeUploadUrl(url) {
  return url.startsWith('/') ? window.location.origin + url : url
}

function buildUploadFile(url, idx) {
  const uid = `re-eval-${idx}-${url}`
  fileMap.set(uid, url)
  return {
    name: `image-${idx + 1}`,
    url: normalizeUploadUrl(url),
    status: 'success',
    uid,
  }
}

function handlePreview(file) {
  previewUrls.value = [file.url || '']
  previewVisible.value = true
}

function handleFileChange(file, type) {
  if (!file.raw) return
  const reader = new FileReader()
  reader.onload = (e) => {
    const dataUrl = e.target.result
    fileMap.set(file.uid, dataUrl)
    if (type === 'generated') {
      form.value.generated_image_urls.push(dataUrl)
    } else {
      form.value.reference_image_urls.push(dataUrl)
    }
  }
  reader.readAsDataURL(file.raw)
}

function handleFileRemove(file, type) {
  const dataUrl = fileMap.get(file.uid)
  if (!dataUrl) return
  fileMap.delete(file.uid)
  const arr = type === 'generated' ? form.value.generated_image_urls : form.value.reference_image_urls
  const idx = arr.indexOf(dataUrl)
  if (idx !== -1) arr.splice(idx, 1)
}

function addUrlsFromInput(type) {
  const input = type === 'generated' ? genUrlInput : refUrlInput
  const urls = input.value.split(',').map(u => u.trim()).filter(Boolean)
  if (!urls.length) return

  const arr = type === 'generated' ? form.value.generated_image_urls : form.value.reference_image_urls
  const remaining = 9 - arr.length
  if (remaining <= 0) {
    ElMessage.warning('已达最大数量 9 张')
    return
  }
  const toAdd = urls.slice(0, remaining)
  arr.push(...toAdd)
  const fileList = type === 'generated' ? generatedFileList : referenceFileList
  const startIdx = fileList.value.length
  fileList.value.push(...toAdd.map((url, idx) => buildUploadFile(url, startIdx + idx)))
  input.value = ''
  if (urls.length > remaining) {
    ElMessage.warning(`仅添加了 ${remaining} 张，已达上限`)
  }
}

function removeUrl(type, idx) {
  const arr = type === 'generated' ? form.value.generated_image_urls : form.value.reference_image_urls
  const fileList = type === 'generated' ? generatedFileList : referenceFileList
  const [removedUrl] = arr.splice(idx, 1)
  const fileIdx = fileList.value.findIndex((item) => fileMap.get(item.uid) === removedUrl)
  if (fileIdx !== -1) {
    const [removedFile] = fileList.value.splice(fileIdx, 1)
    fileMap.delete(removedFile.uid)
  }
}

function truncateUrl(url) {
  if (url.startsWith('data:')) return 'data:image...(本地上传)'
  return url.length > 40 ? url.slice(0, 37) + '...' : url
}

function isImageUrl(url) {
  return url.startsWith('data:image/') || url.startsWith('/uploads/') || url.startsWith('http')
}

// 子维度配置 — 从 composable 导入

async function handleSubmit() {
  if (!form.value.prompt.trim()) {
    return ElMessage.warning('请输入提示词')
  }
  if (!form.value.generated_image_urls.length) {
    return ElMessage.warning('请上传或输入至少一张生成图片')
  }

  loading.value = true
  activeResultTab.value = '0'
  progressInfo.value = null

  const payload = { prompt: form.value.prompt }

  // 根据数量选择单图/多图字段
  if (form.value.generated_image_urls.length === 1) {
    payload.generated_image_url = form.value.generated_image_urls[0]
  } else {
    payload.generated_image_urls = form.value.generated_image_urls
  }

  if (form.value.reference_image_urls.length === 1) {
    payload.reference_image_url = form.value.reference_image_urls[0]
  } else if (form.value.reference_image_urls.length > 1) {
    payload.reference_image_urls = form.value.reference_image_urls
  }

  if (form.value.config_id) {
    payload.config_id = form.value.config_id
  }

  const isMulti = form.value.generated_image_urls.length > 1

  if (isMulti) {
    // 多图: 使用 SSE 流式评价，逐张显示结果
    const sseResults = []
    sseController = evaluateImageStream(payload, {
      onProgress(data) {
        progressInfo.value = data
      },
      onResult(data) {
        sseResults.push(data)
        // 按 index 排序，实时更新
        sseResults.sort((a, b) => a.index - b.index)
        multiResults.value = [...sseResults]
        progressInfo.value = {
          ...progressInfo.value,
          completed: sseResults.length,
          message: `已完成 ${sseResults.length}/${progressInfo.value?.total || '?'} 张`,
        }
      },
      onError(data) {
        if (data.index >= 0) {
          ElMessage.warning(`第 ${data.index + 1} 张评价失败: ${data.message}`)
        } else {
          ElMessage.error(data.message || '评价请求失败')
        }
      },
      onDone(data) {
        loading.value = false
        progressInfo.value = null
        sseController = null
        if (data.succeeded > 0) {
          ElMessage.success(`评价完成: ${data.succeeded} 成功${data.failed > 0 ? `, ${data.failed} 失败` : ''}`)
        } else {
          ElMessage.error('所有图片评价失败')
        }
      },
    })
  } else {
    // 单图: 保持原有 POST 模式
    try {
      const res = await evaluateImage(payload)
      if (res.results && Array.isArray(res.results)) {
        multiResults.value = res.results
      } else {
        multiResults.value = [res]
      }
      ElMessage.success(`评价完成，共 ${multiResults.value.length} 个结果`)
    } catch {
      // 拦截器已统一弹窗，此处不重复提示
    } finally {
      loading.value = false
    }
  }
}

function syncUploadFileLists() {
  generatedFileList.value = form.value.generated_image_urls.map((url, idx) => buildUploadFile(url, idx))
  referenceFileList.value = form.value.reference_image_urls.map((url, idx) => buildUploadFile(url, idx))
}

function resetForm() {
  form.value = { prompt: '', generated_image_urls: [], reference_image_urls: [], config_id: null }
  generatedFileList.value = []
  referenceFileList.value = []
  genUrlInput.value = ''
  refUrlInput.value = ''
  multiResults.value = []
  activeResultTab.value = '0'
  progressInfo.value = null
  if (sseController) {
    sseController.abort()
    sseController = null
  }
  loading.value = false
  fileMap.clear()
  genUploadRef.value?.clearFiles()
  refUploadRef.value?.clearFiles()
}

// scoreColor, verdictTag, verdictLabel — 从 composable 导入

onMounted(async () => {
  try {
    configs.value = await listConfigs()
  } catch {
    // 配置接口可能未就绪
  }

  // 重新评价：从评价结果页跳转过来，回填表单
  const reEvalId = route.query.re_evaluate
  if (reEvalId) {
    try {
      const result = await getResult(reEvalId)
      form.value.prompt = result.prompt || ''

      // 回填生成图片 URL
      if (result.generated_image_url) {
        form.value.generated_image_urls = [result.generated_image_url]
      }

      // 回填参考图片 URL
      const refUrls = result.reference_image_urls || []
      if (!refUrls.length && result.reference_image_url) {
        refUrls.push(result.reference_image_url)
      }
      form.value.reference_image_urls = refUrls

      // 回填配置
      if (result.config_id) {
        form.value.config_id = result.config_id
      }

      syncUploadFileLists()

      ElMessage.info('已加载原评价记录，可编辑后重新评价')
    } catch {
      ElMessage.warning('加载原评价记录失败')
    }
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
.upload-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}
.url-tags {
  margin-top: 6px;
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
}
.url-preview-list {
  margin-top: 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.url-preview-item {
  position: relative;
  width: 80px;
  height: 80px;
  border: 1px solid #dcdfe6;
  border-radius: 6px;
  overflow: hidden;
}
.url-preview-thumb {
  width: 100%;
  height: 100%;
}
.url-preview-text {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  font-size: 10px;
  color: #909399;
  padding: 4px;
  word-break: break-all;
  text-align: center;
}
.url-preview-close {
  position: absolute;
  top: 2px;
  right: 2px;
  cursor: pointer;
  background: rgba(0,0,0,0.5);
  color: #fff;
  border-radius: 50%;
  padding: 2px;
  font-size: 12px;
  z-index: 1;
}
.url-preview-close:hover {
  background: rgba(220,53,69,0.8);
}
</style>
