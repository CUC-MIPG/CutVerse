'use client';

import React, { useState, useRef, useEffect } from 'react';
import { FolderOpen, Puzzle, Search, KeyRound, Radio, Monitor, GitBranch } from 'lucide-react';
import { createPortal } from 'react-dom';
import clsx from 'clsx';
import { UserMenu } from './UserMenu';
import { useTranslation } from 'react-i18next';

export type ActivityId = 'explorer' | 'environment' | 'search' | 'skills' | 'workflow' | 'api' | 'remote';

interface ActivityBarProps {
  activeActivity: ActivityId | null;
  onActivityChange: (activity: ActivityId | null) => void;
}

interface ActivityItem {
  id: ActivityId;
  icon: React.ReactNode;
  titleKey: string;
  hintKey: string;
}

function ActivityTooltip({ title, hint, anchor }: { title: string; hint: string; anchor: DOMRect }) {
  return createPortal(
    <div
      className="fixed z-[9999] pointer-events-none animate-in fade-in duration-150"
      style={{
        left: anchor.right + 8,
        top: anchor.top + anchor.height / 2,
        transform: 'translateY(-50%)',
      }}
    >
      <div className="bg-[var(--bg-primary,#fff)] border border-[var(--border-primary,rgba(0,0,0,0.1))] shadow-[0_4px_16px_rgba(0,0,0,0.15)] px-3 py-2 max-w-[200px]">
        <div className="text-[11px] font-bold text-[var(--text-primary,#000)] uppercase tracking-wider leading-none mb-1">
          {title}
        </div>
        <div className="text-[10px] text-[var(--text-secondary,rgba(0,0,0,0.5))] leading-relaxed">
          {hint}
        </div>
      </div>
    </div>,
    document.body
  );
}

export function ActivityBar({ activeActivity, onActivityChange }: ActivityBarProps) {
  const { t } = useTranslation();
  const [hoveredId, setHoveredId] = useState<ActivityId | null>(null);
  const [hoverRect, setHoverRect] = useState<DOMRect | null>(null);
  const hoverTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const activities: ActivityItem[] = [
    { id: 'explorer', icon: <FolderOpen className="w-4.5 h-4.5" />, titleKey: 'workspace.fileExplorer.title', hintKey: 'workspace.fileExplorer.panelHint' },
    { id: 'search', icon: <Search className="w-4.5 h-4.5" />, titleKey: 'workspace.search.title', hintKey: 'workspace.search.panelHint' },
    { id: 'workflow', icon: <GitBranch className="w-4.5 h-4.5" />, titleKey: 'workspace.workflow.title', hintKey: 'workspace.workflow.panelHint' },
    { id: 'skills', icon: <Puzzle className="w-4.5 h-4.5" />, titleKey: 'workspace.skills.title', hintKey: 'workspace.skills.panelHint' },
    { id: 'environment', icon: <Monitor className="w-4.5 h-4.5" />, titleKey: 'workspace.environment.title', hintKey: 'workspace.environment.panelHint' },
    { id: 'api', icon: <KeyRound className="w-4.5 h-4.5" />, titleKey: 'workspace.api.title', hintKey: 'workspace.api.panelHint' },
    { id: 'remote', icon: <Radio className="w-4.5 h-4.5" />, titleKey: 'workspace.remote.title', hintKey: 'workspace.remote.panelHint' },
  ];

  useEffect(() => {
    return () => {
      if (hoverTimerRef.current) clearTimeout(hoverTimerRef.current);
    };
  }, []);

  const handleMouseEnter = (id: ActivityId, e: React.MouseEvent) => {
    if (hoverTimerRef.current) clearTimeout(hoverTimerRef.current);
    const rect = e.currentTarget.getBoundingClientRect();
    hoverTimerRef.current = setTimeout(() => {
      setHoveredId(id);
      setHoverRect(rect);
    }, 400);
  };

  const handleMouseLeave = () => {
    if (hoverTimerRef.current) clearTimeout(hoverTimerRef.current);
    setHoveredId(null);
    setHoverRect(null);
  };

  return (
    <div className="h-full w-[48px] bg-[#F2F1EE] flex flex-col items-center py-2 border-r border-divider">
      <div className="flex-1 flex flex-col items-center w-full">
        {activities.map((activity) => {
          const isActive = activeActivity === activity.id;
          return (
            <button
              key={activity.id}
              onClick={() => {
                if (isActive) {
                  onActivityChange(null);
                } else {
                  onActivityChange(activity.id);
                }
              }}
              onMouseEnter={(e) => handleMouseEnter(activity.id, e)}
              onMouseLeave={handleMouseLeave}
              className={clsx(
                'w-[48px] h-[48px] flex items-center justify-center transition-all duration-150 relative group',
                isActive
                  ? 'bg-white/50 text-black/90'
                  : 'text-black/40 hover:bg-black/5 hover:text-black/70'
              )}
            >
              {activity.icon}
              {isActive && (
                <div className="absolute left-0 top-0 bottom-0 w-[2px] bg-orange-500" />
              )}
              {!isActive && (
                <div className="absolute inset-0 bg-black/0 group-hover:bg-black/5 transition-colors rounded-sm" />
              )}
            </button>
          );
        })}
      </div>
      
      <UserMenu />

      {hoveredId && hoverRect && (() => {
        const activity = activities.find(a => a.id === hoveredId);
        if (!activity) return null;
        return (
          <ActivityTooltip
            title={t(activity.titleKey)}
            hint={t(activity.hintKey)}
            anchor={hoverRect}
          />
        );
      })()}
    </div>
  );
}
