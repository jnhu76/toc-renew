import type { TocNode } from '../api/types'

interface TocDiffProps {
  originalNodes: TocNode[]
  repairedNodes: TocNode[]
}

interface DiffEntry {
  title: string
  level: number
  status: 'added' | 'removed' | 'unchanged' | 'modified'
}

function flattenTree(nodes: TocNode[], level = 0): { title: string; level: number }[] {
  const result: { title: string; level: number }[] = []
  for (const node of nodes) {
    result.push({ title: node.title, level })
    if (node.children.length > 0) {
      result.push(...flattenTree(node.children, level + 1))
    }
  }
  return result
}

function computeDiff(
  original: TocNode[],
  repaired: TocNode[],
): DiffEntry[] {
  const origFlat = flattenTree(original)
  const repFlat = flattenTree(repaired)

  const origSet = new Set(origFlat.map((n) => n.title))
  const repSet = new Set(repFlat.map((n) => n.title))

  const entries: DiffEntry[] = []

  // Items in repaired (added or unchanged)
  for (const item of repFlat) {
    if (origSet.has(item.title)) {
      entries.push({ ...item, status: 'unchanged' })
    } else {
      entries.push({ ...item, status: 'added' })
    }
  }

  // Items only in original (removed) - append at end
  const removed = origFlat.filter((n) => !repSet.has(n.title))
  for (const item of removed) {
    entries.push({ ...item, status: 'removed' })
  }

  return entries
}

const statusStyles: Record<string, string> = {
  added: 'bg-green-50 text-green-800 border-l-4 border-green-400',
  removed: 'bg-red-50 text-red-800 border-l-4 border-red-400 line-through',
  unchanged: 'text-gray-700',
  modified: 'bg-yellow-50 text-yellow-800 border-l-4 border-yellow-400',
}

const statusIcons: Record<string, string> = {
  added: '+',
  removed: '−',
  unchanged: ' ',
  modified: '~',
}

export function TocDiff({ originalNodes, repairedNodes }: TocDiffProps) {
  const diff = computeDiff(originalNodes, repairedNodes)
  const addedCount = diff.filter((d) => d.status === 'added').length
  const removedCount = diff.filter((d) => d.status === 'removed').length

  return (
    <div className="bg-white rounded-lg border border-gray-200 overflow-hidden">
      <div className="px-4 py-3 bg-gray-50 border-b border-gray-200 flex items-center justify-between">
        <h3 className="font-medium text-gray-800">修复对比</h3>
        <div className="flex gap-3 text-sm">
          {addedCount > 0 && <span className="text-green-600">+{addedCount} 新增</span>}
          {removedCount > 0 && <span className="text-red-600">−{removedCount} 移除</span>}
          {addedCount === 0 && removedCount === 0 && (
            <span className="text-gray-400">无变化</span>
          )}
        </div>
      </div>
      <div className="max-h-96 overflow-y-auto p-2 font-mono text-sm">
        {diff.length === 0 ? (
          <p className="text-center text-gray-400 py-8 font-sans">暂无目录数据</p>
        ) : (
          diff.map((entry, idx) => (
            <div
              key={idx}
              className={`px-3 py-1 rounded-sm ${statusStyles[entry.status]}`}
              style={{ paddingLeft: `${entry.level * 16 + 12}px` }}
            >
              <span className="inline-block w-4 text-center font-bold mr-2">
                {statusIcons[entry.status]}
              </span>
              {entry.title}
            </div>
          ))
        )}
      </div>
    </div>
  )
}
