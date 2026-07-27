import { useState } from 'react'
import type { TocNode } from '../api/types'

interface TocTreeProps {
  nodes: TocNode[]
  title: string
  editable?: boolean
  onChange?: (nodes: TocNode[]) => void
}

interface TreeNodeProps {
  node: TocNode
  depth: number
  editable: boolean
  onUpdate: (node: TocNode) => void
  onDelete: (node: TocNode) => void
  onMoveUp: (node: TocNode) => void
  onMoveDown: (node: TocNode) => void
  onPromote: (node: TocNode) => void
  onDemote: (node: TocNode) => void
}

function TreeNode({
  node,
  depth,
  editable,
  onUpdate,
  onDelete,
  onMoveUp,
  onMoveDown,
  onPromote,
  onDemote,
}: TreeNodeProps) {
  const [isExpanded, setIsExpanded] = useState(true)
  const [isEditing, setIsEditing] = useState(false)
  const [editTitle, setEditTitle] = useState(node.title)

  const hasChildren = node.children.length > 0

  const handleSave = () => {
    if (editTitle.trim()) {
      onUpdate({ ...node, title: editTitle.trim() })
    }
    setIsEditing(false)
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') handleSave()
    if (e.key === 'Escape') {
      setEditTitle(node.title)
      setIsEditing(false)
    }
  }

  return (
    <div className="select-none">
      <div
        className={`
          group flex items-center gap-1 py-1 px-2 rounded hover:bg-gray-100
          ${depth === 0 ? 'font-medium' : ''}
        `}
        style={{ paddingLeft: `${depth * 20 + 8}px` }}
      >
        {/* Expand/Collapse */}
        {hasChildren ? (
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="w-5 h-5 flex items-center justify-center text-gray-400 hover:text-gray-600"
          >
            <svg className="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round">
              {isExpanded ? <polyline points="6 9 12 15 18 9" /> : <polyline points="9 6 15 12 9 18" />}
            </svg>
          </button>
        ) : (
          <span className="w-5" />
        )}

        {/* Title */}
        {isEditing ? (
          <input
            type="text"
            value={editTitle}
            onChange={(e) => setEditTitle(e.target.value)}
            onBlur={handleSave}
            onKeyDown={handleKeyDown}
            className="flex-1 px-2 py-0.5 border border-blue-400 rounded text-sm focus:outline-none focus:ring-1 focus:ring-blue-400"
            autoFocus
          />
        ) : (
          <span
            className="flex-1 text-sm truncate cursor-pointer"
            onDoubleClick={() => editable && setIsEditing(true)}
            title={node.title}
          >
            {node.title}
          </span>
        )}

        {/* Actions */}
        {editable && !isEditing && (
          <div className="hidden group-hover:flex items-center gap-0.5">
            <button
              onClick={() => setIsEditing(true)}
              className="p-1 text-gray-400 hover:text-blue-600"
              title="编辑"
            >
              <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
                <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7" />
                <path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z" />
              </svg>
            </button>
            <button
              onClick={() => onMoveUp(node)}
              className="p-1 text-gray-400 hover:text-blue-600"
              title="上移"
            >
              ↑
            </button>
            <button
              onClick={() => onMoveDown(node)}
              className="p-1 text-gray-400 hover:text-blue-600"
              title="下移"
            >
              ↓
            </button>
            <button
              onClick={() => onPromote(node)}
              className="p-1 text-gray-400 hover:text-green-600"
              title="提升层级"
            >
              ⇤
            </button>
            <button
              onClick={() => onDemote(node)}
              className="p-1 text-gray-400 hover:text-orange-600"
              title="降低层级"
            >
              ⇥
            </button>
            <button
              onClick={() => onDelete(node)}
              className="p-1 text-gray-400 hover:text-red-600"
              title="删除"
            >
              <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
                <polyline points="3 6 5 6 21 6" />
                <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2" />
              </svg>
            </button>
          </div>
        )}
      </div>

      {/* Children */}
      {hasChildren && isExpanded && (
        <div>
          {node.children.map((child, idx) => (
            <TreeNode
              key={`${child.target_id}-${idx}`}
              node={child}
              depth={depth + 1}
              editable={editable}
              onUpdate={onUpdate}
              onDelete={onDelete}
              onMoveUp={onMoveUp}
              onMoveDown={onMoveDown}
              onPromote={onPromote}
              onDemote={onDemote}
            />
          ))}
        </div>
      )}
    </div>
  )
}

// Helper functions for tree manipulation
function updateNodeInTree(nodes: TocNode[], target: TocNode, updater: (n: TocNode) => TocNode): TocNode[] {
  return nodes.map((node) => {
    if (node.target_id === target.target_id) {
      return updater(node)
    }
    if (node.children.length > 0) {
      return { ...node, children: updateNodeInTree(node.children, target, updater) }
    }
    return node
  })
}

function deleteNodeFromTree(nodes: TocNode[], target: TocNode): TocNode[] {
  return nodes
    .filter((node) => node.target_id !== target.target_id)
    .map((node) => ({
      ...node,
      children: deleteNodeFromTree(node.children, target),
    }))
}

function findParent(nodes: TocNode[], target: TocNode): TocNode | null {
  for (const node of nodes) {
    if (node.children.some((c) => c.target_id === target.target_id)) {
      return node
    }
    const found = findParent(node.children, target)
    if (found) return found
  }
  return null
}

export function TocTree({ nodes, title, editable = false, onChange }: TocTreeProps) {
  const handleUpdate = (updatedNode: TocNode) => {
    if (!onChange) return
    const newNodes = updateNodeInTree(nodes, updatedNode, () => updatedNode)
    onChange(newNodes)
  }

  const handleDelete = (targetNode: TocNode) => {
    if (!onChange) return
    const newNodes = deleteNodeFromTree(nodes, targetNode)
    onChange(newNodes)
  }

  const handleMoveUp = (targetNode: TocNode) => {
    if (!onChange) return
    const parent = findParent(nodes, targetNode)
    const siblings = parent ? parent.children : nodes
    const idx = siblings.findIndex((n) => n.target_id === targetNode.target_id)
    if (idx > 0) {
      const newSiblings = [...siblings]
      ;[newSiblings[idx - 1], newSiblings[idx]] = [newSiblings[idx], newSiblings[idx - 1]]
      if (parent) {
        handleUpdate({ ...parent, children: newSiblings })
      } else {
        onChange(newSiblings)
      }
    }
  }

  const handleMoveDown = (targetNode: TocNode) => {
    if (!onChange) return
    const parent = findParent(nodes, targetNode)
    const siblings = parent ? parent.children : nodes
    const idx = siblings.findIndex((n) => n.target_id === targetNode.target_id)
    if (idx < siblings.length - 1) {
      const newSiblings = [...siblings]
      ;[newSiblings[idx], newSiblings[idx + 1]] = [newSiblings[idx + 1], newSiblings[idx]]
      if (parent) {
        handleUpdate({ ...parent, children: newSiblings })
      } else {
        onChange(newSiblings)
      }
    }
  }

  const handlePromote = (targetNode: TocNode) => {
    if (!onChange) return
    // Move node up one level (to parent's level)
    const parent = findParent(nodes, targetNode)
    if (!parent) return // Already at root level

    // Remove from parent's children
    const newParentChildren = parent.children.filter((n) => n.target_id !== targetNode.target_id)
    const updatedParent = { ...parent, children: newParentChildren }

    // Find grandparent and insert after parent
    const grandparent = findParent(nodes, parent)
    if (grandparent) {
      const gpIdx = grandparent.children.findIndex((n) => n.target_id === parent.target_id)
      const newGpChildren = [...grandparent.children]
      newGpChildren[gpIdx] = updatedParent
      newGpChildren.splice(gpIdx + 1, 0, { ...targetNode, level: targetNode.level - 1 })
      handleUpdate({ ...grandparent, children: newGpChildren })
    } else {
      // Parent is at root level
      const rootIdx = nodes.findIndex((n) => n.target_id === parent.target_id)
      const newNodes = [...nodes]
      newNodes[rootIdx] = updatedParent
      newNodes.splice(rootIdx + 1, 0, { ...targetNode, level: targetNode.level - 1 })
      onChange(newNodes)
    }
  }

  const handleDemote = (targetNode: TocNode) => {
    if (!onChange) return
    // Move node down one level (make it child of previous sibling)
    const parent = findParent(nodes, targetNode)
    const siblings = parent ? parent.children : nodes
    const idx = siblings.findIndex((n) => n.target_id === targetNode.target_id)
    if (idx > 0) {
      const prevSibling = siblings[idx - 1]
      // Remove from current position
      const newSiblings = siblings.filter((n) => n.target_id !== targetNode.target_id)
      // Add as child of previous sibling
      const updatedPrev = {
        ...prevSibling,
        children: [...prevSibling.children, { ...targetNode, level: targetNode.level + 1 }],
      }
      const finalSiblings = newSiblings.map((n) =>
        n.target_id === prevSibling.target_id ? updatedPrev : n,
      )
      if (parent) {
        handleUpdate({ ...parent, children: finalSiblings })
      } else {
        onChange(finalSiblings)
      }
    }
  }

  const countNodes = (nodes: TocNode[]): number => {
    return nodes.reduce((acc, n) => acc + 1 + countNodes(n.children), 0)
  }

  return (
    <div className="bg-white rounded-lg border border-gray-200 overflow-hidden">
      <div className="px-4 py-3 bg-gray-50 border-b border-gray-200 flex items-center justify-between">
        <h3 className="font-medium text-gray-800">{title}</h3>
        <span className="text-sm text-gray-500">{countNodes(nodes)} 个节点</span>
      </div>
      <div className="max-h-96 overflow-y-auto p-2">
        {nodes.length === 0 ? (
          <p className="text-center text-gray-400 py-8">暂无目录</p>
        ) : (
          nodes.map((node, idx) => (
            <TreeNode
              key={`${node.target_id}-${idx}`}
              node={node}
              depth={0}
              editable={editable}
              onUpdate={handleUpdate}
              onDelete={handleDelete}
              onMoveUp={handleMoveUp}
              onMoveDown={handleMoveDown}
              onPromote={handlePromote}
              onDemote={handleDemote}
            />
          ))
        )}
      </div>
      {editable && nodes.length > 0 && (
        <div className="px-4 py-2 bg-gray-50 border-t border-gray-200 text-xs text-gray-500">
          双击编辑标题 · 悬停显示操作按钮
        </div>
      )}
    </div>
  )
}
