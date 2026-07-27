import { useCallback, useState } from 'react'

interface FileUploadProps {
  onFileSelect: (file: File) => void
  disabled?: boolean
  /** 后端上传大小限制 (MB)，来自 /api/config。超过则客户端拦截。 */
  maxSizeMb?: number
  /** 文件校验失败回调 (扩展名或大小不符)。 */
  onReject?: (reason: string) => void
}

export function FileUpload({ onFileSelect, disabled, maxSizeMb, onReject }: FileUploadProps) {
  const [isDragging, setIsDragging] = useState(false)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)

  const handleDrag = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
  }, [])

  const handleDragIn = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(true)
  }, [])

  const handleDragOut = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)
  }, [])

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault()
      e.stopPropagation()
      setIsDragging(false)

      const files = e.dataTransfer.files
      if (files && files.length > 0) {
        const file = files[0]
        if (isValidFile(file)) {
          setSelectedFile(file)
          onFileSelect(file)
        }
      }
    },
    [onFileSelect],
  )

  const handleFileInput = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const files = e.target.files
      if (files && files.length > 0) {
        const file = files[0]
        if (isValidFile(file)) {
          setSelectedFile(file)
          onFileSelect(file)
        }
      }
    },
    [onFileSelect],
  )

  const isValidFile = (file: File): boolean => {
    const name = file.name.toLowerCase()
    if (!name.endsWith('.epub') && !name.endsWith('.pdf')) {
      onReject?.('仅支持 .epub 或 .pdf 文件')
      return false
    }
    // 使用后端配置的大小限制进行客户端拦截，避免超大文件上传后才报 413
    if (maxSizeMb && file.size > maxSizeMb * 1024 * 1024) {
      onReject?.(`文件过大，最大支持 ${maxSizeMb} MB`)
      return false
    }
    return true
  }

  const formatSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
  }

  return (
    <div
      className={`
        relative border-2 border-dashed rounded-xl p-8 text-center transition-all cursor-pointer
        ${isDragging ? 'border-blue-500 bg-blue-50' : 'border-gray-300 hover:border-blue-400 hover:bg-gray-50'}
        ${disabled ? 'opacity-50 pointer-events-none' : ''}
      `}
      onDragEnter={handleDragIn}
      onDragLeave={handleDragOut}
      onDragOver={handleDrag}
      onDrop={handleDrop}
      onClick={() => document.getElementById('file-input')?.click()}
    >
      <input
        id="file-input"
        type="file"
        accept=".epub,.pdf"
        className="hidden"
        onChange={handleFileInput}
        disabled={disabled}
      />

      {selectedFile ? (
        <div className="space-y-2">
          <svg className="w-10 h-10 mx-auto text-primary-600" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m2.25 0H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z" />
          </svg>
          <p className="font-medium text-gray-800">{selectedFile.name}</p>
          <p className="text-sm text-gray-500">{formatSize(selectedFile.size)}</p>
          <p className="text-xs text-blue-600">点击或拖拽更换文件</p>
        </div>
      ) : (
        <div className="space-y-2">
          <svg className="w-10 h-10 mx-auto text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 6.042A8.967 8.967 0 006 3.75c-1.052 0-2.062.18-3 .512v14.25A8.987 8.987 0 016 18c2.305 0 4.408.867 6 2.292m0-14.25a8.966 8.966 0 016-2.292c1.052 0 2.062.18 3 .512v14.25A8.987 8.987 0 0018 18a8.967 8.967 0 00-6 2.292m0-14.25v14.25" />
          </svg>
          <p className="font-medium text-gray-700">拖拽文件到此处，或点击选择</p>
          <p className="text-sm text-gray-500">支持 EPUB 和文本型 PDF 文件</p>
        </div>
      )}
    </div>
  )
}
