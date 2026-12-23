import React from 'react';
import { Activity, Database, RefreshCw, Trash2, HeartPulse, CheckCircle2, AlertCircle } from 'lucide-react';

export default function Header({
  backendHealthy = false,
  systemInfo = null,
  onClearChat,
  messageCount = 0,
  onRefreshHealth
}) {
  return (
    <header className="border-b border-slate-200/90 bg-white/95 backdrop-blur sticky top-0 z-10 px-4 py-3 sm:px-6">
      <div className="max-w-5xl mx-auto flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        {/* Title and Badge */}
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-teal-600 text-white flex items-center justify-center shadow-sm flex-shrink-0">
            <HeartPulse className="w-6 h-6" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-base sm:text-lg font-bold text-slate-800 tracking-tight">
                Nursing Career Assistant
              </h1>
              <span className="hidden sm:inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold bg-teal-50 text-teal-700 border border-teal-200">
                TN & India Grounded RAG
              </span>
            </div>
            <p className="text-xs text-slate-500">
              Evidence-based college admissions, curriculum, seat vacancies & career pathways
            </p>
          </div>
        </div>

        {/* Status Indicators & Actions */}
        <div className="flex items-center gap-2 sm:gap-3 flex-wrap sm:flex-nowrap justify-between sm:justify-end">
          {/* Live Status Badge */}
          <div
            className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${
              backendHealthy
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : 'bg-rose-50 text-rose-700 border-rose-200'
            }`}
            title={backendHealthy ? 'FastAPI Backend online on port 8000' : 'FastAPI Backend unreachable'}
          >
            {backendHealthy ? (
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
            ) : (
              <AlertCircle className="w-3.5 h-3.5 text-rose-600" />
            )}
            <span className="text-[11px]">
              {backendHealthy
                ? `${systemInfo?.llm?.active_provider || 'Ollama'}:${systemInfo?.llm?.active_model || 'qwen2.5:1.5b'}`
                : 'Backend Offline'}
            </span>
          </div>

          {/* Database Chunks Badge */}
          {backendHealthy && (
            <div
              className="hidden md:flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-slate-50 text-slate-600 border border-slate-200"
              title="PostgreSQL pgvector verified chunks"
            >
              <Database className="w-3.5 h-3.5 text-teal-600" />
              <span className="text-[11px]">2,937 Chunks</span>
            </div>
          )}

          {/* Refresh Connection Button */}
          <button
            onClick={onRefreshHealth}
            className="p-1.5 rounded-lg text-slate-500 hover:text-teal-700 hover:bg-slate-100 transition-colors"
            title="Check connection"
            aria-label="Refresh backend status"
          >
            <RefreshCw className="w-4 h-4" />
          </button>

          {/* Clear Chat Button */}
          {messageCount > 0 && (
            <button
              onClick={onClearChat}
              className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium text-slate-600 hover:text-rose-700 hover:bg-rose-50 border border-slate-200 transition-colors"
              title="Clear current session"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Clear Chat</span>
            </button>
          )}
        </div>
      </div>
    </header>
  );
}

