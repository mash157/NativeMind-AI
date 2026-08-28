import { Menu, Moon, Sun, Settings, PanelLeftClose, PanelLeftOpen } from 'lucide-react';

export default function Header({
  isOnline,
  onToggleOnline,
  onOpenSettings,
  onToggleSidebar,
  sidebarOpen,
  onOpenMobileMenu,
  theme,
  onToggleTheme,
}) {
  return (
    <header className="header">
      <div className="header-left">
        {/* Desktop sidebar toggle */}
        <button
          className="sidebar-toggle-btn icon-button"
          onClick={onToggleSidebar}
          aria-label={sidebarOpen ? 'Close sidebar' : 'Open sidebar'}
          aria-expanded={sidebarOpen}
          title={sidebarOpen ? 'Close sidebar' : 'Open sidebar'}
        >
          {sidebarOpen ? <PanelLeftClose size={20} /> : <PanelLeftOpen size={20} />}
        </button>

        {/* Mobile sidebar toggle (opens drawer) */}
        <button
          className="mobile-menu-btn icon-button"
          onClick={onOpenMobileMenu}
          aria-label="Open menu"
        >
          <Menu size={20} />
        </button>
      </div>

      <div className="header-right">
        {/* Local AI Status */}
        <button
          className="connection-status"
          onClick={onToggleOnline}
          title={isOnline ? 'Local AI is running (Ollama connected)' : 'Local AI is not running (Ollama not connected)'}
          aria-label={isOnline ? 'Local AI Ready' : 'Local AI Offline'}
        >
          <span className={`status-dot ${isOnline ? 'online' : 'offline'}`} />
          <span className="status-label">{isOnline ? 'Local AI' : 'AI Offline'}</span>
        </button>

        {/* Theme Toggle */}
        <button
          className="icon-button"
          onClick={onToggleTheme}
          title="Toggle theme"
          aria-label="Toggle theme"
        >
          {theme === 'light' ? <Moon size={17} /> : <Sun size={17} />}
        </button>

        {/* Settings */}
        <button
          className="icon-button"
          onClick={onOpenSettings}
          title="Settings"
          aria-label="Settings"
        >
          <Settings size={18} />
        </button>
      </div>
    </header>
  );
}
