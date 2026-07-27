import { useState, useCallback } from 'react'
import { getConfig, saveConfig } from '../api/client'
import type { AppConfig } from '../api/types'

interface SettingsPanelProps {
  open: boolean
  onClose: () => void
  onConfigChange: () => void
  appConfig: AppConfig | null
}

type ConnState = 'idle' | 'testing' | 'ok' | 'fail'

export function SettingsPanel({ open, onClose, onConfigChange, appConfig }: SettingsPanelProps) {
  const [aiProvider, setAiProvider] = useState(appConfig?.ai_provider ?? 'off')
  const [aiModel, setAiModel] = useState(appConfig?.ai_model ?? '')
  const [aiBaseUrl, setAiBaseUrl] = useState(appConfig?.ai_base_url ?? '')
  const [aiApiKey, setAiApiKey] = useState('')
  const [maxUploadMb, setMaxUploadMb] = useState(appConfig?.max_upload_mb ?? 200)
  const [connState, setConnState] = useState<ConnState>('idle')
  const [connMsg, setConnMsg] = useState('')
  const [saving, setSaving] = useState(false)
  const [saveMsg, setSaveMsg] = useState('')

  const handleTest = useCallback(async () => {
    if (!aiBaseUrl || !aiApiKey) {
      setConnState('fail')
      setConnMsg('请先填写 Base URL 和 API Key')
      return
    }
    setConnState('testing')
    setConnMsg('')
    try {
      // Simple test: try to list models or just check connectivity
      const res = await fetch(`${aiBaseUrl.replace(/\/$/, '')}/models`, {
        headers: { 'Authorization': `Bearer ${aiApiKey}` },
      })
      if (res.ok) {
        setConnState('ok')
        setConnMsg('连接成功')
      } else {
        const body = await res.text()
        setConnState('fail')
        setConnMsg(`HTTP ${res.status}: ${body.slice(0, 100)}`)
      }
    } catch (e) {
      setConnState('fail')
      setConnMsg(e instanceof Error ? e.message : '连接失败')
    }
  }, [aiBaseUrl, aiApiKey])

  const handleSave = useCallback(async () => {
    setSaving(true)
    setSaveMsg('')
    try {
      await saveConfig({
        ai_provider: aiProvider,
        ai_model: aiModel,
        ai_base_url: aiBaseUrl,
        ai_api_key: aiApiKey,
        max_upload_mb: maxUploadMb,
      })
      setSaveMsg('保存成功')
      onConfigChange()
    } catch (e) {
      setSaveMsg(e instanceof Error ? e.message : '保存失败')
    } finally {
      setSaving(false)
    }
  }, [aiProvider, aiModel, aiBaseUrl, aiApiKey, maxUploadMb, onConfigChange])

  const handleRefresh = useCallback(async () => {
    try {
      await getConfig()
      onConfigChange()
    } catch {
      // ignore
    }
  }, [onConfigChange])

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
      <div className="bg-white rounded-xl shadow-2xl w-full max-w-lg mx-4 p-6 max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-lg font-bold text-gray-900">设置</h2>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-gray-600 leading-none"
          >
            <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>

        <div className="space-y-5">
          {/* AI Configuration */}
          <div>
            <h3 className="text-sm font-semibold text-gray-800 mb-3">AI 配置</h3>
            <div className="space-y-3">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">AI Provider</label>
                <select
                  value={aiProvider}
                  onChange={(e) => setAiProvider(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
                >
                  <option value="off">关闭 (纯规则修复)</option>
                  <option value="openai">OpenAI</option>
                  <option value="openai-compatible">OpenAI 兼容 (通义千问/DeepSeek/Kimi 等)</option>
                  <option value="ollama">Ollama (本地)</option>
                </select>
              </div>

              {aiProvider !== 'off' && (
                <>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Base URL</label>
                    <input
                      type="text"
                      value={aiBaseUrl}
                      onChange={(e) => setAiBaseUrl(e.target.value)}
                      placeholder="https://api.openai.com/v1"
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
                    />
                    <p className="mt-1 text-xs text-gray-400">
                      OpenAI: https://api.openai.com/v1 · 通义千问: https://dashscope.aliyuncs.com/compatible-mode/v1 · Ollama: http://localhost:11434/v1
                    </p>
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">API Key</label>
                    <input
                      type="password"
                      value={aiApiKey}
                      onChange={(e) => setAiApiKey(e.target.value)}
                      placeholder={appConfig?.ai_api_key_masked || 'sk-...'}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
                    />
                    <p className="mt-1 text-xs text-gray-400">
                      留空则保留原有 Key 不变
                    </p>
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Model Name</label>
                    <input
                      type="text"
                      value={aiModel}
                      onChange={(e) => setAiModel(e.target.value)}
                      placeholder="gpt-4o-mini / qwen-plus / deepseek-chat"
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
                    />
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={handleTest}
                      disabled={connState === 'testing'}
                      className="px-4 py-2 text-sm border border-blue-300 text-blue-700 rounded-lg hover:bg-blue-50 disabled:opacity-50"
                    >
                      {connState === 'testing' ? '测试中...' : '测试连接'}
                    </button>
                    {connState === 'ok' && (
                      <span className="text-sm text-green-600 flex items-center gap-1">
                        <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round">
                          <polyline points="20 6 9 17 4 12" />
                        </svg>
                        {connMsg}
                      </span>
                    )}
                    {connState === 'fail' && (
                      <span className="text-sm text-red-600 flex items-center gap-1">
                        <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
                          <circle cx="12" cy="12" r="10" />
                          <line x1="15" y1="9" x2="9" y2="15" />
                          <line x1="9" y1="9" x2="15" y2="15" />
                        </svg>
                        {connMsg}
                      </span>
                    )}
                  </div>
                </>
              )}
            </div>
          </div>

          {/* Upload Limits */}
          <div>
            <h3 className="text-sm font-semibold text-gray-800 mb-3">上传限制</h3>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">最大文件大小 (MB)</label>
              <input
                type="number"
                value={maxUploadMb}
                onChange={(e) => setMaxUploadMb(Number(e.target.value))}
                min={1}
                max={1000}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
              />
            </div>
          </div>

          {/* EPUBCheck info */}
          <div className="bg-gray-50 rounded-lg p-3 text-sm">
            <div className="flex items-center gap-2">
              <span className={`w-2 h-2 rounded-full ${appConfig?.epubcheck_available ? 'bg-green-500' : 'bg-gray-300'}`} />
              <span className="text-gray-700">
                EPUBCheck: {appConfig?.epubcheck_available ? '可用' : '不可用'}
              </span>
            </div>
            {!appConfig?.epubcheck_available && (
              <p className="mt-1 text-xs text-gray-500">
                EPUBCheck 需要 Java 运行时 (JRE) + epubcheck 工具。当前使用内置纯 Python 结构验证，已覆盖大部分检查。
                如需 EPUBCheck，请安装 Java 并下载 epubcheck jar。
              </p>
            )}
          </div>

          {/* Save result message */}
          {saveMsg && (
            <p className={`text-sm ${saveMsg.includes('成功') ? 'text-green-600' : 'text-red-600'}`}>
              {saveMsg}
            </p>
          )}

          {/* Actions */}
          <div className="flex items-center justify-between pt-2">
            <button
              onClick={handleRefresh}
              className="text-sm text-gray-500 hover:text-gray-700 underline"
            >
              刷新配置
            </button>
            <div className="flex gap-2">
              <button
                onClick={onClose}
                className="px-4 py-2 text-sm text-gray-600 border border-gray-300 rounded-lg hover:bg-gray-50"
              >
                取消
              </button>
              <button
                onClick={handleSave}
                disabled={saving}
                className="px-4 py-2 text-sm text-white bg-blue-600 rounded-lg hover:bg-blue-700 disabled:opacity-50"
              >
                {saving ? '保存中...' : '保存'}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
