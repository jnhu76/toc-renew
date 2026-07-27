// API 类型定义

export interface TocNode {
  title: string
  target_id: string
  children: TocNode[]
  level: number
  source: string
  confidence: number
  warnings: string[]
}

export interface TocProposal {
  nodes: TocNode[]
  confidence: number
  warnings: string[]
  source: string
}

export interface Candidate {
  target_id: string
  document_href: string
  text: string
  normalized_text: string
  source: string
  mechanical_score: number
  heading_level: number | null
}

export interface Ambiguity {
  code: string
  message: string
  severity: string
}

export interface InspectResult {
  success: boolean
  epub_version: string
  original_toc: TocProposal | null
  candidates: Candidate[]
  messages: string[]
  is_pdf: boolean
  page_count?: number
}

export interface RepairResult {
  success: boolean
  token: string
  epub_version: string
  toc_nodes: number
  confidence: string
  ai_used: boolean
  ai_fallback: boolean
  is_pdf: boolean
  original_toc: TocProposal | null
  mechanical_toc: TocProposal | null
  final_toc: TocProposal | null
  ambiguities: Ambiguity[]
  messages: string[]
}

export interface RepairOptions {
  ai_mode: 'off' | 'auto' | 'always'
  anchor_policy: 'preserve' | 'add-missing'
  run_epubcheck: boolean
}

export interface ValidationError {
  message: string
  level: 'error' | 'warning'
}

export interface ValidationResult {
  is_valid: boolean
  errors: string[]
  warnings: string[]
}

// 应用配置 (通过 /api/config 获取)
export interface AppConfig {
  version: string
  max_upload_mb: number
  ai_enabled: boolean
  ai_provider: string
  ai_model: string
  ai_base_url: string
  ai_api_key_masked: string
  ai_timeout_seconds: number
  epubcheck_available: boolean
}

// 保存配置的请求
export interface ConfigUpdate {
  ai_provider: string
  ai_model: string
  ai_base_url: string
  ai_api_key: string
  max_upload_mb: number
}
