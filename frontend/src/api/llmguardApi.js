import { apiRequest } from './client'
import { API_BASE_URL } from '../config/navigation'

export function fetchHealth() {
  return apiRequest('/api/health')
}

export function fetchSystemSummary() {
  return apiRequest('/api/system/summary')
}

export function fetchSystemMetrics() {
  return apiRequest('/api/system/metrics')
}

export function fetchAvailableModels() {
  return apiRequest('/api/chat/models')
}

export function sendChatMessage(payload) {
  return apiRequest('/api/chat', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchChatHistory({ sessionId, limit = 25, offset = 0 } = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  })
  if (sessionId) {
    params.set('session_id', sessionId)
  }
  return apiRequest(`/api/chat/history?${params.toString()}`)
}

export function fetchEvaluationSummary() {
  return apiRequest('/api/evaluation/summary')
}

export function runEvaluation(payload) {
  return apiRequest('/api/evaluation/evaluate', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchEvaluationHistory({
  search = '',
  category = 'all',
  limit = 50,
  offset = 0,
} = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  })
  if (search && search.trim()) params.set('search', search.trim())
  if (category && category !== 'all') params.set('category', category)
  return apiRequest(`/api/evaluation/history?${params.toString()}`)
}

export function fetchBenchmarkCases() {
  return apiRequest('/api/evaluation/benchmarks/cases')
}

export function runBenchmarkSuite(payload = {}) {
  return apiRequest('/api/evaluation/benchmarks/run', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchBenchmarkHistory(limit = 20) {
  return apiRequest(`/api/evaluation/benchmarks/history?limit=${limit}`)
}

export function fetchGuardrailsSummary() {
  return apiRequest('/api/guardrails/summary')
}

export function checkInputGuardrails(payload) {
  return apiRequest('/api/guardrails/check-input', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function checkOutputGuardrails(payload) {
  return apiRequest('/api/guardrails/check-output', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchGuardrailsHistory({
  direction = 'all',
  action = 'all',
  threatCategory = 'all',
  date = '',
  search = '',
  limit = 50,
  offset = 0,
} = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  })
  if (direction && direction !== 'all') params.set('direction', direction)
  if (action && action !== 'all') params.set('action', action)
  if (threatCategory && threatCategory !== 'all') {
    params.set('threat_category', threatCategory)
  }
  if (date && date.trim()) params.set('date', date.trim())
  if (search && search.trim()) params.set('search', search.trim())
  return apiRequest(`/api/guardrails/history?${params.toString()}`)
}

export function fetchObservabilityHealth(verify = false) {
  return apiRequest(`/api/observability/health?verify=${verify ? 'true' : 'false'}`)
}

export function fetchObservabilitySummary() {
  return apiRequest('/api/observability/summary')
}

export function fetchObservabilityTraces({
  status = 'all',
  operation = 'all',
  syncStatus = 'all',
  search = '',
  limit = 50,
  offset = 0,
} = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  })
  if (status && status !== 'all') params.set('status', status)
  if (operation && operation !== 'all') params.set('operation', operation)
  if (syncStatus && syncStatus !== 'all') params.set('sync_status', syncStatus)
  if (search && search.trim()) params.set('search', search.trim())
  return apiRequest(`/api/observability/traces?${params.toString()}`)
}

export function fetchReport(reportType) {
  return apiRequest(`/api/reports/${reportType}`)
}

export async function exportReportContent(reportType, format = 'markdown') {
  const base = API_BASE_URL.replace(/\/$/, '')
  const url = `${base}/api/reports/${reportType}/export?format=${format}`
  const response = await fetch(url)
  if (!response.ok) {
    throw new Error(`Export failed with status ${response.status}`)
  }
  const text = await response.text()
  const ext = format === 'markdown' ? 'md' : format
  return {
    text,
    filename: `llmguard-${reportType}-report.${ext}`,
    mimeType:
      format === 'json'
        ? 'application/json'
        : format === 'csv'
        ? 'text/csv'
        : 'text/markdown',
  }
}
