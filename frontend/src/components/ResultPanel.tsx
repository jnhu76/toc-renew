import type { RepairResult } from '../api/types'

interface ResultPanelProps {
  result: RepairResult
}

export function ResultPanel({ result }: ResultPanelProps) {
  return (
    <div className="bg-white rounded-lg border border-gray-200 p-5">
      <div className="flex items-center gap-3 mb-4">
        {result.success ? (
          <svg className="w-7 h-7 text-green-500 shrink-0" viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z" />
          </svg>
        ) : (
          <svg className="w-7 h-7 text-red-500 shrink-0" viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-2h2v2zm0-4h-2V7h2v6z" />
          </svg>
        )}
        <div>
          <h3 className="font-medium text-gray-800">
            {result.success ? '修复成功' : '修复失败'}
          </h3>
          <p className="text-sm text-gray-500">
            {result.is_pdf ? 'PDF 书签' : `EPUB ${result.epub_version}`} · {result.toc_nodes} 个目录节点
          </p>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <StatCard
          label="目录节点"
          value={String(result.toc_nodes)}
          color="blue"
        />
        <StatCard
          label="置信度"
          value={result.confidence}
          color={result.confidence === 'high' ? 'green' : result.confidence === 'medium' ? 'yellow' : 'gray'}
        />
        <StatCard
          label="AI 使用"
          value={result.ai_used ? (result.ai_fallback ? '回退' : '是') : '否'}
          color={result.ai_used ? (result.ai_fallback ? 'yellow' : 'purple') : 'gray'}
        />
        <StatCard
          label="文件类型"
          value={result.is_pdf ? 'PDF' : 'EPUB'}
          color="gray"
        />
      </div>

      {/* Ambiguities */}
      {result.ambiguities.length > 0 && (
        <div className="mt-4 border-t border-gray-100 pt-3">
          <h4 className="text-sm font-medium text-gray-600 mb-2">
            歧义警告 ({result.ambiguities.length})
          </h4>
          <div className="space-y-1">
            {result.ambiguities.map((a, idx) => (
              <div
                key={idx}
                className={`text-sm px-3 py-1.5 rounded ${
                  a.severity === 'error'
                    ? 'bg-red-50 text-red-700'
                    : a.severity === 'warning'
                      ? 'bg-yellow-50 text-yellow-700'
                      : 'bg-gray-50 text-gray-600'
                }`}
              >
                <span className="font-mono text-xs mr-2">[{a.code}]</span>
                {a.message}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Messages */}
      {result.messages.length > 0 && (
        <div className="mt-4 border-t border-gray-100 pt-3">
          <h4 className="text-sm font-medium text-gray-600 mb-2">处理日志</h4>
          <div className="space-y-1 text-sm text-gray-500">
            {result.messages.map((m, idx) => (
              <p key={idx}>• {m}</p>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

function StatCard({
  label,
  value,
  color,
}: {
  label: string
  value: string
  color: 'blue' | 'green' | 'yellow' | 'purple' | 'gray'
}) {
  const colorClasses: Record<string, string> = {
    blue: 'bg-blue-50 text-blue-700',
    green: 'bg-green-50 text-green-700',
    yellow: 'bg-yellow-50 text-yellow-700',
    purple: 'bg-purple-50 text-purple-700',
    gray: 'bg-gray-50 text-gray-700',
  }

  return (
    <div className={`rounded-lg p-3 text-center ${colorClasses[color]}`}>
      <div className="text-lg font-bold">{value}</div>
      <div className="text-xs opacity-70">{label}</div>
    </div>
  )
}
