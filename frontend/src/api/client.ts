import type { AppConfig, ConfigUpdate, InspectResult, RepairOptions, RepairResult, TocNode, ValidationResult } from './types'

// Packaged desktop app: API is always same-origin relative path
function baseUrl(): string {
  return '/api'
}

class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const data = await response.json().catch(() => ({ detail: 'Unknown error' }))
    console.error(`[api] HTTP ${response.status} from ${response.url}: ${JSON.stringify(data)}`)
    throw new ApiError(`${data.detail || response.statusText} (HTTP ${response.status}) - ${response.url}`, response.status)
  }
  return response.json()
}

export async function uploadAndInspect(file: File): Promise<InspectResult> {
  const formData = new FormData()
  formData.append('file', file)

  const response = await fetch(`${baseUrl()}/upload`, {
    method: 'POST',
    body: formData,
  })
  return handleResponse<InspectResult>(response)
}

export async function repair(
  file: File,
  options: RepairOptions,
): Promise<RepairResult> {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('ai_mode', options.ai_mode)
  formData.append('anchor_policy', options.anchor_policy)
  formData.append('run_epubcheck', String(options.run_epubcheck))

  const response = await fetch(`${baseUrl()}/repair`, {
    method: 'POST',
    body: formData,
  })
  return handleResponse<RepairResult>(response)
}

export async function editToc(
  token: string,
  nodes: TocNode[],
): Promise<{ success: boolean; token: string }> {
  const response = await fetch(`${baseUrl()}/toc/edit`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token, nodes }),
  })
  return handleResponse(response)
}

export async function validateToc(
  token: string,
): Promise<ValidationResult> {
  const response = await fetch(`${baseUrl()}/validate/${token}`)
  return handleResponse(response)
}

export function getDownloadUrl(token: string): string {
  return `${baseUrl()}/download/${token}`
}

export async function healthCheck(): Promise<{ status: string }> {
  const response = await fetch(`${baseUrl()}/health`)
  return handleResponse(response)
}

// 获取应用配置 (AI 设置、上传限制、EPUBCheck 可用性)
export async function getConfig(): Promise<AppConfig> {
  const response = await fetch(`${baseUrl()}/config`)
  return handleResponse<AppConfig>(response)
}

// 保存应用配置
export async function saveConfig(values: ConfigUpdate): Promise<{ success: boolean; config_file: string }> {
  const response = await fetch(`${baseUrl()}/config`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(values),
  })
  return handleResponse(response)
}
