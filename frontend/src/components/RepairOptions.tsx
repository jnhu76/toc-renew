import type { RepairOptions as RepairOptionsType } from '../api/types'

interface RepairOptionsProps {
  options: RepairOptionsType
  onChange: (options: RepairOptionsType) => void
  compact?: boolean
  /** 后端是否启用 AI (来自 /api/config)。为 false 时隐藏 AI 选项。 */
  aiEnabled?: boolean
  /** 后端 EPUBCheck 是否可用 (来自 /api/config)。为 false 时隐藏该选项。 */
  epubcheckAvailable?: boolean
}

export function RepairOptions({
  options,
  onChange,
  compact = false,
  aiEnabled = true,
  epubcheckAvailable = false,
}: RepairOptionsProps) {
  if (compact) {
    return (
      <div className="flex items-center gap-3">
        {aiEnabled && (
          <select
            value={options.ai_mode}
            onChange={(e) => onChange({ ...options, ai_mode: e.target.value as RepairOptionsType['ai_mode'] })}
            className="px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-1 focus:ring-blue-400"
          >
            <option value="off">AI: 关闭</option>
            <option value="auto">AI: 自动</option>
            <option value="always">AI: 总是</option>
          </select>
        )}
        <select
          value={options.anchor_policy}
          onChange={(e) => onChange({ ...options, anchor_policy: e.target.value as RepairOptionsType['anchor_policy'] })}
          className="px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-1 focus:ring-blue-400"
        >
          <option value="preserve">Anchor: 保留</option>
          <option value="add-missing">Anchor: 补全</option>
        </select>
      </div>
    )
  }

  return (
    <div className="bg-white rounded-lg border border-gray-200 p-5">
      <h3 className="font-medium text-gray-800 mb-4">修复选项</h3>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {aiEnabled && (
          <div>
            <label className="block text-sm font-medium text-gray-600 mb-1">AI 模式</label>
            <select
              value={options.ai_mode}
              onChange={(e) => onChange({ ...options, ai_mode: e.target.value as RepairOptionsType['ai_mode'] })}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-1 focus:ring-blue-400"
            >
              <option value="off">不使用 AI</option>
              <option value="auto">自动判断 (歧义时使用)</option>
              <option value="always">总是尝试 AI</option>
            </select>
            <p className="mt-1 text-xs text-gray-400">AI 可智能判断标题层级和归属</p>
          </div>
        )}

        <div>
          <label className="block text-sm font-medium text-gray-600 mb-1">Anchor 策略</label>
          <select
            value={options.anchor_policy}
            onChange={(e) => onChange({ ...options, anchor_policy: e.target.value as RepairOptionsType['anchor_policy'] })}
            className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-1 focus:ring-blue-400"
          >
            <option value="preserve">保留现有 anchor</option>
            <option value="add-missing">为缺失标题添加 anchor</option>
          </select>
          <p className="mt-1 text-xs text-gray-400">仅 EPUB 有效，PDF 忽略此选项</p>
        </div>

        {epubcheckAvailable && (
          <div className="sm:col-span-2">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={options.run_epubcheck}
                onChange={(e) => onChange({ ...options, run_epubcheck: e.target.checked })}
                className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-400"
              />
              <span className="text-sm text-gray-700">运行 EPUBCheck 验证 (需已安装 Java + EPUBCheck)</span>
            </label>
          </div>
        )}
      </div>
    </div>
  )
}
