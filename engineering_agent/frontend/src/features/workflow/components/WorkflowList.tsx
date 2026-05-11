/**
 * WorkflowList - 工作流列表组件
 * 
 * 显示用户的工作流列表，支持新建、打开、批量选择删除
 */

import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  Plus,
  GitBranch,
  Trash2,
  Loader2,
  AlertCircle,
  RefreshCw,
  Edit2,
  Send,
  Check,
  X,
} from 'lucide-react';
import { useWorkflowList, useCreateWorkflow, useDeleteWorkflow, useUpdateWorkflow } from '../hooks/useWorkflow';
import { workflowApi } from '../api';
import type { Workflow, WorkflowListItem } from '../types';
import {
  ListItem,
  ListItemText,
  ListItemActions,
  ListItemActionButton,
} from '@/features/workspace/control-panel/components/ListItem';
import { AlertDialog } from '@/components/AlertDialog';
import { PublishDialog } from './WorkflowEditor/components/PublishDialog';
import { BatchSetModelDialog, type BatchSetModelConfig } from './BatchSetModelDialog';

interface WorkflowListProps {
  selectedId?: string | null;
  onSelect?: (workflow: WorkflowListItem) => void;
  onCreate?: (workflow: { id: string; name: string }) => void;
  onDelete?: (workflowId: string) => void;
}

export function WorkflowList({ selectedId: externalSelectedId, onSelect, onCreate, onDelete }: WorkflowListProps) {
  const { workflows, loading, error, refresh } = useWorkflowList();
  const { create, creating } = useCreateWorkflow();
  const { remove, deleting } = useDeleteWorkflow();
  const { update, updating } = useUpdateWorkflow();

  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<WorkflowListItem | null>(null);

  // Publish dialog state
  const [publishWorkflow, setPublishWorkflow] = useState<Workflow | null>(null);
  const [loadingPublish, setLoadingPublish] = useState<string | null>(null);

  // Renaming state
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState('');
  const editInputRef = useRef<HTMLInputElement>(null);

  // 内部选中状态（如果外部没有传入 selectedId，则使用内部状态）
  const [internalSelectedId, setInternalSelectedId] = useState<string | null>(null);
  const selectedId = externalSelectedId !== undefined ? externalSelectedId : internalSelectedId;

  // 批量选择状态
  const [checkedIds, setCheckedIds] = useState<Set<string>>(new Set());
  const [batchDeleting, setBatchDeleting] = useState(false);
  const [pendingBatchDelete, setPendingBatchDelete] = useState(false);
  const [batchSettingModels, setBatchSettingModels] = useState(false);
  const [isSettingModels, setIsSettingModels] = useState(false);
  const batchMode = checkedIds.size > 0;

  const toggleChecked = useCallback((id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setCheckedIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  }, []);

  const selectAll = useCallback(() => {
    setCheckedIds(new Set(workflows.map(w => w.id)));
  }, [workflows]);

  const clearSelection = useCallback(() => {
    setCheckedIds(new Set());
  }, []);

  // When workflows change (e.g. after delete), prune stale checked IDs
  useEffect(() => {
    setCheckedIds(prev => {
      const validIds = new Set(workflows.map(w => w.id));
      const pruned = new Set(Array.from(prev).filter(id => validIds.has(id)));
      if (pruned.size !== prev.size) return pruned;
      return prev;
    });
  }, [workflows]);

  // Focus input when editing starts
  useEffect(() => {
    if (editingId && editInputRef.current) {
      editInputRef.current.focus();
      editInputRef.current.select();
    }
  }, [editingId]);

  const handleCreate = async () => {
    try {
      // 生成精确到秒的时间戳名称，避免重名
      const now = new Date();
      const timestamp = now.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false,
      }).replace(/\//g, '-');

      const newWorkflow = await create({
        name: `New Workflow ${timestamp}`,
        description: '',
      });

      // 刷新列表
      // await refresh(); // refresh handled by event listener

      // 选中新创建的工作流
      setInternalSelectedId(newWorkflow.id);

      onCreate?.({ id: newWorkflow.id, name: newWorkflow.name });
    } catch (err) {
      console.error('Failed to create workflow:', err);
    }
  };

  const handleDeleteClick = (workflow: WorkflowListItem, e: React.MouseEvent) => {
    e.stopPropagation();
    setPendingDelete(workflow);
  };

  const confirmDelete = async () => {
    if (!pendingDelete) return;

    const idToDelete = pendingDelete.id;
    setDeletingId(idToDelete);
    setPendingDelete(null); // Close modal immediately

    try {
      await remove(idToDelete);

      // 如果删除的是当前选中的，清除选中状态
      if (selectedId === idToDelete) {
        setInternalSelectedId(null);
      }

      // 通知外部已删除
      onDelete?.(idToDelete);

      // refresh(); // refresh handled by event listener
    } catch (err) {
      console.error('Failed to delete workflow:', err);
    } finally {
      setDeletingId(null);
    }
  };

  const startEditing = (workflow: WorkflowListItem) => {
    setEditingId(workflow.id);
    setEditName(workflow.name);
  };

  const submitRename = async () => {
    if (!editingId) return;

    const finalName = editName.trim();
    if (!finalName) {
      setEditingId(null);
      return;
    }

    try {
      // Only update if name changed
      const original = workflows.find(w => w.id === editingId);
      if (original && original.name !== finalName) {
        await update(editingId, { name: finalName });
        // refresh(); // refresh handled by event listener
      }
    } catch (err) {
      console.error('Failed to rename workflow:', err);
    } finally {
      setEditingId(null);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      submitRename();
    } else if (e.key === 'Escape') {
      setEditingId(null);
    }
  };

  const handlePublishClick = async (workflow: WorkflowListItem, e: React.MouseEvent) => {
    e.stopPropagation();
    setLoadingPublish(workflow.id);
    try {
      const full = await workflowApi.get(workflow.id);
      setPublishWorkflow(full);
    } catch (err) {
      console.error('Failed to load workflow for publish:', err);
    } finally {
      setLoadingPublish(null);
    }
  };

  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  if (loading) {
    return (
      <div className="flex flex-col h-full relative">
        {renderHeader()}
        <div className="flex-1 flex items-center justify-center text-black/40">
          <Loader2 className="w-4 h-4 animate-spin" />
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col h-full relative">
        {renderHeader()}
        <div className="flex-1 flex flex-col items-center justify-center gap-2 p-4">
          <AlertCircle className="w-5 h-5 text-red-500" />
          <span className="text-[11px] text-black/60 text-center">{error.message}</span>
          <button
            onClick={refresh}
            className="flex items-center gap-1 text-[10px] text-orange-600 hover:text-orange-700"
          >
            <RefreshCw className="w-3 h-3" />
            Retry
          </button>
        </div>
      </div>
    );
  }

  const confirmBatchDelete = async () => {
    setPendingBatchDelete(false);
    setBatchDeleting(true);
    const idsToDelete = Array.from(checkedIds);

    try {
      for (const id of idsToDelete) {
        setDeletingId(id);
        await remove(id);
        if (selectedId === id) {
          setInternalSelectedId(null);
        }
        onDelete?.(id);
      }
    } catch (err) {
      console.error('Failed to batch delete workflows:', err);
    } finally {
      setDeletingId(null);
      setBatchDeleting(false);
      setCheckedIds(new Set());
    }
  };

  const confirmBatchSetModels = async (config: BatchSetModelConfig) => {
    setBatchSettingModels(false);
    setIsSettingModels(true);
    const idsToUpdate = Array.from(checkedIds);

    try {
      for (const id of idsToUpdate) {
        // Fetch full graph for the workflow
        const graph = await workflowApi.getGraph(id);
        if (!graph || !graph.nodes) continue;

        let hasChanges = false;

        const updatedNodes = graph.nodes.map(node => {
          if (node.type !== 'custom') return node;

          const type = (node.data as any).type;
          let modifiedData = { ...node.data as any };

          if (type === 'tool-use') {
            modifiedData.model = config['tool-use'].model;
            modifiedData.benchmark = {
              model_name: config['tool-use'].model,
              base_url: config['tool-use'].base_url || ''
            };
            hasChanges = true;
          } else if (type === 'computer-use' || type === 'computer-use-gui' || type === 'computer-use-browser' || type === 'computer-use-excel' || type === 'computer-use-word' || type === 'computer-use-powerpoint' || type === 'computer-use-ppt') {
            modifiedData.model = config['computer-use'].model;
            modifiedData.benchmark = {
              model_name: config['computer-use'].model,
              base_url: config['computer-use'].base_url || ''
            };
            hasChanges = true;
          } else if (type === 'browser-use') {
            modifiedData.model = config['browser-use'].model;
            modifiedData.benchmark = {
              model_name: config['browser-use'].model,
              base_url: config['browser-use'].base_url || ''
            };
            hasChanges = true;
          }

          return { ...node, data: modifiedData };
        });

        if (hasChanges) {
          await workflowApi.saveGraph(id, { ...graph, nodes: updatedNodes });

          // Optionally touch the workflow's updated_at to refresh the list 
          await update(id, {});
        }
      }
    } catch (err) {
      console.error('Failed to batch set models:', err);
    } finally {
      setIsSettingModels(false);
      setCheckedIds(new Set());
    }
  };

  function renderHeader() {
    if (batchMode) {
      return (
        <div className="flex items-center justify-between px-3 h-[36px] border-b border-divider bg-canvas flex-shrink-0">
          <div className="flex items-center gap-2">
            <span className="text-[10px] font-bold text-blue-600">
              {checkedIds.size} selected
            </span>
            <button
              onClick={checkedIds.size === workflows.length ? clearSelection : selectAll}
              className="text-[10px] text-black/50 hover:text-black/80 transition-colors"
            >
              {checkedIds.size === workflows.length ? 'Deselect All' : 'Select All'}
            </button>
          </div>
          <button
            onClick={() => setBatchSettingModels(true)}
            disabled={batchDeleting || isSettingModels}
            className="px-2 py-0.5 text-[10px] font-medium text-blue-600 border border-blue-600/20 hover:bg-blue-50 rounded transition-colors disabled:opacity-50"
          >
            Set Models
          </button>
          <button
            onClick={() => setPendingBatchDelete(true)}
            disabled={batchDeleting || isSettingModels}
            className="flex items-center gap-1 px-1.5 py-0.5 text-[10px] font-medium text-red-600 hover:bg-red-50 rounded transition-colors disabled:opacity-50"
            title="Delete selected"
          >
            {batchDeleting ? (
              <Loader2 className="w-3 h-3 animate-spin" />
            ) : (
              <Trash2 className="w-3 h-3" />
            )}
            Delete
          </button>
          <button
            onClick={clearSelection}
            className="p-1 hover:bg-black/5 rounded text-black/40 hover:text-black/80 transition-colors"
            title="Cancel selection"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      );
    }

    return (
      <div className="flex items-center justify-between px-4 h-[36px] border-b border-divider bg-canvas flex-shrink-0">
        <div className="flex items-center gap-2">
          <h3 className="text-[10px] font-bold text-black/40 uppercase tracking-wider">
            My Workflows
          </h3>
          <span className="text-[9px] font-mono text-black/30 bg-black/5 px-1 rounded-sm">
            {workflows.length}
          </span>
        </div>
        <div className="flex items-center gap-0.5">
          <button
            onClick={handleCreate}
            disabled={creating}
            className="p-1 hover:bg-black/5 rounded text-black/40 hover:text-black/80 transition-colors disabled:opacity-50"
            title="New Workflow"
          >
            {creating ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Plus className="w-3.5 h-3.5" />
            )}
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full relative">
      {renderHeader()}

      {/* List */}
      <div className="flex-1 overflow-y-auto">
        {workflows.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full gap-3 p-4">
            <GitBranch className="w-8 h-8 text-black/10" />
            <span className="text-[11px] text-black/40">
              No workflows yet
            </span>
            <button
              onClick={handleCreate}
              disabled={creating}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-black hover:bg-black/80 text-white text-[11px] font-medium rounded transition-colors disabled:opacity-50"
            >
              {creating ? (
                <Loader2 className="w-3 h-3 animate-spin" />
              ) : (
                <Plus className="w-3 h-3" />
              )}
              New Workflow
            </button>
          </div>
        ) : (
          workflows.map((workflow) => {
            const isSelected = workflow.id === selectedId;
            const isDeleting = deletingId === workflow.id;
            const isEditing = editingId === workflow.id;
            const isChecked = checkedIds.has(workflow.id);

            // Check if this workflow has a benchmark node
            const hasBenchmark = workflow.definition?.nodes?.some(
              node => (node.data as any).type === 'computer-use' && !!(node.data as any).benchmark
            );

            return (
              <ListItem
                key={workflow.id}
                selected={isSelected}
                disabled={isDeleting}
                className={hasBenchmark && !isSelected ? 'bg-blue-50/50 hover:bg-blue-50' : ''}
                onClick={() => {
                  if (batchMode) {
                    setCheckedIds(prev => {
                      const next = new Set(prev);
                      if (next.has(workflow.id)) next.delete(workflow.id);
                      else next.add(workflow.id);
                      return next;
                    });
                    return;
                  }
                  setInternalSelectedId(workflow.id);
                  onSelect?.(workflow);
                }}
                onDoubleClick={batchMode ? undefined : () => startEditing(workflow)}
              >
                {/* Checkbox area */}
                <div
                  onClick={(e) => toggleChecked(workflow.id, e)}
                  className={`
                    w-4 h-4 flex-shrink-0 flex items-center justify-center rounded-[3px] border transition-all cursor-pointer
                    ${isChecked
                      ? 'bg-blue-500 border-blue-500 text-white'
                      : batchMode
                        ? 'border-black/20 bg-transparent hover:border-black/40'
                        : 'border-transparent opacity-0 group-hover:opacity-100 group-hover:border-black/20 hover:border-black/40'
                    }
                  `}
                >
                  {isChecked && <Check className="w-3 h-3" strokeWidth={2.5} />}
                </div>

                {/* Text or Input */}
                {isEditing ? (
                  <div className="flex-1 min-w-0 mr-2" onClick={e => e.stopPropagation()}>
                    <input
                      ref={editInputRef}
                      value={editName}
                      onChange={(e) => setEditName(e.target.value)}
                      onBlur={submitRename}
                      onKeyDown={handleKeyDown}
                      className="w-full bg-white border border-blue-500 rounded px-1.5 py-0.5 text-[11px] text-black/90 focus:outline-none focus:ring-1 focus:ring-blue-500/20"
                    />
                  </div>
                ) : (
                  <ListItemText
                    primary={workflow.name}
                    secondary={formatDate(workflow.updated_at)}
                    selected={isSelected}
                  />
                )}

                {/* Actions (hidden in batch mode) */}
                {!isEditing && !batchMode && (
                  <ListItemActions>
                    <ListItemActionButton
                      onClick={(e) => handlePublishClick(workflow, e)}
                      title="Publish"
                    >
                      {loadingPublish === workflow.id ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      ) : (
                        <Send className="w-3.5 h-3.5" />
                      )}
                    </ListItemActionButton>
                    <ListItemActionButton
                      onClick={(e) => {
                        e.stopPropagation();
                        startEditing(workflow);
                      }}
                      title="Rename"
                    >
                      <Edit2 className="w-3.5 h-3.5" />
                    </ListItemActionButton>
                    <ListItemActionButton
                      variant="danger"
                      onClick={(e) => handleDeleteClick(workflow, e)}
                      title="Delete"
                    >
                      {deletingId === workflow.id ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      ) : (
                        <Trash2 className="w-3.5 h-3.5" />
                      )}
                    </ListItemActionButton>
                  </ListItemActions>
                )}
              </ListItem>
            );
          })
        )}
      </div>

      <AlertDialog
        open={!!pendingDelete}
        title="Delete Workflow?"
        description={`Are you sure you want to delete "${pendingDelete?.name}"? This action cannot be undone.`}
        confirmLabel="Delete"
        cancelLabel="Cancel"
        onConfirm={confirmDelete}
        onCancel={() => setPendingDelete(null)}
        isDestructive={true}
      />

      <AlertDialog
        open={pendingBatchDelete}
        title="Delete Selected Workflows?"
        description={`Are you sure you want to delete ${checkedIds.size} workflow${checkedIds.size > 1 ? 's' : ''}? This action cannot be undone.`}
        confirmLabel="Delete"
        cancelLabel="Cancel"
        onConfirm={confirmBatchDelete}
        onCancel={() => setPendingBatchDelete(false)}
        isDestructive={true}
      />

      <BatchSetModelDialog
        open={batchSettingModels}
        onClose={() => setBatchSettingModels(false)}
        onConfirm={confirmBatchSetModels}
      />

      {publishWorkflow && (
        <PublishDialog
          open={!!publishWorkflow}
          workflow={publishWorkflow}
          onClose={() => setPublishWorkflow(null)}
          onUpdated={(updated) => {
            setPublishWorkflow(null);
            refresh();
          }}
        />
      )}
    </div>
  );
}

export default WorkflowList;
