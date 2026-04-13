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
  // 多图评价单次 LLM 调用 50-100s，多图串行叠加可能远超默认 120s
  return api.post('/evaluate', data, { timeout: 600000 })
}

/**
 * SSE 流式评价 — 多图场景逐张返回进度和结果。
 * @param {Object} data - 与 evaluateImage 相同的请求体
 * @param {Object} callbacks - { onProgress, onResult, onError, onDone }
 * @returns {AbortController} 可用于取消请求
 */
export function evaluateImageStream(data, callbacks = {}) {
  const controller = new AbortController()

  fetch('/api/v1/evaluate/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
    signal: controller.signal,
  })
    .then(async (response) => {
      if (!response.ok) {
        const err = await response.json().catch(() => ({ detail: '请求失败' }))
        callbacks.onError?.({ index: -1, message: err.detail || '请求失败' })
        return
      }
      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })

        // 解析 SSE 事件
        const parts = buffer.split('\n\n')
        buffer = parts.pop() // 最后一段可能不完整
        for (const part of parts) {
          let eventType = 'message'
          let eventData = ''
          for (const line of part.split('\n')) {
            if (line.startsWith('event: ')) eventType = line.slice(7)
            else if (line.startsWith('data: ')) eventData = line.slice(6)
          }
          if (!eventData) continue
          try {
            const parsed = JSON.parse(eventData)
            if (eventType === 'progress') callbacks.onProgress?.(parsed)
            else if (eventType === 'result') callbacks.onResult?.(parsed)
            else if (eventType === 'error') callbacks.onError?.(parsed)
            else if (eventType === 'done') callbacks.onDone?.(parsed)
          } catch {
            // 忽略解析失败
          }
        }
      }
    })
    .catch((err) => {
      if (err.name !== 'AbortError') {
        callbacks.onError?.({ index: -1, message: err.message })
      }
    })

  return controller
}

export function getResult(id) {
  return api.get(`/results/${id}`)
}

export function listResults(params) {
  return api.get('/results', { params })
}

export function deleteResult(id) {
  return api.delete(`/results/${id}`)
}

export function batchDeleteResults(ids) {
  return api.post('/results/batch-delete', { ids })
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
