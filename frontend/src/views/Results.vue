<template>
  <div class="results-page">
    <el-card>
      <!-- 筛选栏 -->
      <el-form :inline="true" style="margin-bottom: 16px">
        <el-form-item label="结论">
          <el-select v-model="filters.verdict" placeholder="全部" clearable style="width: 120px">
            <el-option label="采用" value="adopt" />
            <el-option label="不采用" value="reject" />
            <el-option label="警告" value="warning" />
          </el-select>
        </el-form-item>
        <el-form-item label="分数范围">
          <el-input-number v-model="filters.min_score" :min="0" :max="100" placeholder="最低分" style="width: 100px" />
          <span style="margin: 0 4px">-</span>
          <el-input-number v-model="filters.max_score" :min="0" :max="100" placeholder="最高分" style="width: 100px" />
        </el-form-item>
        <el-form-item label="提示词">
          <el-input v-model="filters.keyword" placeholder="搜索提示词" clearable style="width: 180px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="search">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>

      <!-- 结果表格 -->
      <el-table :data="results" stripe style="width: 100%" v-loading="loading">
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column label="生成图片" width="100">
          <template #default="{ row }">
            <el-image
              v-if="row.generated_image_url && !row.generated_image_url.startsWith('data:')"
              :src="row.generated_image_url"
              fit="cover"
              style="width: 60px; height: 60px; border-radius: 4px"
              :preview-src-list="[row.generated_image_url]"
              preview-teleported
            />
            <span v-else style="color: #c0c4cc; font-size: 12px">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="prompt" label="提示词" show-overflow-tooltip min-width="200" />
        <el-table-column label="语义" width="80" sortable sort-by="semantic_score">
          <template #default="{ row }">
            <span :style="{ color: scoreColor(row.semantic_score) }">
              {{ row.semantic_score?.toFixed(1) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="质量" width="80" sortable sort-by="quality_score">
          <template #default="{ row }">
            <span :style="{ color: scoreColor(row.quality_score) }">
              {{ row.quality_score?.toFixed(1) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="安全" width="80" sortable sort-by="safety_score">
          <template #default="{ row }">
            <span :style="{ color: scoreColor(row.safety_score) }">
              {{ row.safety_score?.toFixed(1) ?? '-' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="综合分" width="90" sortable sort-by="overall_score">
          <template #default="{ row }">
            <span :style="{ color: scoreColor(row.overall_score), fontWeight: 600 }">
              {{ row.overall_score?.toFixed(1) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="verdict" label="结论" width="90">
          <template #default="{ row }">
            <el-tag :type="verdictTag(row.verdict)" size="small">{{ verdictLabel(row.verdict) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="时间" width="170">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="80" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" text size="small" @click="$router.push(`/results/${row.id}`)">
              详情
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <el-pagination
        v-if="total > pageSize"
        style="margin-top: 16px; justify-content: flex-end"
        layout="total, prev, pager, next, sizes"
        :total="total"
        :page-size="pageSize"
        :page-sizes="[10, 20, 50, 100]"
        v-model:current-page="page"
        @current-change="loadResults"
        @size-change="handleSizeChange"
      />
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { listResults } from '@/api'

const route = useRoute()

const results = ref([])
const loading = ref(false)
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)

const filters = ref({
  verdict: null,
  min_score: null,
  max_score: null,
  keyword: '',
})

async function loadResults() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value }
    if (filters.value.verdict) params.verdict = filters.value.verdict
    if (filters.value.min_score != null) params.min_score = filters.value.min_score
    if (filters.value.max_score != null) params.max_score = filters.value.max_score
    if (filters.value.keyword) params.keyword = filters.value.keyword
    // 支持从批量任务页跳转带 task_id
    if (route.query.task_id) params.task_id = route.query.task_id

    const res = await listResults(params)
    results.value = res.items || []
    total.value = res.total || 0
  } catch {
    // ignore
  } finally {
    loading.value = false
  }
}

function search() {
  page.value = 1
  loadResults()
}

function resetFilters() {
  filters.value = { verdict: null, min_score: null, max_score: null, keyword: '' }
  page.value = 1
  loadResults()
}

function handleSizeChange(size) {
  pageSize.value = size
  page.value = 1
  loadResults()
}

function scoreColor(score) {
  if (score == null) return '#c0c4cc'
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

function formatTime(t) {
  return t ? new Date(t).toLocaleString('zh-CN') : ''
}

onMounted(loadResults)
</script>

<style scoped>
</style>
