import { useState, useEffect } from 'react';
import { BookOpen, Code2, FileText, GraduationCap, ArrowRight } from 'lucide-react';
import Logo from '../common/Logo.jsx';

const HEADING = 'How can I help you today?';
const SUPPORTING = 'Ask questions, explore ideas, analyze documents, or build something new.';

const SUGGESTIONS = [
  {
    icon: BookOpen,
    title: 'Explain a concept',
    desc: 'Learn something new',
    prompt: 'Explain a complex concept in simple terms',
  },
  {
    icon: Code2,
    title: 'Help me code',
    desc: 'Build & debug',
    prompt: 'Help me write or debug code',
  },
  {
    icon: FileText,
    title: 'Analyze a document',
    desc: 'Extract insights',
    prompt: 'Help me analyze and summarize a document',
  },
  {
    icon: GraduationCap,
    title: 'Help me study',
    desc: 'Review & practice',
    prompt: 'Help me study and review material',
  },
];

export default function WelcomeScreen({ onSuggestionClick }) {
  return (
    <div className="welcome">
      {/* Brand mark */}
      <div className="welcome-logo">
        <Logo size={48} />
      </div>

      <h1 className="welcome-title-visible" aria-label={HEADING}>
        {HEADING}
      </h1>

      <p className="welcome-sub visible" aria-label={SUPPORTING}>
        {SUPPORTING}
      </p>

      {/* Suggestion cards */}
      <div className="suggestion-grid">
        {SUGGESTIONS.map((s) => (
          <button
            key={s.title}
            className="suggestion-card visible"
            onClick={() => onSuggestionClick(s.prompt)}
            style={{ opacity: 1, transform: 'translateY(0)' }}
          >
            <div className="suggestion-card-icon">
              <s.icon size={16} />
            </div>
            <div className="suggestion-card-text">
              <span className="suggestion-card-title">{s.title}</span>
              <span className="suggestion-card-desc">{s.desc}</span>
            </div>
            <ArrowRight size={14} className="suggestion-card-arrow" />
          </button>
        ))}
      </div>

      <div className="welcome-footer visible">
        <span className="welcome-footer-line" />
        <span className="welcome-footer-brand">NativeMind</span>
        <span className="welcome-footer-line" />
      </div>
    </div>
  );
}
