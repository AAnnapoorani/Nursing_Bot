import React from 'react';
import { User, Bot, Clock, Cpu, AlertTriangle } from 'lucide-react';
import SourceAccordion from './SourceAccordion.jsx';

/**
 * Format markdown-like text (bold, bullet points, headers) cleanly without external heavy markdown parsers.
 */
function FormattedText({ text = '' }) {
  if (!text) return null;

  const lines = text.split('\n');

  return (
    <div className="formatted-message space-y-2">
      {lines.map((line, idx) => {
        const trimmed = line.trim();

        if (!trimmed) {
          return <div key={idx} className="h-1.5" />;
        }

        // Bullet point
        if (trimmed.startsWith('- ') || trimmed.startsWith('• ') || trimmed.startsWith('* ')) {
          const content = trimmed.substring(2);
          return (
            <div key={idx} className="flex items-start gap-2 text-xs sm:text-sm pl-1 leading-relaxed">
              <span className="text-teal-600 font-bold select-none">•</span>
              <div>{renderInlineFormatting(content)}</div>
            </div>
          );
        }

        // Bold headers
        if (trimmed.startsWith('### ')) {
          return (
            <h4 key={idx} className="font-semibold text-slate-800 text-xs sm:text-sm mt-2">
              {trimmed.substring(4)}
            </h4>
          );
        }

        return (
          <p key={idx} className="text-xs sm:text-sm leading-relaxed text-slate-800">
            {renderInlineFormatting(line)}
          </p>
        );
      })}
    </div>
  );
}

function renderInlineFormatting(str) {
  // Bold formatting **text**
  const parts = str.split(/(\*\*.*?\*\*)/g);
  return parts.map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={i} className="font-semibold text-slate-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return part;
  });
}

export default function ChatMessage({ message }) {
  const isUser = message.role === 'user';
  const isError = message.isError;

  return (
    <div
      className={`chat-message-row flex w-full mb-4 ${
        isUser ? 'justify-end' : 'justify-start'
      } animate-fadeIn`}
    >
      <div
        className={`flex items-start gap-3 max-w-[90%] sm:max-w-[80%] ${
          isUser ? 'flex-row-reverse' : 'flex-row'
        }`}
      >
        {/* Avatar */}
        <div
          className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 shadow-sm ${
            isUser
              ? 'bg-teal-700 text-white'
              : isError
              ? 'bg-rose-100 text-rose-700 border border-rose-200'
              : 'bg-teal-50 border border-teal-200 text-teal-800'
          }`}
        >
          {isUser ? <User className="w-4 h-4" /> : isError ? <AlertTriangle className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
        </div>

        {/* Message Bubble */}
        <div
          className={`message-bubble p-4 rounded-2xl shadow-sm text-sm ${
            isUser
              ? 'bg-teal-700 text-white rounded-tr-none'
              : isError
              ? 'bg-rose-50/80 border border-rose-200 text-rose-900 rounded-tl-none'
              : 'bg-white border border-slate-200/90 text-slate-800 rounded-tl-none'
          }`}
        >
          {/* Header/Sender Label */}
          <div className="flex items-center justify-between gap-3 mb-1 text-[11px] opacity-75">
            <span className="font-medium">
              {isUser ? 'You' : 'Nursing Career Assistant'}
            </span>
            {message.timestamp && (
              <span className="text-[10px]">
                {new Date(message.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
              </span>
            )}
          </div>

          {/* Content */}
          <div className="message-content">
            {isUser ? (
              <p className="whitespace-pre-wrap leading-relaxed text-xs sm:text-sm">{message.content}</p>
            ) : (
              <FormattedText text={message.content} />
            )}
          </div>

          {/* Sources Accordion */}
          {!isUser && !isError && ((message.source_details && message.source_details.length > 0) || (message.sources && message.sources.length > 0)) && (
            <SourceAccordion sources={message.sources} sourceDetails={message.source_details} />
          )}

          {/* Telemetry Footer */}
          {!isUser && !isError && (message.provider || message.latency_ms) && (
            <div className="flex items-center gap-3 mt-2.5 pt-2 border-t border-slate-100 text-[10px] text-slate-400">
              {message.provider && (
                <span className="flex items-center gap-1 font-mono">
                  <Cpu className="w-3 h-3 text-slate-400" />
                  {message.provider}:{message.model || 'qwen2.5:1.5b'}
                </span>
              )}
              {message.latency_ms !== undefined && (
                <span className="flex items-center gap-1 font-mono">
                  <Clock className="w-3 h-3 text-slate-400" />
                  {(message.latency_ms / 1000).toFixed(1)}s
                </span>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

