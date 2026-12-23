import React, { useState, useRef, useEffect } from 'react';
import { Send, CornerDownLeft, Loader2 } from 'lucide-react';

export default function ChatInput({ onSendMessage, isLoading = false, disabled = false }) {
  const [input, setInput] = useState('');
  const textareaRef = useRef(null);

  // Auto-resize textarea based on input content
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 120)}px`;
    }
  }, [input]);

  const handleSubmit = (e) => {
    if (e) e.preventDefault();
    const clean = input.trim();
    if (!clean || isLoading || disabled) return;

    onSendMessage(clean);
    setInput('');
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleKeyDown = (e) => {
    // Submit on Enter without Shift
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const charCount = input.length;
  const isOverLimit = charCount > 500;
  const isCloseToLimit = charCount > 450;

  return (
    <div className="chat-input-wrapper border-t border-slate-200/90 bg-white/95 backdrop-blur px-4 py-3 sm:px-6">
      <form onSubmit={handleSubmit} className="max-w-4xl mx-auto relative">
        <div className="flex items-end gap-2 bg-slate-50 border border-slate-200 rounded-2xl p-2 focus-within:border-teal-600 focus-within:ring-2 focus-within:ring-teal-100 transition-all">
          <textarea
            ref={textareaRef}
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={disabled || isLoading}
            placeholder={isLoading ? "Generating evidence-grounded answer..." : "Ask any nursing admission, syllabus, vacancy, or career question..."}
            className="w-full resize-none bg-transparent px-2 py-1.5 text-xs sm:text-sm text-slate-800 placeholder-slate-400 focus:outline-none max-h-32 leading-relaxed"
          />

          <div className="flex items-center gap-1.5 flex-shrink-0">
            {/* Character counter */}
            <span
              className={`text-[10px] font-mono px-1 select-none ${
                isOverLimit
                  ? 'text-rose-600 font-bold'
                  : isCloseToLimit
                  ? 'text-amber-600'
                  : 'text-slate-400'
              }`}
            >
              {charCount}/500
            </span>

            {/* Send Button */}
            <button
              type="submit"
              disabled={!input.trim() || isLoading || disabled || isOverLimit}
              className={`p-2 rounded-xl flex items-center justify-center transition-all ${
                input.trim() && !isLoading && !isOverLimit && !disabled
                  ? 'bg-teal-700 text-white hover:bg-teal-800 shadow-sm'
                  : 'bg-slate-200 text-slate-400 cursor-not-allowed'
              }`}
              title="Send question (Enter)"
            >
              {isLoading ? (
                <Loader2 className="w-4 h-4 animate-spin text-teal-700" />
              ) : (
                <Send className="w-4 h-4" />
              )}
            </button>
          </div>
        </div>

        {/* Footnote hint */}
        <div className="flex items-center justify-between mt-1.5 px-2 text-[10px] text-slate-400">
          <span>Press <strong>Enter</strong> to send, <strong>Shift + Enter</strong> for new line</span>
          <span>Grounded in Tamil Nadu & Indian Nursing Council Records</span>
        </div>
      </form>
    </div>
  );
}

