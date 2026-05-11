import React, { useState } from 'react';
import { X, Check } from 'lucide-react';

export interface BatchModelConfig {
    model: string;
    base_url: string;
}

export interface BatchSetModelConfig {
    'tool-use': BatchModelConfig;
    'computer-use': BatchModelConfig;
    'browser-use': BatchModelConfig;
}

export interface BatchSetModelDialogProps {
    open: boolean;
    onClose: () => void;
    onConfirm: (config: BatchSetModelConfig) => void;
}

const TABS = [
    { id: 'tool-use', label: 'Tool Use (LLM)' },
    { id: 'computer-use', label: 'Computer Use' },
    { id: 'browser-use', label: 'Browser Use' },
] as const;

// We redefine them here so we don't circularly depend on node-details, or we could import them if they were exported.
// Since they aren't exported from node-details, we define a comprehensive set.
const MODELS: Record<string, { value: string; label: string }[]> = {
    'tool-use': [
        { value: 'gpt-4o', label: 'GPT-4o' },
        { value: 'gpt-4o-mini', label: 'GPT-4o Mini' },
        { value: 'gpt-5.2', label: 'GPT-5.2' },
        { value: 'gpt-4-turbo', label: 'GPT-4 Turbo' },
        { value: 'claude-3-5-sonnet', label: 'Claude 3.5 Sonnet' },
        { value: 'claude-sonnet-4.6', label: 'Claude 4.6 Sonnet' },
        { value: 'claude-3-opus', label: 'Claude 3 Opus' },
        { value: 'gemini-pro', label: 'Gemini Pro' },
        { value: 'gemini-3-flash-preview', label: 'Gemini 3 Flash' },
        { value: 'UITars1.5[benchmark]', label: 'UITars1.5[benchmark]' },
        { value: 'Qwen3vl-32B[benchmark]', label: 'Qwen3vl-32B[benchmark]' },
        { value: 'claude-4.6-opus[benchmark]', label: 'claude-4.6-opus[benchmark]' },
        { value: 'gpt-5.3-codex[benchmark]', label: 'gpt-5.3-codex[benchmark]' },
        { value: 'Evocua-32B[benchmark]', label: 'Evocua-32B[benchmark]' },
    ],
    'computer-use': [
        { value: 'gemini-3-flash-preview', label: 'Gemini 3 Flash' },
        { value: 'gemini-2.5-pro', label: 'Gemini 2.5 Pro' },
        { value: 'gemini-2.0-flash-exp', label: 'Gemini 2.0 Flash' },
        { value: 'claude-3-5-sonnet-20241022', label: 'Claude 3.5 Sonnet' },
        { value: 'claude-sonnet-4.6', label: 'Claude 4.6 Sonnet' },
        { value: 'gpt-4o', label: 'GPT-4o' },
        { value: 'gpt-5.1', label: 'GPT-5.1' },
        { value: 'gpt-5.2', label: 'GPT-5.2' },
        { value: 'UITars1.5[benchmark]', label: 'UITars1.5[benchmark]' },
        { value: 'Qwen3vl-32B[benchmark]', label: 'Qwen3vl-32B[benchmark]' },
        { value: 'claude-4.6-opus[benchmark]', label: 'claude-4.6-opus[benchmark]' },
        { value: 'gpt-5.3-codex[benchmark]', label: 'gpt-5.3-codex[benchmark]' },
        { value: 'Evocua-32B[benchmark]', label: 'Evocua-32B[benchmark]' },
    ],
    'browser-use': [
        { value: 'gpt-4o', label: 'GPT-4o' },
        { value: 'gpt-5.2', label: 'GPT-5.2' },
        { value: 'claude-3-5-sonnet', label: 'Claude 3.5 Sonnet' },
        { value: 'claude-sonnet-4.6', label: 'Claude 4.6 Sonnet' },
        { value: 'gemini-pro', label: 'Gemini Pro' },
        { value: 'gemini-3-flash-preview', label: 'Gemini 3 Flash' },
        { value: 'UITars1.5[benchmark]', label: 'UITars1.5[benchmark]' },
        { value: 'Qwen3vl-32B[benchmark]', label: 'Qwen3vl-32B[benchmark]' },
        { value: 'claude-4.6-opus[benchmark]', label: 'claude-4.6-opus[benchmark]' },
        { value: 'gpt-5.3-codex[benchmark]', label: 'gpt-5.3-codex[benchmark]' },
        { value: 'Evocua-32B[benchmark]', label: 'Evocua-32B[benchmark]' },
    ]
};

const DEFAULT_CONFIG: BatchSetModelConfig = {
    'tool-use': { model: 'gpt-4o', base_url: '' },
    'computer-use': { model: 'gemini-3-flash-preview', base_url: '' },
    'browser-use': { model: 'gpt-4o', base_url: '' },
};

export function BatchSetModelDialog({ open, onClose, onConfirm }: BatchSetModelDialogProps) {
    const [activeTab, setActiveTab] = useState<keyof BatchSetModelConfig>('tool-use');
    const [configs, setConfigs] = useState<BatchSetModelConfig>(DEFAULT_CONFIG);

    if (!open) return null;

    const updateConfig = (key: keyof BatchModelConfig, value: string) => {
        setConfigs(prev => ({
            ...prev,
            [activeTab]: {
                ...prev[activeTab],
                [key]: value
            }
        }));
    };

    const handleConfirm = () => {
        onConfirm(configs);
    };

    return (
        <div className="fixed inset-0 z-[60] flex items-center justify-center">
            <div className="absolute inset-0 bg-black/30" onClick={onClose} />

            <div className="relative w-[480px] max-h-[calc(100vh-40px)] bg-white border border-black/10 rounded-lg shadow-2xl flex flex-col overflow-hidden animate-in fade-in zoom-in-95 duration-200">

                {/* Header */}
                <div className="px-5 py-4 border-b border-black/5 flex items-center justify-between bg-black/[0.02]">
                    <div>
                        <h2 className="text-[14px] font-semibold text-black/90 tracking-tight">Set Models for Selected Workflows</h2>
                        <p className="text-[11px] text-black/50 mt-0.5">Configure models and optional base URLs for specific node types.</p>
                    </div>
                    <button
                        onClick={onClose}
                        className="w-8 h-8 inline-flex items-center justify-center rounded-sm text-black/40 hover:text-black/80 hover:bg-black/5 transition-colors"
                    >
                        <X className="w-4 h-4" />
                    </button>
                </div>

                {/* Tabs */}
                <div className="flex gap-4 px-5 pt-3 border-b border-black/5 bg-black/[0.02]">
                    {TABS.map((tab) => {
                        const isActive = activeTab === tab.id;
                        return (
                            <button
                                key={tab.id}
                                onClick={() => setActiveTab(tab.id as keyof BatchSetModelConfig)}
                                className={`pb-3 text-[12px] font-medium transition-colors border-b-2 -mb-[1px] ${isActive
                                    ? 'border-blue-500 text-blue-600'
                                    : 'border-transparent text-black/50 hover:text-black/80 hover:border-black/10'
                                    }`}
                            >
                                {tab.label}
                            </button>
                        );
                    })}
                </div>

                {/* Configuration Body */}
                <div className="p-5 flex-1 min-h-0 overflow-y-auto flex flex-col gap-4">
                    {/* Model Select */}
                    <div className="flex flex-col gap-1.5">
                        <span className="text-[11px] font-bold text-black/40 uppercase tracking-wider">Model</span>
                        <select
                            value={configs[activeTab].model}
                            onChange={(e) => updateConfig('model', e.target.value)}
                            className="h-8 px-2 text-[12px] bg-white border border-black/10 rounded-sm focus:outline-none focus:border-blue-500/50 focus:ring-1 focus:ring-blue-500/50"
                        >
                            {MODELS[activeTab].map((m) => (
                                <option key={m.value} value={m.value}>{m.label}</option>
                            ))}
                        </select>
                    </div>

                    {/* Base URL */}
                    <div className="flex flex-col gap-1.5">
                        <span className="text-[11px] font-bold text-black/40 uppercase tracking-wider">Base URL (Optional)</span>
                        <input
                            type="text"
                            value={configs[activeTab].base_url}
                            onChange={(e) => updateConfig('base_url', e.target.value)}
                            placeholder={`e.g. https://api.openai.com/v1`}
                            className="h-8 px-2 text-[12px] bg-white border border-black/10 rounded-sm focus:outline-none focus:border-blue-500/50 focus:ring-1 focus:ring-blue-500/50 placeholder:text-black/20"
                        />
                    </div>
                </div>

                {/* Footer */}
                <div className="px-5 py-4 border-t border-black/5 bg-black/[0.02] flex items-center justify-end gap-2">
                    <button
                        onClick={onClose}
                        className="px-4 h-8 text-[12px] font-medium text-black/60 hover:text-black/90 hover:bg-black/5 rounded-sm transition-colors"
                    >
                        Cancel
                    </button>
                    <button
                        onClick={handleConfirm}
                        className="flex items-center gap-1.5 px-4 h-8 text-[12px] font-medium text-white bg-blue-600 hover:bg-blue-700 rounded-sm shadow-sm transition-colors"
                    >
                        <Check className="w-3.5 h-3.5" />
                        Apply Settings
                    </button>
                </div>
            </div>
        </div>
    );
}
