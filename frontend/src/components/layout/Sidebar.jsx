import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext.jsx';
import Logo from '../common/Logo.jsx';
import { PanelLeftClose, Plus, Search, Settings, User, Trash2, Trash, Pencil, LogOut, Download, ChevronDown, FileText, File, FileCode, X } from 'lucide-react';

const GROUP_ORDER = ['Today', 'Yesterday', 'Previous 7 Days', 'Older'];

export default function Sidebar({
  conversations,
  onExportConv,
  activeConvId,
  onSelectConv,
  onNewChat,
  onDeleteConv,
  onRenameConv,
  onClearAll,
  isMobile,
  onCloseMobile,
  className = '',
}) {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [search, setSearch] = useState('');
  const [showConfirmClear, setShowConfirmClear] = useState(false);
  const [renamingId, setRenamingId] = useState(null);
  const [renameValue, setRenameValue] = useState('');
  const [exportMenuId, setExportMenuId] = useState(null);
  const searchInputRef = useRef(null);
  const renameInputRef = useRef(null);
  const exportMenuRef = useRef(null);

  useEffect(() => {
    const handleKeyDown = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
      if (e.key === 'Escape') {
        searchInputRef.current?.blur();
        if (renamingId) cancelRename();
        if (exportMenuId) setExportMenuId(null);
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [renamingId, exportMenuId]);

  // Close export menu on outside click
  useEffect(() => {
    if (!exportMenuId) return;
    const handleClickOutside = (e) => {
      if (exportMenuRef.current && !exportMenuRef.current.contains(e.target)) {
        setExportMenuId(null);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [exportMenuId]);

  // Focus rename input when entering rename mode
  useEffect(() => {
    if (renamingId && renameInputRef.current) {
      renameInputRef.current.focus();
      renameInputRef.current.select();
    }
  }, [renamingId]);

  // Search across titles AND message content
  const filtered = conversations.filter((c) => {
    if (!search) return true;
    const q = search.toLowerCase();
    // Search title
    if (c.title?.toLowerCase().includes(q)) return true;
    // Search messages if available
    if (c.messages) {
      return c.messages.some(
        (m) => m.content?.toLowerCase().includes(q)
      );
    }
    return false;
  });

  const grouped = GROUP_ORDER.reduce((acc, group) => {
    acc[group] = filtered.filter((c) => c.group === group);
    return acc;
  }, {});

  const handleSelect = (id) => {
    onSelectConv(id);
    onCloseMobile?.();
  };

  const handleClearAll = () => {
    if (showConfirmClear) {
      onClearAll?.();
      setShowConfirmClear(false);
    } else {
      setShowConfirmClear(true);
      setTimeout(() => setShowConfirmClear(false), 5000);
    }
  };

  const handleBrandClick = () => {
    navigate('/');
    onCloseMobile?.();
  };

  const startRename = (conv) => {
    setRenamingId(conv.id);
    setRenameValue(conv.title || 'New Chat');
  };

  const saveRename = () => {
    if (renamingId && renameValue.trim()) {
      onRenameConv?.(renamingId, renameValue.trim());
    }
    setRenamingId(null);
    setRenameValue('');
  };

  const cancelRename = () => {
    setRenamingId(null);
    setRenameValue('');
  };

  const handleExportFormat = (convId, format) => {
    setExportMenuId(null);
    onExportConv?.(convId, format);
  };

  return (
    <aside className={`sidebar ${className}`} role="navigation" aria-label="Sidebar">
      {/* Brand */}
      <div className="sidebar-header">
        <button className="sidebar-brand" onClick={handleBrandClick} aria-label="Go to home">
          <Logo size={24} />
          <span className="sidebar-brand-name">
            <span className="brand-native">Native</span>
            <span className="brand-mind">Mind</span>
          </span>
        </button>
        {isMobile && (
          <button className="sidebar-collapse-btn" onClick={onCloseMobile} aria-label="Close sidebar">
            <PanelLeftClose size={18} />
          </button>
        )}
      </div>

      {/* New Chat */}
      <button className="new-chat-btn" onClick={() => { onNewChat(); onCloseMobile?.(); }} aria-label="New chat">
        <Plus size={16} />
        New Chat
      </button>

      {/* Search */}
      <div className="sidebar-search">
        <div className="sidebar-search-input">
          <Search size={14} />
          <input
            ref={searchInputRef}
            placeholder="Search conversations..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label="Search conversations"
          />
          {search && (
            <button
              className="sidebar-search-clear"
              onClick={() => { setSearch(''); searchInputRef.current?.focus(); }}
              aria-label="Clear search"
              title="Clear search"
            >
              <X size={12} />
            </button>
          )}
        </div>
      </div>

      {/* Conversations */}
      <div className="sidebar-content">
        {filtered.length === 0 && (
          <div className="sidebar-empty">
            {search ? 'No results found' : 'No conversations yet'}
          </div>
        )}
        {GROUP_ORDER.map((group) => {
          const items = grouped[group];
          if (!items || !items.length) return null;
          return (
            <div key={group} className="conv-group">
              <div className="conv-group-label">{group}</div>
              {items.map((conv) => (
                <div
                  key={conv.id}
                  className={`conv-item ${conv.id === activeConvId ? 'active' : ''}`}
                >
                  {renamingId === conv.id ? (
                    <div style={{ flex: 1, padding: 'var(--space-2)' }}>
                      <input
                        ref={renameInputRef}
                        className="conv-rename-input"
                        value={renameValue}
                        onChange={(e) => setRenameValue(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') saveRename();
                          if (e.key === 'Escape') cancelRename();
                        }}
                        onBlur={saveRename}
                        aria-label="Rename conversation"
                      />
                    </div>
                  ) : (
                    <button
                      className="conv-item-btn"
                      onClick={() => handleSelect(conv.id)}
                    >
                      <span>{conv.title}</span>
                    </button>
                  )}
                  <div className="conv-item-actions">
                    {renamingId !== conv.id && (
                      <button
                        className="conv-action-btn"
                        onClick={(e) => {
                          e.stopPropagation();
                          startRename(conv);
                        }}
                        title="Rename"
                        aria-label={`Rename ${conv.title}`}
                      >
                        <Pencil size={14} />
                      </button>
                    )}
                    {onExportConv && (
                      <div
                        className="export-menu-wrapper"
                        ref={exportMenuId === conv.id ? exportMenuRef : undefined}
                      >
                        <button
                          className="conv-action-btn"
                          onClick={(e) => {
                            e.stopPropagation();
                            setExportMenuId(exportMenuId === conv.id ? null : conv.id);
                          }}
                          title="Export"
                          aria-label={`Export ${conv.title}`}
                          aria-expanded={exportMenuId === conv.id}
                        >
                          <Download size={14} />
                        </button>
                        {exportMenuId === conv.id && (
                          <div className="export-dropdown" role="menu">
                            <button
                              className="export-dropdown-item"
                              onClick={(e) => { e.stopPropagation(); handleExportFormat(conv.id, 'json'); }}
                              role="menuitem"
                            >
                              <FileCode size={14} />
                              <span>Export as JSON</span>
                            </button>
                            <button
                              className="export-dropdown-item"
                              onClick={(e) => { e.stopPropagation(); handleExportFormat(conv.id, 'pdf'); }}
                              role="menuitem"
                            >
                              <FileText size={14} />
                              <span>Export as PDF</span>
                            </button>
                            <button
                              className="export-dropdown-item"
                              onClick={(e) => { e.stopPropagation(); handleExportFormat(conv.id, 'docx'); }}
                              role="menuitem"
                            >
                              <File size={14} />
                              <span>Export as Word</span>
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                    <button
                      className="conv-action-btn"
                      onClick={(e) => {
                        e.stopPropagation();
                        onDeleteConv(conv.id);
                      }}
                      title="Delete"
                      aria-label={`Delete ${conv.title}`}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          );
        })}
      </div>

      {/* Footer */}
      <div className="sidebar-footer">
        <nav className="sidebar-nav">
          <button
            className="sidebar-nav-item"
            onClick={() => { navigate('/settings'); onCloseMobile?.(); }}
            aria-label="Settings"
          >
            <Settings size={16} />
            Settings
          </button>
          <button
            className="sidebar-nav-item danger"
            onClick={() => { logout(); onCloseMobile?.(); }}
            aria-label="Logout"
          >
            <LogOut size={16} />
            Logout
          </button>
          {conversations.length > 0 && (
            <button
              className={`sidebar-nav-item ${showConfirmClear ? 'danger' : ''}`}
              onClick={handleClearAll}
              aria-label="Clear all conversations"
            >
              <Trash size={16} />
              {showConfirmClear ? 'Confirm clear?' : 'Clear all'}
            </button>
          )}
        </nav>
        <button className="sidebar-profile" onClick={() => { navigate('/settings'); onCloseMobile?.(); }}>
          <div className="sidebar-avatar">
            <User size={16} />
          </div>
          <div className="sidebar-profile-info">
            <b>{user?.name || 'User'}</b>
            <small>{user?.email || 'Local AI workspace'}</small>
          </div>
        </button>
      </div>
    </aside>
  );
}
