import type { ValidationResult } from '../api/types'

interface ValidationBadgeProps {
  result: ValidationResult
}

export function ValidationBadge({ result }: ValidationBadgeProps) {
  return (
    <div className="flex items-center gap-3">
      <span
        className={`
          inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-sm font-medium
          ${result.is_valid
            ? 'bg-green-100 text-green-800'
            : 'bg-red-100 text-red-800'
          }
        `}
      >
        {result.is_valid ? (
          <>
            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round">
              <polyline points="20 6 9 17 4 12" />
            </svg>
            验证通过
          </>
        ) : (
          <>
            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="10" />
              <line x1="15" y1="9" x2="9" y2="15" />
              <line x1="9" y1="9" x2="15" y2="15" />
            </svg>
            验证失败
          </>
        )}
      </span>

      {(result.errors.length > 0 || result.warnings.length > 0) && (
        <div className="text-sm">
          {result.errors.length > 0 && (
            <span className="text-red-600 mr-3">{result.errors.length} 个错误</span>
          )}
          {result.warnings.length > 0 && (
            <span className="text-yellow-600">{result.warnings.length} 个警告</span>
          )}
        </div>
      )}

      {/* Tooltip with details */}
      {(result.errors.length > 0 || result.warnings.length > 0) && (
        <div className="group relative">
          <button className="text-gray-400 hover:text-gray-600 text-sm underline">
            详情
          </button>
          <div className="absolute bottom-full left-0 mb-2 hidden group-hover:block w-80 bg-white border border-gray-200 rounded-lg shadow-lg p-3 z-50">
            {result.errors.length > 0 && (
              <div className="mb-2">
                <h4 className="text-xs font-medium text-red-600 mb-1">错误</h4>
                {result.errors.map((e, i) => (
                  <p key={i} className="text-xs text-red-700">• {e}</p>
                ))}
              </div>
            )}
            {result.warnings.length > 0 && (
              <div>
                <h4 className="text-xs font-medium text-yellow-600 mb-1">警告</h4>
                {result.warnings.map((w, i) => (
                  <p key={i} className="text-xs text-yellow-700">• {w}</p>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
