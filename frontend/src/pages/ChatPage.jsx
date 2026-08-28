import { useState, useRef, useEffect, useCallback } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useIsMobile } from '../hooks/useMediaQuery.js';
import Sidebar from '../components/layout/Sidebar.jsx';
import Header from '../components/layout/Header.jsx';
import WelcomeScreen from '../components/chat/WelcomeScreen.jsx';
import MessageThread from '../components/chat/MessageThread.jsx';
import ChatComposer from '../components/chat/ChatComposer.jsx';
import ScrollToLatest from '../components/chat/ScrollToLatest.jsx';
import GenerationIndicator from '../components/chat/GenerationIndicator.jsx';
import { getModels, streamChat, getHealth, uploadFile } from '../services/chatApi.js';
import {
  listConversations,
  getConversation,
  createConversation,
  updateConversation,
  deleteConversation,
  searchConversations,
} from '../services/conversationApi.js';

// ── IndexedDB helpers for offline cache ────────────────────────────
const DB_NAME = 'nativemind-cache';
const DB_VERSION = 1;
const CONVS_STORE = 'conversations';
const MSGS_STORE = 'messages';

function openDB() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onerror = () => reject(request.error);
    request.onsuccess = () => resolve(request.result);
    request.onupgradeneeded = (event) => {
      const db = event.target.result;
      if (!db.objectStoreNames.contains(CONVS_STORE)) {
        db.createObjectStore(CONVS_STORE, { keyPath: 'id' });
      }
      if (!db.objectStoreNames.contains(MSGS_STORE)) {
        db.createObjectStore(MSGS_STORE, { keyPath: 'id' });
      }
    };
  });
}

async function cacheConversations(conversations) {
  try {
    const db = await openDB();
    const tx = db.transaction(CONVS_STORE, 'readwrite');
    const store = tx.objectStore(CONVS_STORE);
    for (const conv of conversations) {
      store.put(conv);
    }
    await new Promise((resolve, reject) => {
      tx.oncomplete = resolve;
      tx.onerror = () => reject(tx.error);
    });
  } catch { /* ignore cache errors */ }
}

async function getCachedConversations() {
  try {
    const db = await openDB();
    const tx = db.transaction(CONVS_STORE, 'readonly');
    const store = tx.objectStore(CONVS_STORE);
    return new Promise((resolve) => {
      const request = store.getAll();
      request.onsuccess = () => resolve(request.result || []);
      request.onerror = () => resolve([]);
    });
  } catch {
    return [];
  }
}

async function cacheMessages(convId, messages) {
  try {
    const db = await openDB();
    const tx = db.transaction(MSGS_STORE, 'readwrite');
    const store = tx.objectStore(MSGS_STORE);
    store.put({ id: convId, messages });
    await new Promise((resolve, reject) => {
      tx.oncomplete = resolve;
      tx.onerror = () => reject(tx.error);
    });
  } catch { /* ignore cache errors */ }
}

async function getCachedMessages(convId) {
  try {
    const db = await openDB();
    const tx = db.transaction(MSGS_STORE, 'readonly');
    const store = tx.objectStore(MSGS_STORE);
    return new Promise((resolve) => {
      const request = store.get(convId);
      request.onsuccess = () => resolve(request.result?.messages || []);
      request.onerror = () => resolve([]);
    });
  } catch {
    return [];
  }
}

async function removeCachedMessages(convId) {
  try {
    const db = await openDB();
    const tx = db.transaction(MSGS_STORE, 'readwrite');
    const store = tx.objectStore(MSGS_STORE);
    store.delete(convId);
    await new Promise((resolve) => { tx.oncomplete = resolve; tx.onerror = resolve; });
  } catch { /* ignore */ }
}

async function clearAllCache() {
  try {
    const db = await openDB();
    const tx1 = db.transaction(CONVS_STORE, 'readwrite');
    tx1.objectStore(CONVS_STORE).clear();
    const tx2 = db.transaction(MSGS_STORE, 'readwrite');
    tx2.objectStore(MSGS_STORE).clear();
  } catch { /* ignore */ }
}

// ── Helpers ────────────────────────────────────────────────────────
function formatTime() {
  const now = new Date();
  return now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

// Convert server timestamp to display time
function formatDisplayTime(isoString) {
  if (!isoString) return formatTime();
  const d = new Date(isoString);
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function generateTitle(text) {
  const words = text.split(/\s+/).slice(0, 6);
  return words.join(' ') + (text.split(/\s+/).length > 6 ? '…' : '');
}

// Format model name for display
function formatModelDisplayName(name) {
  if (!name) return '';
  if (name === 'auto') return 'Auto';
  if (name === 'qwen3:8b') return 'Qwen3 8B';
  if (name === 'qwen3-vl:4b') return 'Qwen3-VL 4B';
  const [base, tag] = name.split(':');
  const formattedBase = base.replace(/^./, (c) => c.toUpperCase());
  if (tag) return `${formattedBase} ${tag.toUpperCase()}`;
  return formattedBase;
}

// Convert file to base64
function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const base64 = reader.result.split(',')[1];
      resolve(base64);
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

// Determine conversation group based on creation time
function getConversationGroup(createdAt) {
  if (!createdAt) return 'Today';
  const now = new Date();
  const created = new Date(createdAt);
  const diffMs = now - created;
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  if (diffDays < 1) return 'Today';
  if (diffDays < 2) return 'Yesterday';
  if (diffDays < 8) return 'Previous 7 Days';
  return 'Older';
}

// ── Main Component ─────────────────────────────────────────────────
export default function ChatPage({ theme, onToggleTheme }) {
  const navigate = useNavigate();
  const isMobile = useIsMobile();
  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState(null);
  const [activeModel, setActiveModel] = useState({ id: 'auto', name: 'Auto', description: 'Automatically choose the best model' });
  const [models, setModels] = useState([
    { id: 'auto', name: 'Auto', description: 'Automatically choose the best model', available: true },
  ]);
  const [messages, setMessages] = useState([]);
  const [isOnline, setIsOnline] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(() => !isMobile);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [isTyping, setIsTyping] = useState(false);
  const [welcomeKey, setWelcomeKey] = useState(0);
  const [editingMsg, setEditingMsg] = useState(null);
  const [showScrollBtn, setShowScrollBtn] = useState(false);
  const scrollRef = useRef(null);
  const abortRef = useRef(null);
  const location = useLocation();
  const isNearBottomRef = useRef(true);
  const scrollTickingRef = useRef(false);
  const chatInputRef = useRef(null);

  // Close mobile overlay on any route change
  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  // Close desktop sidebar on mobile when switching to mobile
  useEffect(() => {
    if (isMobile) {
      setSidebarOpen(false);
    }
  }, [isMobile]);

  // Load conversations from backend (with offline cache fallback)
  useEffect(() => {
    let mounted = true;
    async function loadConvs() {
      try {
        const data = await listConversations();
        if (!mounted) return;
        const convs = (data.conversations || []).map((c) => ({
          ...c,
          group: getConversationGroup(c.updated_at || c.created_at),
        }));
        setConversations(convs);
        // Cache for offline
        cacheConversations(convs);
      } catch {
        // Offline fallback: load from IndexedDB
        const cached = await getCachedConversations();
        if (mounted && cached.length > 0) {
          setConversations(cached.map((c) => ({
            ...c,
            group: getConversationGroup(c.updated_at || c.created_at),
          })));
        }
      }
    }
    loadConvs();
    return () => { mounted = false; };
  }, []);

  // Refresh conversation groups every minute
  useEffect(() => {
    const interval = setInterval(() => {
      setConversations((prev) =>
        prev.map((c) => ({
          ...c,
          group: getConversationGroup(c.updated_at || c.created_at),
        }))
      );
    }, 60000);
    return () => clearInterval(interval);
  }, []);

  // Check health status
  useEffect(() => {
    let mounted = true;
    async function checkHealth() {
      try {
        const data = await getHealth();
        if (!mounted) return;
        setIsOnline(data.ollama === true);
      } catch {
        if (mounted) setIsOnline(false);
      }
    }
    checkHealth();
    const interval = setInterval(checkHealth, 30000);
    return () => { mounted = false; clearInterval(interval); };
  }, []);

  // Fetch available models from backend
  useEffect(() => {
    let mounted = true;
    async function fetchModels() {
      try {
        const data = await getModels();
        if (!mounted) return;
        const fetched = data.models || [];
        const modelList = [
          { id: 'auto', name: 'Auto', description: 'Automatically choose the best model', available: true },
          ...fetched.map((m) => ({
            id: m.name,
            name: formatModelDisplayName(m.name),
            description: m.description || `${m.provider} model`,
            available: m.available,
            type: m.type,
          })),
        ];
        setModels(modelList);
      } catch {
        // Keep default models list
      }
    }
    fetchModels();
    return () => { mounted = false; };
  }, []);

  // Smart auto-scroll: only scroll if user is near bottom
  useEffect(() => {
    if (scrollRef.current && isNearBottomRef.current) {
      requestAnimationFrame(() => {
        if (scrollRef.current && isNearBottomRef.current) {
          scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
        }
      });
    }
  }, [messages, isTyping]);

  // Track scroll position with throttling
  const handleScroll = useCallback(() => {
    if (scrollTickingRef.current) return;
    scrollTickingRef.current = true;
    requestAnimationFrame(() => {
      if (!scrollRef.current) {
        scrollTickingRef.current = false;
        return;
      }
      const { scrollTop, scrollHeight, clientHeight } = scrollRef.current;
      const distanceFromBottom = scrollHeight - scrollTop - clientHeight;
      isNearBottomRef.current = distanceFromBottom < 150;
      setShowScrollBtn(distanceFromBottom > 150);
      scrollTickingRef.current = false;
    });
  }, []);

  // Jump to latest with smooth scroll
  const scrollToLatest = useCallback(() => {
    if (!scrollRef.current) return;
    isNearBottomRef.current = true;
    setShowScrollBtn(false);
    scrollRef.current.scrollTo({
      top: scrollRef.current.scrollHeight,
      behavior: 'smooth',
    });
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (abortRef.current) {
        abortRef.current.abort();
        abortRef.current = null;
      }
    };
  }, []);

  const handleNewChat = useCallback(() => {
    setActiveConvId(null);
    setMessages([]);
    setIsTyping(false);
    setEditingMsg(null);
    setWelcomeKey((k) => k + 1);
    setShowScrollBtn(false);
    isNearBottomRef.current = true;
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    // Focus the chat input after clearing
    setTimeout(() => {
      const textarea = document.querySelector('.composer-input');
      if (textarea) textarea.focus();
    }, 100);
  }, []);

  const handleSelectConv = useCallback(async (id) => {
    setActiveConvId(id);
    setIsTyping(false);
    setEditingMsg(null);
    setShowScrollBtn(false);
    isNearBottomRef.current = true;

    // Try loading from backend
    try {
      const data = await getConversation(id);
      const msgs = (data.messages || []).map((m) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        used_model: m.model || null,
        timestamp: formatDisplayTime(m.created_at),
        attachments: [],
      }));
      setMessages(msgs);
      cacheMessages(id, msgs);
    } catch {
      const cached = await getCachedMessages(id);
      setMessages(cached);
    }
    // Scroll to bottom after loading
    requestAnimationFrame(() => {
      if (scrollRef.current) {
        scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
      }
    });
  }, []);

  const handleDeleteConv = useCallback(async (id) => {
    try {
      await deleteConversation(id);
    } catch {
      // Delete locally even if backend fails
    }

    setConversations((prev) => prev.filter((c) => c.id !== id));
    removeCachedMessages(id);

    if (activeConvId === id) {
      setActiveConvId(null);
      setMessages([]);
    }
  }, [activeConvId]);

  const handleRenameConv = useCallback(async (id, newTitle) => {
    // Optimistic update
    setConversations((prev) =>
      prev.map((c) => c.id === id ? { ...c, title: newTitle } : c)
    );

    try {
      await updateConversation(id, newTitle);
    } catch {
      // Revert on failure
      setConversations((prev) =>
        prev.map((c) => c.id === id ? { ...c, title: newTitle } : c)
      );
    }
  }, []);

  const handleClearAll = useCallback(async () => {
    // Delete all conversations from backend
    for (const c of conversations) {
      try {
        await deleteConversation(c.id);
      } catch { /* continue */ }
    }
    setConversations([]);
    setActiveConvId(null);
    setMessages([]);
    clearAllCache();
  }, [conversations]);

  /**
   * Core send function — processes text + attachments and streams a response.
   */
  const sendMessage = useCallback(
    async (text, attachments = [], convId, existingMessages) => {
      const trimmed = text.trim();
      if (!trimmed && attachments.length === 0) return;

      const currentConvId = convId || activeConvId;
      const now = new Date().toISOString();

      // Build the user message content
      const userContent = trimmed || (attachments.some(a => a.type?.startsWith('image/'))
        ? 'Describe this image.'
        : 'Analyze this document.');

      const userMsg = {
        id: `msg-${Date.now()}`,
        role: 'user',
        content: userContent,
        timestamp: formatTime(),
        attachments: attachments.map(a => ({
          name: a.name,
          type: a.type,
          size: a.size,
          imagePreview: a.imagePreview || null,
        })),
      };

      // Create conversation locally if new (before backend creates it)
      let localConvId = currentConvId;
      let isNewConv = false;
      if (!localConvId) {
        localConvId = `temp-${Date.now()}`;
        isNewConv = true;
        const newConv = {
          id: localConvId,
          title: generateTitle(userContent),
          group: 'Today',
          created_at: now,
          updated_at: now,
          _isPending: true, // mark as pending backend creation
        };
        setConversations((prev) => [newConv, ...prev]);
        setActiveConvId(localConvId);
      }

      // Build attachment data for API
      const apiAttachments = [];
      for (const att of attachments) {
        if (att.type?.startsWith('image/') && att.file) {
          const imageBase64 = await fileToBase64(att.file);
          apiAttachments.push({
            filename: att.name,
            content_type: att.type,
            image_base64: imageBase64,
          });
        } else if (att.type === 'application/pdf' && att.file) {
          const pdfBase64 = await fileToBase64(att.file);
          apiAttachments.push({
            filename: att.name,
            content_type: att.type,
            pdf_base64: pdfBase64,
          });
        }
      }

      // Load existing messages and add the new user message
      const currentMessages = existingMessages || messages;
      const allMessages = [...currentMessages, userMsg];
      const apiMessages = allMessages.map((m) => ({
        role: m.role,
        content: m.content,
      }));

      // Create a single assistant placeholder (NO duplicates)
      const aiMsgId = `msg-${Date.now()}-ai`;
      const aiMsg = {
        id: aiMsgId,
        role: 'assistant',
        content: '',
        timestamp: formatTime(),
        thinking: true,
        used_model: activeModel.id === 'auto' ? null : activeModel.id,
      };

      const updatedMessages = [...allMessages, aiMsg];
      setMessages(updatedMessages);

      // Cache messages locally
      cacheMessages(localConvId, updatedMessages);

      setIsTyping(true);

      // Determine model to send to backend
      const modelId = activeModel.id;

      // The conversation_id to send to backend
      const backendConvId = (isNewConv || localConvId.startsWith('temp-')) ? null : localConvId;

      // Stream from backend
      try {
        const abortController = new AbortController();
        abortRef.current = abortController;

        let content = '';
        let gotContent = false;
        let resolvedModel = null;
        let serverConvId = null;

        for await (const chunk of streamChat({
          model: modelId,
          messages: apiMessages,
          conversationId: backendConvId,
          attachments: apiAttachments,
        })) {
          if (abortController.signal.aborted) break;

          if (chunk.model && !resolvedModel) {
            resolvedModel = chunk.model;
          }

          if (chunk.conversation_id && !serverConvId) {
            serverConvId = chunk.conversation_id;
          }

          if (chunk.content) {
            if (!gotContent) {
              gotContent = true;
              setIsTyping(false);
            }
            content += chunk.content;
          }

          setMessages((prev) => {
            const updated = prev.map((m) =>
              m.id === aiMsgId
                ? {
                    ...m,
                    content,
                    thinking: !gotContent,
                    used_model: resolvedModel || m.used_model,
                  }
                : m
            );
            cacheMessages(serverConvId || localConvId, updated);
            return updated;
          });
        }

        // Mark as done
        setMessages((prev) => {
          const updated = prev.map((m) =>
            m.id === aiMsgId
              ? { ...m, thinking: false, used_model: resolvedModel || m.used_model }
              : m
          );
          cacheMessages(serverConvId || localConvId, updated);
          return updated;
        });

        // If this was a new conversation, update the conversation list with the server-assigned ID
        if (serverConvId && isNewConv) {
          setActiveConvId(serverConvId);
          setConversations((prev) =>
            prev.map((c) =>
              c.id === localConvId
                ? { ...c, id: serverConvId, _isPending: false }
                : c
            )
          );
          // Cache messages under the server ID
          setMessages((prev) => {
            cacheMessages(serverConvId, prev);
            return prev;
          });
          // Remove old temp cache
          removeCachedMessages(localConvId);
        }
      } catch (err) {
        console.error('Chat error:', err);
        const errorMsg = err.message || 'Failed to get response from Ollama.';

        let userError = errorMsg;
        if (errorMsg.includes('qwen3-vl') || errorMsg.includes('vision')) {
          userError = 'The selected local model is not installed. Please install it with: ollama pull qwen3-vl:4b';
        } else if (errorMsg.includes('ECONNREFUSED') || errorMsg.includes('fetch') || errorMsg.includes('ConnectError')) {
          userError = 'Local AI service is not running. Please start Ollama.';
        } else if (errorMsg.includes('not found') && errorMsg.includes('model')) {
          userError = 'The selected local model is not installed. Check available models in Settings.';
        }

        setMessages((prev) => {
          const updated = prev.map((m) =>
            m.id === aiMsgId
              ? {
                  ...m,
                  content: `**Error:** ${userError}`,
                  thinking: false,
                  error: true,
                }
              : m
          );
          cacheMessages(localConvId, updated);
          return updated;
        });
      } finally {
        setIsTyping(false);
        abortRef.current = null;
      }
    },
    [activeConvId, activeModel, messages]
  );

  const handleSend = useCallback(
    (text, attachments = []) => {
      sendMessage(text, attachments);
    },
    [sendMessage]
  );

  const handleSuggestionClick = useCallback(
    (prompt) => handleSend(prompt),
    [handleSend]
  );

  const handleEditMessage = useCallback((msg) => {
    setEditingMsg(msg);
  }, []);

  const handleEditSubmit = useCallback((newText) => {
    if (!editingMsg || !activeConvId) return;

    const trimmed = newText.trim();
    if (!trimmed) {
      setEditingMsg(null);
      return;
    }

    const msgIndex = messages.findIndex((m) => m.id === editingMsg.id);
    if (msgIndex === -1) {
      setEditingMsg(null);
      return;
    }

    const updatedMessages = messages.map((m, i) =>
      i === msgIndex ? { ...m, content: trimmed, timestamp: formatTime() } : m
    );
    const messagesToKeep = updatedMessages.slice(0, msgIndex + 1);

    setMessages(messagesToKeep);
    cacheMessages(activeConvId, messagesToKeep);
    setEditingMsg(null);

    sendMessage(trimmed, [], activeConvId, messagesToKeep);
  }, [editingMsg, activeConvId, sendMessage, messages]);

  const handleCopy = useCallback((text) => {
    navigator.clipboard?.writeText(text);
  }, []);

  const handleRegenerate = useCallback(() => {
    if (!activeConvId || messages.length < 2) return;

    const lastMsg = messages[messages.length - 1];
    if (lastMsg.role !== 'assistant') return;

    const newMessages = messages.slice(0, -1);
    setMessages(newMessages);
    cacheMessages(activeConvId, newMessages);

    const lastUserMsg = [...newMessages].reverse().find((m) => m.role === 'user');
    if (lastUserMsg) {
      setTimeout(() => {
        const convId = activeConvId;
        const apiMessages = newMessages.map((m) => ({
          role: m.role,
          content: m.content,
        }));

        const aiMsgId = `msg-${Date.now()}-ai`;
        const aiMsg = {
          id: aiMsgId,
          role: 'assistant',
          content: '',
          timestamp: formatTime(),
          thinking: true,
          used_model: null,
        };

        const updatedMessages = [...newMessages, aiMsg];
        setMessages(updatedMessages);
        cacheMessages(convId, updatedMessages);
        setIsTyping(true);

        const modelId = activeModel.id;

        (async () => {
          try {
            const abortController = new AbortController();
            abortRef.current = abortController;

            let content = '';
            let gotContent = false;
            let resolvedModel = null;

            for await (const chunk of streamChat({
              model: modelId,
              messages: apiMessages,
              conversationId: convId,
              attachments: [],
            })) {
              if (abortController.signal.aborted) break;

              if (chunk.model && !resolvedModel) {
                resolvedModel = chunk.model;
              }

              if (chunk.content) {
                if (!gotContent) {
                  gotContent = true;
                  setIsTyping(false);
                }
                content += chunk.content;
              }

              setMessages((prev) => {
                const updated = prev.map((m) =>
                  m.id === aiMsgId
                    ? {
                        ...m,
                        content,
                        thinking: !gotContent,
                        used_model: resolvedModel || m.used_model,
                      }
                    : m
                );
                cacheMessages(convId, updated);
                return updated;
              });
            }

            setMessages((prev) => {
              const updated = prev.map((m) =>
                m.id === aiMsgId
                  ? { ...m, thinking: false, used_model: resolvedModel || m.used_model }
                  : m
              );
              cacheMessages(convId, updated);
              return updated;
            });
          } catch (err) {
            console.error('Chat error:', err);
            const errorMsg = err.message || 'Failed to get response from Ollama.';

            setMessages((prev) => {
              const updated = prev.map((m) =>
                m.id === aiMsgId
                  ? {
                      ...m,
                      content: `**Error:** ${errorMsg}\n\nMake sure Ollama is running and the model is installed.`,
                      thinking: false,
                      error: true,
                    }
                  : m
              );
              cacheMessages(convId, updated);
              return updated;
            });
          } finally {
            setIsTyping(false);
            abortRef.current = null;
          }
        })();
      }, 100);
    }
  }, [activeConvId, messages, activeModel]);

  const handleStopGeneration = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
      setIsTyping(false);
    }
  }, []);

  const handleToggleSidebar = useCallback(() => {
    setSidebarOpen((prev) => !prev);
  }, []);

  const handleExportConv = useCallback(async (convId, format = 'json') => {
    try {
      const api = await import('../services/backupApi.js');
      if (format === 'pdf') {
        await api.exportConversationPDF(convId);
      } else if (format === 'docx') {
        await api.exportConversationDOCX(convId);
      } else {
        await api.exportConversationJSON(convId);
      }
    } catch (err) {
      console.error('Export failed:', err);
    }
  }, []);

  const navProps = {
    conversations,
    activeConvId,
    onSelectConv: handleSelectConv,
    onNewChat: handleNewChat,
    onDeleteConv: handleDeleteConv,
    onRenameConv: handleRenameConv,
    onClearAll: handleClearAll,
    onExportConv: handleExportConv,
    onNavigate: (path) => navigate(path),
  };

  return (
    <div className="app-shell">
      <Sidebar {...navProps} className={!sidebarOpen && !isMobile ? 'closed' : ''} />

      <div
        className={`mobile-overlay ${mobileOpen ? 'visible' : ''}`}
        onClick={() => setMobileOpen(false)}
      />

      <div className={`mobile-sidebar ${mobileOpen ? 'open' : ''}`}>
        <Sidebar {...navProps} isMobile onCloseMobile={() => setMobileOpen(false)} />
      </div>

      <div className="main-stage">
        <Header
          isOnline={isOnline}
          onToggleOnline={() => setIsOnline(!isOnline)}
          onOpenSettings={() => navigate('/settings')}
          onToggleSidebar={handleToggleSidebar}
          sidebarOpen={sidebarOpen}
          onOpenMobileMenu={() => setMobileOpen(true)}
          theme={theme}
          onToggleTheme={onToggleTheme}
        />

        <div className="chat-area">
          <div className="chat-scroll" ref={scrollRef} onScroll={handleScroll}>
            {messages.length === 0 ? (
              <WelcomeScreen onSuggestionClick={handleSuggestionClick} animationKey={welcomeKey} />
            ) : (
              <MessageThread
                messages={messages}
                onCopy={handleCopy}
                onEdit={handleEditMessage}
                onRegenerate={handleRegenerate}
                isTyping={isTyping}
                onStop={handleStopGeneration}
              />
            )}
            <ScrollToLatest isVisible={showScrollBtn} onClick={scrollToLatest} />
          </div>

          <ChatComposer
            onSend={editingMsg ? handleEditSubmit : handleSend}
            onStop={handleStopGeneration}
            disabled={isTyping && !editingMsg}
            models={models}
            activeModel={activeModel}
            onSelectModel={setActiveModel}
            editingMessage={editingMsg}
            onCancelEdit={() => setEditingMsg(null)}
            hasImageAttachment={messages.some(m => m.role === 'user' && m.attachments?.some(a => a.type?.startsWith('image/')))}
            chatInputRef={chatInputRef}
          />
        </div>
      </div>
    </div>
  );
}
