import React from 'react';
import { AlertCircle, X, RefreshCw } from 'lucide-react';

export default function ErrorBanner({ message, onDismiss, onRetry }) {
  if (!message) return null;

  return (
    <div className="bg-rose-50 border-b border-rose-200 px-4 py-2.5 sm:px-6 animate-fadeIn">
      <div className="max-w-4xl mx-auto flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-xs sm:text-sm text-rose-800">
          <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
          <span className="leading-snug">{message}</span>
        </div>

        <div className="flex items-center gap-2 flex-shrink-0">
          {onRetry && (
            <button
              onClick={onRetry}
              className="flex items-center gap-1 text-xs font-medium text-rose-700 hover:text-rose-900 bg-rose-100/70 hover:bg-rose-200 px-2 py-1 rounded transition-colors"
            >
              <RefreshCw className="w-3 h-3" />
              <span>Retry</span>
            </button>
          )}

          {onDismiss && (
            <button
              onClick={onDismiss}
              className="text-rose-400 hover:text-rose-600 p-1 rounded transition-colors"
              aria-label="Dismiss error banner"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

