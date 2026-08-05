export const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message)
    this.status = status
    this.data = data
  }
}

function getCookie(name) {
  const match = document.cookie.match(new RegExp('(?:^|; )' + name + '=([^;]*)'))
  return match ? decodeURIComponent(match[1]) : null
}

async function request(path, { method = 'GET', body, isFormData = false } = {}) {
  const headers = {}
  if (!isFormData && body !== undefined) headers['Content-Type'] = 'application/json'
  if (method !== 'GET' && method !== 'HEAD') {
    const csrftoken = getCookie('csrftoken')
    if (csrftoken) headers['X-CSRFToken'] = csrftoken
  }

  const res = await fetch(`${API_BASE}${path}`, {
    method,
    credentials: 'include',
    headers,
    body: isFormData ? body : body !== undefined ? JSON.stringify(body) : undefined,
  })

  if (res.status === 204) return null

  let data = null
  const contentType = res.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    data = await res.json().catch(() => null)
  }

  if (!res.ok) {
    const message = data?.detail || (data ? JSON.stringify(data) : `Eroare ${res.status}`)
    throw new ApiError(message, res.status, data)
  }

  return data
}

export const api = {
  get: (path) => request(path),
  post: (path, body, opts = {}) => request(path, { method: 'POST', body, ...opts }),
  patch: (path, body, opts = {}) => request(path, { method: 'PATCH', body, ...opts }),
  del: (path) => request(path, { method: 'DELETE' }),
  ensureCsrf: () => request('/api/auth/csrf/'),
}

/**
 * Uploads FormData via XMLHttpRequest (not fetch) specifically to get real
 * upload progress — fetch has no reliable cross-browser way to observe
 * request-body upload progress, only XHR's `upload.onprogress` does.
 */
export function uploadWithProgress(path, formData, { method = 'POST', onProgress } = {}) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open(method, `${API_BASE}${path}`)
    xhr.withCredentials = true

    const csrftoken = getCookie('csrftoken')
    if (csrftoken) xhr.setRequestHeader('X-CSRFToken', csrftoken)

    xhr.upload.onprogress = (e) => {
      if (onProgress && e.lengthComputable) onProgress(e.loaded / e.total)
    }

    xhr.onload = () => {
      let data = null
      try {
        data = xhr.responseText ? JSON.parse(xhr.responseText) : null
      } catch {
        /* non-JSON response */
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(data)
      } else {
        const message = data?.detail || (data ? JSON.stringify(data) : `Eroare ${xhr.status}`)
        reject(new ApiError(message, xhr.status, data))
      }
    }
    xhr.onerror = () => reject(new ApiError('Eroare de rețea la upload.', 0))

    xhr.send(formData)
  })
}
