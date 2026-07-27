/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** API 基础地址。同源部署留空 (默认 /api)，独立部署时设为后端完整地址。 */
  readonly VITE_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
