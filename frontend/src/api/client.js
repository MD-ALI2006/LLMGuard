import { API_BASE_URL } from '../config/navigation'

export class ApiError extends Error {
  constructor(message, status = 0, payload = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.payload = payload
  }
}

export async function apiRequest(path, options = {}) {
  const url = `${API_BASE_URL.replace(/\/$/, '')}${path}`
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  }

  let response
  try {
    response = await fetch(url, {
      ...options,
      headers,
    })
  } catch (err) {
    throw new ApiError(
      'Unable to reach FastAPI backend. Ensure Uvicorn is running on ' + API_BASE_URL,
      0,
      { cause: err?.message }
    )
  }

  let data = null
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    data = await response.json().catch(() => null)
  } else {
    const text = await response.text().catch(() => '')
    data = text ? { detail: text } : null
  }

  if (!response.ok) {
    const detail = data?.detail
    const message =
      (typeof detail === 'string' && detail) ||
      detail?.message ||
      data?.message ||
      `Request failed with status ${response.status}`
    throw new ApiError(message, response.status, data)
  }

  return data
}
