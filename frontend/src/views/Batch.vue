<template>
  <div class="batch-page">
    <el-row :gutter="24">
      <!-- 左侧：创建批量任务 -->
      <el-col :span="10">
        <el-card>
          <template #header>创建批量评价</template>

          <el-form label-width="100px">
            <el-form-item label="评价配置">
              <el-select v-model="configId" placeholder="默认配置" clearable style="width: 100%">
                <el-option
                  v-for="c in configs"
                  :key="c.id"
                  :label="c.name + (c.is_default ? ' (默认)' : '')"
                  :value="c.id"
                />
              </el-select>
            </el-form-item>

            <el-form-item label="添加方式">
              <el-radio-group v-model="inputMode">
                <el-radio value="manual">手动输入</el-radio>
                <el-radio value="json">JSON 导入</el-radio>
              </el-radio-group>
            </el-form-item>
          </el-form>

          <!-- 手动添加 -->
          <div v-if="inputMode === 'manual'">
            <div v-for="(item, idx) in images" :key="idx" class="image-item">
              <div class="item-header">
                <span>图片 #{{ idx + 1 }}</span>
                <el-button
                  v-if="images.length > 1"
                  type="danger"
                  text
                  size="small"
                  @click="images.splice(idx, 1)"
                >
                  删除
                </el-button>
              </div>
              <el-input v-model="item.prompt" placeholder="提示词" style="margin-bottom: 8px" />
              <el-input v-model="item.generated_image_url" placeholder="生成图片 URL" style="margin-bottom: 8px" />
              <el-input v-model="item.reference_image_url" placeholder="参考图片 URL（可选）" />
            </div>
            <el-button style="width: 100%; margin-top: 12px" @click="addImage">
              + 添加图片
            </el-button>
          </div>

          <!-- JSON 导入 -->
          <div v-else>
            <el-input
              v-model="jsonText"
              type="textarea"
              :rows="12"
              placeholder='[{"prompt":"...","generated_image_url":"...","reference_image_url":"..."}]'
            />
            <el-button style="margin-top: 8px" @click="parseJson">解析 JSON</el-button>
            <span v-if="jsonParsed" style="color: #67C23A; margin-left: 8px">
              已解析 {{ images.length }} 条
            </span>
          </div>

          <el-button
            type="primary"
            :loading="submitting"
            :disabled="!images.length"
            style="width: 100%; margin-top: 16px"
            @click="handleSubmit"
          >
            提交批量评价（{{ images.length }} 张）
          </el-button>
        </el-card>
      </el-col>

      <!-- 右侧：任务列表 -->
      <el-col :span="14">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>批量任务列表</span>
              <el-button text @click="loadTasks">刷新</el-button>
            </div>
          </template>

          <el-table :data="tasks" stripe style="width: 100%">
            <el-table-column prop="task_id" label="任务ID" width="80" />
            <el-table-column prop="status" label="状态" width="120">
              <template #default="{ row }">
                <el-tag :type="statusTag(row.status)">{{ statusLabel(row.status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="进度" width="200">
              <template #default="{ row }">
                <el-progress
                  :percentage="progressPct(row)"
                  :status="row.status === 'completed' ? 'success' : (row.status === 'failed' ? 'exception' : '')"
                  :stroke-width="14"
                  text-inside
                />
              </template>
            </el-table-column>
            <el-table-column prop="total_images" label="总数" width="70" />
            <el-table-column prop="completed_images" label="完成" width="70" />
            <el-table-column prop="failed_images" label="失败" width="70" />
            <el-table-column prop="created_at" label="创建时间" width="170">
              <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="160">
              <template #default="{ row }">
                <el-button type="primary" text size="small" @click="viewResults(row)">
                  结果
                </el-button>
                <el-button text size="small" @click="exportExcel(row)">导出</el-button>
              </template>
            </el-table-column>
          </el-table>

          <el-pagination
            v-if="taskTotal > pageSize"
            style="margin-top: 16px; justify-content: flex-end"
            layout="prev, pager, next"
            :total="taskTotal"
            :page-size="pageSize"
            v-model:current-page="taskPage"
            @current-change="loadTasks"
          />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { ElMessage } from 'element-plus'
import { useRouter } from 'vue-router'
import { createBatchEvaluation, listTasks as apiListTasks, listConfigs, exportTaskExcel } from '@/api'
import { statusTag, statusLabel, formatTime } from '@/composables/useEvaluation'

const router = useRouter()

const configId = ref(null)
const configs = ref([])
const inputMode = ref('manual')
const images = ref([{ prompt: '', generated_image_url: '', reference_image_url: '' }])
const jsonText = ref('')
const jsonParsed = ref(false)
const submitting = ref(false)

const tasks = ref([])
const taskPage = ref(1)
const pageSize = 10
const taskTotal = ref(0)

let pollTimer = null
let pollStoppedNotified = false  // 避免重复提示

function addImage() {
  images.value.push({ prompt: '', generated_image_url: '', reference_image_url: '' })
}

function parseJson() {
  try {
    const arr = JSON.parse(jsonText.value)
    if (!Array.isArray(arr) || !arr.length) throw new Error()
    images.value = arr.map((item) => ({
      prompt: item.prompt || '',
      generated_image_url: item.generated_image_url || '',
      reference_image_url: item.reference_image_url || '',
    }))
    jsonParsed.value = true
    ElMessage.success(`成功解析 ${images.value.length} 条数据`)
  } catch {
    ElMessage.error('JSON 格式错误')
    jsonParsed.value = false
  }
}

async function handleSubmit() {
  const valid = images.value.filter((i) => i.prompt && i.generated_image_url)
  if (!valid.length) {
    return ElMessage.warning('请至少填写一条完整数据（提示词 + 图片URL）')
  }

  submitting.value = true
  try {
    const payload = { images: valid }
    if (configId.value) payload.config_id = configId.value
    const res = await createBatchEvaluation(payload)
    ElMessage.success(`批量任务已创建，任务ID: ${res.task_id}`)
    images.value = [{ prompt: '', generated_image_url: '', reference_image_url: '' }]
    jsonText.value = ''
    jsonParsed.value = false
    loadTasks()
    restartPoll()  // 新任务提交后重启轮询
  } catch {
    ElMessage.error('创建失败')
  } finally {
    submitting.value = false
  }
}

async function loadTasks() {
  try {
    const res = await apiListTasks({ page: taskPage.value, page_size: pageSize })
    tasks.value = res.items || []
    taskTotal.value = res.total || 0

    // 智能停止轮询: 当前页所有任务都是终态时停止
    checkPollStop()
  } catch {
    // ignore
  }
}

/**
 * 检查是否需要停止自动轮询。
 * 条件: 当前页所有任务状态为 completed 或 failed。
 */
function checkPollStop() {
  if (!pollTimer || !tasks.value.length) return
  const allTerminal = tasks.value.every(
    (t) => t.status === 'completed' || t.status === 'failed'
  )
  if (allTerminal && !pollStoppedNotified) {
    clearInterval(pollTimer)
    pollTimer = null
    pollStoppedNotified = true
  }
}

/**
 * 提交新任务后，重新启动轮询
 */
function restartPoll() {
  if (pollTimer) clearInterval(pollTimer)
  pollStoppedNotified = false
  pollTimer = setInterval(loadTasks, 5000)
}

function viewResults(task) {
  router.push({ path: '/results', query: { task_id: task.task_id } })
}

async function exportExcel(task) {
  try {
    const blob = await exportTaskExcel(task.task_id)
    const url = window.URL.createObjectURL(new Blob([blob]))
    const a = document.createElement('a')
    a.href = url
    a.download = `evaluation_task_${task.task_id}.xlsx`
    a.click()
    window.URL.revokeObjectURL(url)
    ElMessage.success('导出成功')
  } catch {
    ElMessage.error('导出失败')
  }
}

function progressPct(row) {
  if (!row.total_images) return 0
  return Math.round(((row.completed_images + row.failed_images) / row.total_images) * 100)
}

// statusTag, statusLabel, formatTime — 从 composable 导入

onMounted(async () => {
  loadTasks()
  try { configs.value = await listConfigs() } catch { /* ignore */ }
  // 每 5 秒自动刷新任务列表
  pollTimer = setInterval(loadTasks, 5000)
})

onBeforeUnmount(() => {
  if (pollTimer) clearInterval(pollTimer)
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.image-item {
  padding: 12px;
  margin-bottom: 12px;
  background: #fafafa;
  border-radius: 8px;
  border: 1px solid #ebeef5;
}
.item-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  font-weight: 500;
}
</style>
