import React, { useRef, useEffect } from 'react';
import { Bot, Sparkles, BookOpen, HeartHandshake } from 'lucide-react';
import ChatMessage from './ChatMessage.jsx';
import SuggestionChips from './SuggestionChips.jsx';

export default function ChatWindow({
  messages = [],
  isLoading = false,
  onSelectSuggestion,
  backendHealthy = true
}) {
  const bottomRef = useRef(null);

  // Smooth auto-scroll to latest message
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  return (
    <div className="chat-window-scroll flex-1 overflow-y-auto px-4 py-6 sm:px-6">
      <div className="max-w-4xl mx-auto flex flex-col justify-start min-h-full">
        {messages.length === 0 ? (
          <div className="welcome-splash flex flex-col items-center justify-center my-auto py-8 text-center animate-fadeIn">
            <div className="w-14 h-14 rounded-2xl bg-teal-50 border border-teal-200 text-teal-700 flex items-center justify-center mb-4 shadow-sm">
              <HeartHandshake className="w-8 h-8" />
            </div>

            <h2 className="text-xl sm:text-2xl font-bold text-slate-800 tracking-tight">
              Welcome to the Nursing Career Assistant
            </h2>
            <p className="text-xs sm:text-sm text-slate-500 max-w-lg mt-2 leading-relaxed">
              Ask any question about B.Sc / M.Sc Nursing admissions, 8-semester syllabi,
              Tamil Nadu government seat vacancies, GNM career pathways, or UK NMC registration.
            </p>

            {/* Quick-start Suggestions */}
            <SuggestionChips
              onSelect={onSelectSuggestion}
              disabled={isLoading || !backendHealthy}
            />
          </div>
        ) : (
          <div className="message-list flex-1 pb-4">
            {messages.map((msg, index) => (
              <ChatMessage key={msg.id || index} message={msg} />
            ))}

            {/* Loading Indicator */}
            {isLoading && (
              <div className="flex items-start gap-3 mb-4 animate-fadeIn">
                <div className="w-8 h-8 rounded-full bg-teal-50 border border-teal-200 text-teal-700 flex items-center justify-center flex-shrink-0 shadow-sm">
                  <Bot className="w-4 h-4 animate-pulse" />
                </div>
                <div className="bg-white border border-slate-200 rounded-2xl rounded-tl-none p-4 shadow-sm text-xs sm:text-sm text-slate-600 flex items-center gap-3">
                  <div className="typing-dots flex items-center gap-1">
                    <span className="w-2 h-2 rounded-full bg-teal-600 animate-bounce" style={{ animationDelay: '0ms' }} />
                    <span className="w-2 h-2 rounded-full bg-teal-600 animate-bounce" style={{ animationDelay: '150ms' }} />
                    <span className="w-2 h-2 rounded-full bg-teal-600 animate-bounce" style={{ animationDelay: '300ms' }} />
                  </div>
                  <span className="text-slate-500 text-xs">
                    Searching 2,937 verified knowledge records & reasoning...
                  </span>
                </div>
              </div>
            )}

            <div ref={bottomRef} />
          </div>
        )}
      </div>
    </div>
  );
}

