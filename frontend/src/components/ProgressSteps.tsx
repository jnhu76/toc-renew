interface ProgressStepsProps {
  currentStep: 'upload' | 'inspect' | 'repair' | 'result'
}

function StepIcon({ id, active }: { id: string; active: boolean }) {
  const cls = `w-5 h-5 ${active ? 'text-blue-600' : 'text-gray-500'}`
  switch (id) {
    case 'upload':
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
          <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4" />
          <polyline points="17 8 12 3 7 8" />
          <line x1="12" y1="3" x2="12" y2="15" />
        </svg>
      )
    case 'inspect':
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
          <circle cx="11" cy="11" r="8" />
          <line x1="21" y1="21" x2="16.65" y2="16.65" />
        </svg>
      )
    case 'repair':
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
          <path d="M14.7 6.3a1 1 0 000 1.4l1.6 1.6a1 1 0 001.4 0l3.77-3.77a6 6 0 01-7.94 7.94l-6.91 6.91a2.12 2.12 0 01-3-3l6.91-6.91a6 6 0 017.94-7.94l-3.76 3.76z" />
        </svg>
      )
    case 'result':
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
          <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4" />
          <polyline points="7 10 12 15 17 10" />
          <line x1="12" y1="15" x2="12" y2="3" />
        </svg>
      )
    default:
      return null
  }
}

const steps = [
  { id: 'upload', label: '上传文件' },
  { id: 'inspect', label: '分析结构' },
  { id: 'repair', label: '修复目录' },
  { id: 'result', label: '完成下载' },
] as const

export function ProgressSteps({ currentStep }: ProgressStepsProps) {
  const currentIdx = steps.findIndex((s) => s.id === currentStep)

  return (
    <div className="flex items-center justify-center">
      {steps.map((step, idx) => (
        <div key={step.id} className="flex items-center">
          {/* Step */}
          <div className="flex flex-col items-center">
            <div
              className={`
                w-10 h-10 rounded-full flex items-center justify-center text-lg transition-all
                ${idx < currentIdx
                  ? 'bg-green-100 ring-2 ring-green-400'
                  : idx === currentIdx
                    ? 'bg-blue-100 ring-2 ring-blue-500 scale-110'
                    : 'bg-gray-100'
                }
              `}
            >
              {idx < currentIdx ? (
                <svg className="w-5 h-5 text-green-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round">
                  <polyline points="20 6 9 17 4 12" />
                </svg>
              ) : (
                <StepIcon id={step.id} active={idx === currentIdx} />
              )}
            </div>
            <span
              className={`
                mt-1.5 text-xs font-medium
                ${idx <= currentIdx ? 'text-gray-800' : 'text-gray-400'}
              `}
            >
              {step.label}
            </span>
          </div>

          {/* Connector */}
          {idx < steps.length - 1 && (
            <div
              className={`
                w-16 sm:w-24 h-0.5 mx-2 mb-5 transition-all
                ${idx < currentIdx ? 'bg-green-400' : 'bg-gray-200'}
              `}
            />
          )}
        </div>
      ))}
    </div>
  )
}
