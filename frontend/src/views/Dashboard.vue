<template>
  <div class="dashboard">
    <!-- 统计卡片 -->
    <el-row :gutter="20" class="stat-cards">
      <el-col :span="6">
        <el-card shadow="hover">
          <el-statistic title="今日评价数" :value="stats.today_count" />
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover">
          <el-statistic title="总评价数" :value="stats.total_count" />
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover">
          <el-statistic title="采用率" :value="stats.adopt_rate" suffix="%" :precision="1" />
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover">
          <el-statistic title="平均分" :value="stats.avg_score" :precision="1" />
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表 -->
    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="12">
        <el-card>
          <template #header>评价结果分布</template>
          <div ref="verdictChartRef" class="chart-box"></div>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card>
          <template #header>各维度平均分</template>
          <div ref="dimensionChartRef" class="chart-box"></div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="24">
        <el-card>
          <template #header>近7天评价趋势</template>
          <div ref="trendChartRef" class="chart-box"></div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 最近评价 -->
    <el-card style="margin-top: 20px">
      <template #header>
        <div class="card-header">
          <span>最近评价</span>
          <el-button type="primary" text @click="$router.push('/results')">查看全部</el-button>
        </div>
      </template>
      <el-table :data="recentResults" stripe style="width: 100%">
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="prompt" label="提示词" show-overflow-tooltip />
        <el-table-column prop="overall_score" label="综合分" width="100">
          <template #default="{ row }">
            <span :style="{ color: scoreColor(row.overall_score), fontWeight: 600 }">
              {{ row.overall_score?.toFixed(1) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="verdict" label="结论" width="100">
          <template #default="{ row }">
            <el-tag :type="verdictTag(row.verdict)">{{ verdictLabel(row.verdict) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="时间" width="180">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="100">
          <template #default="{ row }">
            <el-button type="primary" text size="small" @click="$router.push(`/results/${row.id}`)">
              详情
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import { listResults } from '@/api'

const stats = ref({
  today_count: 0,
  total_count: 0,
  adopt_rate: 0,
  avg_score: 0,
})

const recentResults = ref([])

const verdictChartRef = ref(null)
const dimensionChartRef = ref(null)
const trendChartRef = ref(null)

let verdictChart = null
let dimensionChart = null
let trendChart = null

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

function formatTime(t) {
  if (!t) return ''
  return new Date(t).toLocaleString('zh-CN')
}

async function loadData() {
  try {
    const res = await listResults({ page: 1, page_size: 100 })
    const items = res.items || []

    // 统计
    stats.value.total_count = res.total || items.length
    const today = new Date().toISOString().slice(0, 10)
    const todayItems = items.filter((r) => r.created_at?.startsWith(today))
    stats.value.today_count = todayItems.length

    const adopted = items.filter((r) => r.verdict === 'adopt').length
    stats.value.adopt_rate = items.length ? (adopted / items.length) * 100 : 0
    const totalScore = items.reduce((s, r) => s + (r.overall_score || 0), 0)
    stats.value.avg_score = items.length ? totalScore / items.length : 0

    recentResults.value = items.slice(0, 10)

    await nextTick()
    renderVerdictChart(items)
    renderDimensionChart(items)
    renderTrendChart(items)
  } catch {
    // API 未就绪时使用空数据
  }
}

function renderVerdictChart(items) {
  if (!verdictChartRef.value) return
  verdictChart = echarts.init(verdictChartRef.value)
  const counts = { adopt: 0, reject: 0, warning: 0 }
  items.forEach((r) => { if (counts[r.verdict] !== undefined) counts[r.verdict]++ })
  verdictChart.setOption({
    tooltip: { trigger: 'item' },
    color: ['#67C23A', '#F56C6C', '#E6A23C'],
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      label: { formatter: '{b}: {c} ({d}%)' },
      data: [
        { value: counts.adopt, name: '采用' },
        { value: counts.reject, name: '不采用' },
        { value: counts.warning, name: '警告' },
      ],
    }],
  })
}

function renderDimensionChart(items) {
  if (!dimensionChartRef.value || !items.length) return
  dimensionChart = echarts.init(dimensionChartRef.value)
  const avg = (key) => {
    const vals = items.map((r) => r[key]).filter((v) => v != null)
    return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : 0
  }
  dimensionChart.setOption({
    tooltip: { trigger: 'axis' },
    xAxis: {
      type: 'category',
      data: ['语义一致性', '图像质量', '安全合规', '综合分'],
    },
    yAxis: { type: 'value', max: 100 },
    series: [{
      type: 'bar',
      barWidth: '50%',
      data: [
        { value: avg('semantic_score').toFixed(1), itemStyle: { color: '#409EFF' } },
        { value: avg('quality_score').toFixed(1), itemStyle: { color: '#67C23A' } },
        { value: avg('safety_score').toFixed(1), itemStyle: { color: '#E6A23C' } },
        { value: avg('overall_score').toFixed(1), itemStyle: { color: '#F56C6C' } },
      ],
      label: { show: true, position: 'top' },
    }],
  })
}

function renderTrendChart(items) {
  if (!trendChartRef.value) return
  trendChart = echarts.init(trendChartRef.value)
  // 最近7天
  const days = []
  const counts = []
  for (let i = 6; i >= 0; i--) {
    const d = new Date()
    d.setDate(d.getDate() - i)
    const key = d.toISOString().slice(0, 10)
    days.push(key.slice(5))
    counts.push(items.filter((r) => r.created_at?.startsWith(key)).length)
  }
  trendChart.setOption({
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: days },
    yAxis: { type: 'value', minInterval: 1 },
    series: [{
      type: 'line',
      data: counts,
      smooth: true,
      areaStyle: { opacity: 0.15 },
      itemStyle: { color: '#409EFF' },
    }],
  })
}

function handleResize() {
  verdictChart?.resize()
  dimensionChart?.resize()
  trendChart?.resize()
}

onMounted(() => {
  loadData()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  verdictChart?.dispose()
  dimensionChart?.dispose()
  trendChart?.dispose()
})
</script>

<style scoped>
.stat-cards .el-card {
  text-align: center;
}
.chart-box {
  height: 320px;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
