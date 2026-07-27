import { useState } from 'react'
import type { Candidate } from '../api/types'

interface CandidateListProps {
  candidates: Candidate[]
}

const sourceLabels: Record<string, string> = {
  heading: '标题标签',
  toc: '现有目录',
  pattern: '模式匹配',
  font_size: '字体大小',
  bold: '粗体检测',
}

export function CandidateList({ candidates }: CandidateListProps) {
  const [filter, setFilter] = useState('')
  const [sourceFilter, setSourceFilter] = useState<string>('all')

  const sources = [...new Set(candidates.map((c) => c.source))]

  const filtered = candidates.filter((c) => {
    const matchText = c.text.toLowerCase().includes(filter.toLowerCase())
    const matchSource = sourceFilter === 'all' || c.source === sourceFilter
    return matchText && matchSource
  })

  return (
    <div className="bg-white rounded-lg border border-gray-200 overflow-hidden">
      <div className="px-4 py-3 bg-gray-50 border-b border-gray-200">
        <div className="flex items-center justify-between mb-2">
          <h3 className="font-medium text-gray-800">候选标题</h3>
          <span className="text-sm text-gray-500">{filtered.length} / {candidates.length}</span>
        </div>
        <div className="flex gap-2">
          <input
            type="text"
            placeholder="搜索标题..."
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="flex-1 px-3 py-1.5 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-1 focus:ring-blue-400"
          />
          <select
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            className="px-2 py-1.5 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-1 focus:ring-blue-400"
          >
            <option value="all">全部来源</option>
            {sources.map((s) => (
              <option key={s} value={s}>
                {sourceLabels[s] ?? s}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="max-h-96 overflow-y-auto">
        {filtered.length === 0 ? (
          <p className="text-center text-gray-400 py-8">无匹配候选</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-gray-50 sticky top-0">
              <tr>
                <th className="px-3 py-2 text-left font-medium text-gray-600">标题</th>
                <th className="px-3 py-2 text-left font-medium text-gray-600 w-20">来源</th>
                <th className="px-3 py-2 text-center font-medium text-gray-600 w-16">层级</th>
                <th className="px-3 py-2 text-center font-medium text-gray-600 w-16">评分</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {filtered.map((c, idx) => (
                <tr key={idx} className="hover:bg-gray-50">
                  <td className="px-3 py-2">
                    <span className="truncate block max-w-[200px]" title={c.text}>
                      {c.text}
                    </span>
                    {c.document_href && (
                      <span className="text-xs text-gray-400">{c.document_href}</span>
                    )}
                  </td>
                  <td className="px-3 py-2">
                    <span className="inline-block px-2 py-0.5 text-xs rounded-full bg-blue-50 text-blue-700">
                      {sourceLabels[c.source] ?? c.source}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-center text-gray-600">
                    {c.heading_level ?? '-'}
                  </td>
                  <td className="px-3 py-2 text-center">
                    <span
                      className={`inline-block px-2 py-0.5 text-xs rounded-full ${
                        c.mechanical_score >= 0.7
                          ? 'bg-green-50 text-green-700'
                          : c.mechanical_score >= 0.4
                            ? 'bg-yellow-50 text-yellow-700'
                            : 'bg-gray-50 text-gray-600'
                      }`}
                    >
                      {c.mechanical_score.toFixed(2)}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
