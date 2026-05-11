import React from 'react';
import { Video, LayoutTemplate, Sparkles, Play } from 'lucide-react';

interface EmptyStateSelectorProps {
  onCreateEmpty: () => void;
  onCreateFromDemo: () => void;
}

export function EmptyStateSelector({ onCreateEmpty, onCreateFromDemo }: EmptyStateSelectorProps) {
  return (
    <div className="w-full h-full bg-[#FAFAFA] flex flex-col items-center justify-center overflow-y-auto font-sans selection:bg-black/5">
      {/* Subtle background pattern */}
      <div 
        className="absolute inset-0 opacity-[0.4] pointer-events-none"
        style={{
          backgroundImage: 'radial-gradient(circle at 1px 1px, rgba(0,0,0,0.03) 1px, transparent 0)',
          backgroundSize: '24px 24px'
        }}
      />

      <div className="w-full max-w-[800px] px-8 py-12 flex flex-col gap-6 animate-in fade-in zoom-in-95 duration-500 relative z-10">
        
        {/* Header */}
        <div className="space-y-2 text-center">
          <h1 className="text-xl font-black text-black tracking-tight">Initialize Workflow</h1>
          <p className="text-sm text-black/50 font-medium">
            Choose how to start building your agent.
          </p>
        </div>

        {/* Divider */}
        <div className="h-px bg-gradient-to-r from-transparent via-black/10 to-transparent" />

        {/* Cards */}
        <div className="grid grid-cols-2 gap-5">
          
          {/* From Demonstration - Orange highlighted card */}
          <button
            onClick={onCreateFromDemo}
            className="group relative flex flex-col items-start p-5 bg-gradient-to-br from-orange-50/60 via-amber-50/30 to-stone-50 border border-orange-200/40 hover:border-orange-300/60 transition-all text-left overflow-hidden hover:shadow-[0_8px_30px_-8px_rgba(194,114,63,0.2)]"
          >
            {/* Subtle radial glow */}
            <div 
              className="absolute -top-20 -right-20 w-40 h-40 opacity-30 group-hover:opacity-50 transition-opacity pointer-events-none"
              style={{
                background: 'radial-gradient(circle, rgba(234,162,107,0.4) 0%, transparent 70%)'
              }}
            />
            
            {/* Grid pattern overlay - softer orange */}
            <div 
              className="absolute inset-0 opacity-[0.12] group-hover:opacity-[0.18] transition-opacity pointer-events-none"
              style={{
                backgroundImage: 'linear-gradient(to right, rgb(194 114 63 / 0.35) 1px, transparent 1px), linear-gradient(to bottom, rgb(194 114 63 / 0.35) 1px, transparent 1px)',
                backgroundSize: '20px 20px'
              }}
            />
            
            {/* Decorative corner accent */}
            <div className="absolute top-0 right-0 w-16 h-16 overflow-hidden">
              <div className="absolute top-0 right-0 w-[1.5px] h-10 bg-gradient-to-b from-orange-300/50 to-transparent" />
              <div className="absolute top-0 right-0 h-[1.5px] w-10 bg-gradient-to-l from-orange-300/50 to-transparent" />
            </div>

            {/* AI Powered badge */}
            <div className="absolute top-3 right-3 px-2 py-0.5 bg-orange-500/90 text-white text-[9px] font-bold uppercase tracking-wider rounded-sm flex items-center gap-1">
              <Sparkles className="w-2.5 h-2.5" />
              AI Powered
            </div>
            
            {/* Icon */}
            <div className="w-10 h-10 bg-gradient-to-br from-orange-400/90 to-amber-600/90 text-white flex items-center justify-center transition-all group-hover:from-orange-500 group-hover:to-amber-700 group-hover:shadow-md relative z-10">
              <Video className="w-5 h-5" />
            </div>
            
            {/* Content */}
            <div className="mt-4 space-y-1.5 flex-1 relative z-10 pr-4">
              <h3 className="font-bold text-[15px] text-stone-800 group-hover:text-stone-900 leading-tight">
                From Demonstration
              </h3>
              <p className="text-xs text-stone-500 leading-relaxed">
                Record your actions on the screen. AI will analyze and generate an agent workflow automatically.
              </p>
            </div>
            
            {/* Footer */}
            <div className="mt-4 flex items-center gap-1.5 px-3 py-1.5 text-[10px] text-orange-600/70 font-semibold uppercase tracking-wider group-hover:text-orange-700 transition-colors relative z-10">
              <Play className="w-3 h-3" />
              <span>Start Recording</span>
            </div>
            
            {/* Hover indicator bar */}
            <div className="absolute bottom-0 left-0 right-0 h-[2px] bg-gradient-to-r from-orange-400/80 to-amber-500/80 scale-x-0 group-hover:scale-x-100 transition-transform origin-left" />
          </button>

          {/* Empty Workflow - Standard card */}
          <button
            onClick={onCreateEmpty}
            className="group relative flex flex-col items-start p-5 bg-white border border-black/[0.08] hover:border-black/20 transition-all text-left overflow-hidden hover:shadow-[0_4px_20px_-4px_rgba(0,0,0,0.1)]"
          >
            {/* Decorative corner line */}
            <div className="absolute top-0 right-0 w-12 h-12 overflow-hidden">
              <div className="absolute top-0 right-0 w-[1px] h-8 bg-gradient-to-b from-black/10 to-transparent" />
              <div className="absolute top-0 right-0 h-[1px] w-8 bg-gradient-to-l from-black/10 to-transparent" />
            </div>
            
            {/* Icon */}
            <div className="w-10 h-10 bg-black/5 text-black/70 flex items-center justify-center transition-colors group-hover:bg-black group-hover:text-white">
              <LayoutTemplate className="w-5 h-5" />
            </div>
            
            {/* Content */}
            <div className="mt-4 space-y-1.5 flex-1 pr-6">
              <h3 className="font-bold text-[15px] text-black/90 group-hover:text-black leading-tight">
                Empty Workflow
              </h3>
              <p className="text-xs text-black/50 leading-relaxed">
                Start with a blank canvas and build your workflow manually using the node editor.
              </p>
            </div>
            
            {/* Footer */}
            <div className="mt-4 flex items-center gap-1.5 px-3 py-1.5 text-[10px] text-black/50 font-semibold uppercase tracking-wider group-hover:text-black/70 transition-colors">
              <LayoutTemplate className="w-3 h-3" />
              <span>Create Blank</span>
            </div>
            
            {/* Hover indicator bar */}
            <div className="absolute bottom-0 left-0 right-0 h-[2px] bg-black scale-x-0 group-hover:scale-x-100 transition-transform origin-left" />
          </button>

        </div>

        {/* Footer hint */}
        <div className="flex items-center justify-center gap-2 text-[11px] text-black/30 font-medium pt-2">
          <span>AI-powered workflow generation saves time</span>
          <span className="w-1 h-1 rounded-full bg-black/20" />
          <span>Manual mode for full control</span>
        </div>

      </div>
    </div>
  );
}


