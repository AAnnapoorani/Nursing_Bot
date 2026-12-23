import React, { useState, useEffect, useCallback } from 'react';
import Header from './components/Header.jsx';
import ChatWindow from './components/ChatWindow.jsx';
import ChatInput from './components/ChatInput.jsx';
import ErrorBanner from './components/ErrorBanner.jsx';
import { sendChatMessage, checkBackendHealth, getSystemInfo, clearSessionHistory } from './services/api.js';

// Helper to generate or restore secure UUID session ID
function getInitialSessionId() {
  try {
    const saved = localStorage.getItem('nursing_chat_session_id');
    if (saved && saved.trim()) return saved.trim();
  } catch (e) {
    console.warn('localStorage read error:', e);
  }
  const newId = (typeof crypto !== 'undefined' && crypto.randomUUID)
    ? crypto.randomUUID()
    : `sess-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
  try {
    localStorage.setItem('nursing_chat_session_id', newId);
  } catch (e) {}
  return newId;
}

// Helper to restore conversation across page refreshes
function getInitialMessages() {
  try {
    const saved = localStorage.getItem('nursing_chat_messages');
    return saved ? JSON.parse(saved) : [];
  } catch (e) {
    return [];
  }
}

export default function App() {
  const [sessionId, setSessionId] = useState(getInitialSessionId);
  const [messages, setMessages] = useState(getInitialMessages);
  const [isLoading, setIsLoading] = useState(false);
  const [backendHealthy, setBackendHealthy] = useState(false);
  const [systemInfo, setSystemInfo] = useState(null);
  const [errorMessage, setErrorMessage] = useState(null);

  // Sync messages to localStorage to preserve state across page refresh
  useEffect(() => {
    try {
      localStorage.setItem('nursing_chat_messages', JSON.stringify(messages));
    } catch (e) {
      console.warn('localStorage write error:', e);
    }
  }, [messages]);

  // Check health and metadata on startup
  const verifyBackendStatus = useCallback(async () => {
    try {
      const health = await checkBackendHealth();
      setBackendHealthy(health.healthy);

      if (health.healthy) {
        setErrorMessage(null);
        const info = await getSystemInfo();
        if (info) setSystemInfo(info);
      } else {
        setErrorMessage('Cannot reach the FastAPI backend server (http://127.0.0.1:8000). Please ensure it is running.');
      }
    } catch (e) {
      setBackendHealthy(false);
      setErrorMessage('Backend connection check failed: ' + e.message);
    }
  }, []);

  useEffect(() => {
    verifyBackendStatus();
    // Periodic check every 30 seconds
    const interval = setInterval(verifyBackendStatus, 30000);
    return () => clearInterval(interval);
  }, [verifyBackendStatus]);

  // Handle question submission with session ID
  const handleSendMessage = async (questionText) => {
    if (!questionText || !questionText.trim() || isLoading) return;

    const userMessageId = `user-${Date.now()}`;
    const userMessage = {
      id: userMessageId,
      role: 'user',
      content: questionText.trim(),
      timestamp: new Date().toISOString()
    };

    setMessages((prev) => [...prev, userMessage]);
    setIsLoading(true);
    setErrorMessage(null);

    try {
      const response = await sendChatMessage(questionText, sessionId);

      // Confirm session ID consistency from backend
      if (response.session_id && response.session_id !== sessionId) {
        setSessionId(response.session_id);
        try {
          localStorage.setItem('nursing_chat_session_id', response.session_id);
        } catch (e) {}
      }

      const botMessage = {
        id: `bot-${Date.now()}`,
        role: 'assistant',
        content: response.answer || 'No response generated.',
        sources: response.sources || [],
        source_details: response.source_details || [],
        provider: response.provider || 'ollama',
        model: response.model || 'qwen2.5:1.5b',
        latency_ms: response.telemetry?.latency_ms,
        routing_mode: response.telemetry?.routing_mode,
        timestamp: new Date().toISOString()
      };

      setMessages((prev) => [...prev, botMessage]);
    } catch (err) {
      console.error('Chat error:', err);
      const safeErrorText = err.message || 'An error occurred while communicating with the assistant.';
      setErrorMessage(safeErrorText);

      // Append error message to chat stream
      const errorMessageObj = {
        id: `err-${Date.now()}`,
        role: 'assistant',
        isError: true,
        content: `Error: ${safeErrorText}`,
        timestamp: new Date().toISOString()
      };

      setMessages((prev) => [...prev, errorMessageObj]);
    } finally {
      setIsLoading(false);
    }
  };

  // Clear chat and reset to brand new isolated session
  const handleClearChat = async () => {
    const oldSessionId = sessionId;
    const newId = (typeof crypto !== 'undefined' && crypto.randomUUID)
      ? crypto.randomUUID()
      : `sess-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;

    setSessionId(newId);
    try {
      localStorage.setItem('nursing_chat_session_id', newId);
      localStorage.removeItem('nursing_chat_messages');
    } catch (e) {}

    setMessages([]);
    setErrorMessage(null);

    // Clean up old session records in backend asynchronously
    if (oldSessionId) {
      clearSessionHistory(oldSessionId).catch((err) => {
        console.warn('Backend clear history error:', err);
      });
    }
  };

  return (
    <div className="flex flex-col h-screen bg-slate-50 text-slate-900 font-sans antialiased overflow-hidden">
      {/* Top Header */}
      <Header
        backendHealthy={backendHealthy}
        systemInfo={systemInfo}
        onClearChat={handleClearChat}
        messageCount={messages.length}
        onRefreshHealth={verifyBackendStatus}
      />

      {/* Dismissible Error Banner */}
      <ErrorBanner
        message={errorMessage}
        onDismiss={() => setErrorMessage(null)}
        onRetry={verifyBackendStatus}
      />

      {/* Main Chat Area */}
      <main className="flex-1 flex flex-col overflow-hidden relative">
        <ChatWindow
          messages={messages}
          isLoading={isLoading}
          onSelectSuggestion={handleSendMessage}
          backendHealthy={backendHealthy}
        />

        {/* Input Bar */}
        <ChatInput
          onSendMessage={handleSendMessage}
          isLoading={isLoading}
          disabled={!backendHealthy}
        />
      </main>
    </div>
  );
}
