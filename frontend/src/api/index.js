import axios from 'axios'
import { ElMessage } from 'element-plus'

const api = axios.create({
  baseURL: '/api/v1',
  timeout: 120000,
})

api.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const msg = error.response?.data?.detail || error.message || '请求失败'
    ElMessage.error(msg)
    return Promise.reject(error)
  }
)

// ── 评价 ──

export function evaluateImage(data) {
  return api.post('/evaluate', data)
}

export function getResult(id) {
  return api.get(`/results/${id}`)
}

export function listResults(params) {
  return api.get('/results', { params })
}

// ── 批量 ──

export function createBatchEvaluation(data) {
  return api.post('/batch/evaluate', data)
}

export function getTaskStatus(taskId) {
  return api.get(`/batch/tasks/${taskId}`)
}

export function listTasks(params) {
  return api.get('/batch/tasks', { params })
}

// ── 配置 ──

export function listConfigs() {
  return api.get('/configs')
}

export function createConfig(data) {
  return api.post('/configs', data)
}

export function updateConfig(id, data) {
  return api.put(`/configs/${id}`, data)
}

export function deleteConfig(id) {
  return api.delete(`/configs/${id}`)
}

// ── 报告 ──

export function getTaskSummary(taskId) {
  return api.get(`/report/task/${taskId}/summary`)
}

export function exportTaskExcel(taskId) {
  return api({
    url: `/report/task/${taskId}/excel`,
    method: 'get',
    responseType: 'blob',
  })
}

export default api
