import { useState, useCallback, useEffect } from 'react'
import { listen } from '@tauri-apps/api/event'
import { FileUpload } from './components/FileUpload'
import { TocTree } from './components/TocTree'
import { TocDiff } from './components/TocDiff'
import { CandidateList } from './components/CandidateList'
import { RepairOptions } from './components/RepairOptions'
import { ProgressSteps } from './components/ProgressSteps'
import { ResultPanel } from './components/ResultPanel'
import { ValidationBadge } from './components/ValidationBadge'
import { SettingsPanel } from './components/SettingsPanel'
import { uploadAndInspect, repair, editToc, validateToc, getDownloadUrl, getConfig } from './api/client'
import type {
  AppConfig,
  InspectResult,
  RepairResult,
  RepairOptions as RepairOptionsType,
  TocNode,
  ValidationResult,
} from './api/types'

type AppStep = 'upload' | 'inspect' | 'repair' | 'result'

export default function App() {
  const [step, setStep] = useState<AppStep>('upload')
  const [file, setFile] = useState<File | null>(null)
  const [inspectResult, setInspectResult] = useState<InspectResult | null>(null)
  const [repairResult, setRepairResult] = useState<RepairResult | null>(null)
  const [editedToc, setEditedToc] = useState<TocNode[] | null>(null)
  const [validation, setValidation] = useState<ValidationResult | null>(null)
  const [appConfig, setAppConfig] = useState<AppConfig | null>(null)
  const [options, setOptions] = useState<RepairOptionsType>({
    ai_mode: 'off',
    anchor_policy: 'preserve',
    run_epubcheck: false,
  })
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)

  // 启动时获取后端运行期配置 (上传限制、AI 是否开启、EPUBCheck 可用性)
  const refreshConfig = useCallback(() => {
    getConfig()
      .then(setAppConfig)
      .catch(() => {
        // 配置获取失败不阻塞使用，组件使用默认值
      })
  }, [])

  useEffect(() => {
    let cancelled = false
    let retryCount = 0
    const MAX_RETRIES = 10

    async function tryFetchConfig() {
      if (cancelled) return
      try {
        const cfg = await getConfig()
        if (!cancelled) setAppConfig(cfg)
      } catch (e) {
        console.warn(`[app] config fetch failed (attempt ${retryCount + 1}):`, e)
        if (!cancelled && retryCount < MAX_RETRIES) {
          retryCount++
          setTimeout(tryFetchConfig, 1000)
        }
      }
    }

    // 直接启动 polling，不依赖事件（事件可能在 listener 注册前就 emit 了）
    tryFetchConfig()

    // 同时监听事件作为提前触发的机会
    const unlisten = listen<string>('backend-ready', () => {
      tryFetchConfig()
    })

    return () => {
      cancelled = true
      unlisten.then((fn) => fn()).catch(() => {})
    }
  }, [refreshConfig])

  const handleFileSelect = useCallback(async (selectedFile: File) => {
    setFile(selectedFile)
    setError(null)
    setInspectResult(null)
    setRepairResult(null)
    setEditedToc(null)
    setValidation(null)
    setLoading(true)
    setStep('inspect')

    try {
      const result = await uploadAndInspect(selectedFile)
      setInspectResult(result)
    } catch (e) {
      setError(e instanceof Error ? e.message : '检查文件失败')
      setStep('upload')
    } finally {
      setLoading(false)
    }
  }, [])

  const handleRepair = useCallback(async () => {
    if (!file) return
    setLoading(true)
    setError(null)
    setStep('repair')

    try {
      const result = await repair(file, options)
      setRepairResult(result)
      if (result.final_toc) {
        setEditedToc(result.final_toc.nodes)
      }
      setStep('result')
    } catch (e) {
      setError(e instanceof Error ? e.message : '修复失败')
      setStep('inspect')
    } finally {
      setLoading(false)
    }
  }, [file, options])

  const handleTocChange = useCallback((nodes: TocNode[]) => {
    setEditedToc(nodes)
    setValidation(null)
  }, [])

  const handleSaveToc = useCallback(async () => {
    if (!repairResult?.token || !editedToc) return
    setLoading(true)
    setError(null)

    try {
      await editToc(repairResult.token, editedToc)
    } catch (e) {
      setError(e instanceof Error ? e.message : '保存目录失败')
    } finally {
      setLoading(false)
    }
  }, [repairResult, editedToc])

  const handleValidate = useCallback(async () => {
    if (!repairResult?.token) return
    setLoading(true)
    setError(null)

    try {
      const result = await validateToc(repairResult.token)
      setValidation(result)
    } catch (e) {
      setError(e instanceof Error ? e.message : '验证失败')
    } finally {
      setLoading(false)
    }
  }, [repairResult])

  const handleReset = useCallback(() => {
    setStep('upload')
    setFile(null)
    setInspectResult(null)
    setRepairResult(null)
    setEditedToc(null)
    setValidation(null)
    setError(null)
  }, [])

  return (
    <div className="min-h-screen bg-surface-50 dark:bg-surface-900 transition-colors duration-200">
      {/* Header */}
      <header className="bg-white/80 dark:bg-surface-800/80 backdrop-blur-sm border-b border-surface-200 dark:border-surface-700 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <svg className="w-7 h-7 text-primary-600 shrink-0" viewBox="0 0 24 24" fill="currentColor">
              <path d="M21 5c-1.11-.35-2.33-.5-3.5-.5-1.95 0-4.05.4-5.5 1.5-1.45-1.1-3.55-1.5-5.5-1.5S2.45 4.9 1 6v14.65c0 .25.25.5.5.5.1 0 .15-.05.25-.05C3.1 20.45 5.05 20 6.5 20c1.95 0 4.05.4 5.5 1.5 1.35-.85 3.8-1.5 5.5-1.5 1.65 0 3.35.3 4.75 1.05.1.05.15.05.25.05.25 0 .5-.25.5-.5V6c-.6-.45-1.25-.75-2-1zm0 13.5c-1.1-.35-2.3-.5-3.5-.5-1.7 0-4.15.65-5.5 1.5V8c1.35-.85 3.8-1.5 5.5-1.5 1.2 0 2.4.15 3.5.5v11.5z" />
            </svg>
            <div>
              <h1 className="text-xl font-bold text-surface-900 dark:text-surface-50">EPUB/PDF 目录修复</h1>
              <p className="text-sm text-surface-500 dark:text-surface-400">自动检测并修复电子书目录结构</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {step !== 'upload' && (
              <button
                onClick={handleReset}
                className="btn-secondary text-sm"
              >
                重新开始
              </button>
            )}
            <button
              onClick={() => setSettingsOpen(true)}
              className="p-2 text-surface-400 hover:text-surface-600 dark:hover:text-surface-300 hover:bg-surface-100 dark:hover:bg-surface-700 rounded-lg transition-colors"
              title="设置"
            >
              <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round">
                <circle cx="12" cy="12" r="3" />
                <path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 010 2.83 2 2 0 01-2.83 0l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83 0 2 2 0 010-2.83l.06-.06A1.65 1.65 0 004.68 15a1.65 1.65 0 00-1.51-1H3a2 2 0 010-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 012.83-2.83l.06.06A1.65 1.65 0 009 4.68a1.65 1.65 0 001-1.51V3a2 2 0 014 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 2.83l-.06.06A1.65 1.65 0 0019.4 9a1.65 1.65 0 001.51 1H21a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z" />
              </svg>
            </button>
          </div>
        </div>
      </header>

      {/* Progress Steps */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-4">
        <ProgressSteps currentStep={step} />
      </div>

      {/* Error Banner */}
      {error && (
        <div className="max-w-7xl mx-auto px-4 sm:px-6 animate-fade-in">
          <div className="bg-danger-50 dark:bg-danger-700/10 border border-danger-200 dark:border-danger-700/30 rounded-xl p-4 flex items-center justify-between shadow-soft">
            <p className="text-danger-700 dark:text-danger-500 text-sm font-medium">{error}</p>
            <button onClick={() => setError(null)} className="text-danger-400 hover:text-danger-600 transition-colors">
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
                <line x1="18" y1="6" x2="6" y2="18" />
                <line x1="6" y1="6" x2="18" y2="18" />
              </svg>
            </button>
          </div>
        </div>
      )}

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-6 animate-fade-in">
        {/* Upload Step */}
        {step === 'upload' && (
          <div className="max-w-2xl mx-auto space-y-6">
            <FileUpload
              onFileSelect={handleFileSelect}
              disabled={loading}
              maxSizeMb={appConfig?.max_upload_mb}
              onReject={setError}
            />
            <RepairOptions
              options={options}
              onChange={setOptions}
              aiEnabled={appConfig?.ai_enabled ?? true}
              epubcheckAvailable={appConfig?.epubcheck_available ?? false}
            />
          </div>
        )}

        {/* Inspect Step */}
        {step === 'inspect' && (
          <div className="space-y-6">
            {loading ? (
              <div className="text-center py-12 animate-fade-in">
                <svg className="w-10 h-10 mx-auto mb-4 text-primary-500 animate-pulse-subtle" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.5}>
                  <circle cx="12" cy="12" r="10" />
                  <polyline points="12,6 12,12 16,14" />
                </svg>
                <p className="text-surface-500 dark:text-surface-400">正在分析文档结构...</p>
              </div>
            ) : inspectResult ? (
              <>
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  {/* Original TOC */}
                  <div>
                    <TocTree
                      nodes={inspectResult.original_toc?.nodes ?? []}
                      title="原始目录"
                    />
                  </div>
                  {/* Candidates */}
                  <div>
                    <CandidateList candidates={inspectResult.candidates} />
                  </div>
                </div>

                {/* Info & Actions */}
                <div className="flex items-center justify-between card p-4">
                  <div className="text-sm text-surface-600 dark:text-surface-300">
                    <span className="font-medium">
                      {inspectResult.is_pdf ? 'PDF' : `EPUB ${inspectResult.epub_version}`}
                    </span>
                    {inspectResult.page_count && (
                      <span className="ml-2">· {inspectResult.page_count} 页</span>
                    )}
                    <span className="ml-2">· {inspectResult.candidates.length} 个候选标题</span>
                  </div>
                  <div className="flex gap-3">
                    <RepairOptions
                      options={options}
                      onChange={setOptions}
                      compact
                      aiEnabled={appConfig?.ai_enabled ?? true}
                      epubcheckAvailable={appConfig?.epubcheck_available ?? false}
                    />
                    <button
                      onClick={handleRepair}
                      disabled={loading}
                      className="btn-primary"
                    >
                      开始修复
                    </button>
                  </div>
                </div>
              </>
            ) : null}
          </div>
        )}

        {/* Repair Step (loading) */}
        {step === 'repair' && (
          <div className="text-center py-16 animate-fade-in">
            <svg className="w-12 h-12 mx-auto mb-6 text-primary-500 animate-pulse-subtle" viewBox="0 0 24 24" fill="currentColor">
              <path d="M19.14 12.94c.04-.31.06-.63.06-.94 0-.31-.02-.63-.06-.94l2.03-1.58a.49.49 0 00.12-.61l-1.92-3.32a.488.488 0 00-.59-.22l-2.39.96c-.5-.38-1.03-.7-1.62-.94l-.36-2.54a.484.484 0 00-.48-.41h-3.84c-.24 0-.43.17-.47.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96c-.22-.08-.47 0-.59.22L2.74 8.87c-.12.21-.08.47.12.61l2.03 1.58c-.04.31-.06.63-.06.94s.02.63.06.94l-2.03 1.58a.49.49 0 00-.12.61l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.47-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32c.12-.22.07-.47-.12-.61l-2.01-1.58zM12 15.6c-1.98 0-3.6-1.62-3.6-3.6s1.62-3.6 3.6-3.6 3.6 1.62 3.6 3.6-1.62 3.6-3.6 3.6z" />
            </svg>
            <p className="text-lg text-surface-600 dark:text-surface-300">正在修复目录...</p>
            <p className="text-sm text-surface-400 mt-2">分析标题候选 · 构建层级结构 · 写入文件</p>
          </div>
        )}

        {/* Result Step */}
        {step === 'result' && repairResult && (
          <div className="space-y-6">
            <ResultPanel result={repairResult} />

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Diff View */}
              <div>
                <TocDiff
                  originalNodes={repairResult.original_toc?.nodes ?? []}
                  repairedNodes={repairResult.final_toc?.nodes ?? []}
                />
              </div>
              {/* Editable TOC */}
              <div>
                <TocTree
                  nodes={editedToc ?? []}
                  title="修复后目录 (可编辑)"
                  editable
                  onChange={handleTocChange}
                />
              </div>
            </div>

            {/* Actions */}
            <div className="flex items-center justify-between card p-4">
              <div className="flex items-center gap-3">
                {validation && <ValidationBadge result={validation} />}
              </div>
              <div className="flex gap-3">
                <button
                  onClick={handleValidate}
                  disabled={loading}
                  className="btn-secondary"
                >
                  验证目录
                </button>
                <button
                  onClick={handleSaveToc}
                  disabled={loading}
                  className="btn-secondary !text-primary-700 dark:!text-primary-300 !border-primary-300 dark:!border-primary-700 hover:!bg-primary-50 dark:hover:!bg-primary-900/20"
                >
                  保存编辑
                </button>
                <a
                  href={getDownloadUrl(repairResult.token)}
                  className="btn-success"
                >
                  下载修复后的{repairResult.is_pdf ? ' PDF' : ' EPUB'}
                </a>
              </div>
            </div>
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-surface-200 dark:border-surface-700 mt-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-4 text-center text-sm text-surface-400 dark:text-surface-500">
          文件仅在本机临时处理，不使用 AI 时不会发送数据到外部服务
        </div>
      </footer>

      {/* Settings Modal */}
      <SettingsPanel
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        onConfigChange={refreshConfig}
        appConfig={appConfig}
      />
    </div>
  )
}
