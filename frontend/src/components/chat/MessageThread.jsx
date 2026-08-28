import { useState } from 'react';
import { Copy, RotateCcw, Pencil, Check, Image, FileText } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import Logo from '../common/Logo.jsx';
import GenerationIndicator from './GenerationIndicator.jsx';

function ThinkingIndicator() {
  return (
    <div className="thinking-indicator">
      <span className="thinking-text">Thinking</span>
      <span className="thinking-dots">
        <span className="thinking-dot" />
        <span className="thinking-dot" />
        <span className="thinking-dot" />
      </span>
    </div>
  );
}

function CodeBlock({ language, children }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard?.writeText(children);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="code-block">
      {language && <div className="code-block-header"><span className="code-lang">{language}</span></div>}
      <div className="code-block-body">
        <pre><code>{children}</code></pre>
        <button className="code-copy-btn" onClick={handleCopy} title="Copy code" aria-label="Copy code">
          {copied ? <Check size={13} /> : <Copy size={13} />}
        </button>
      </div>
    </div>
  );
}

/**
 * Parse inline markdown: bold, italic, inline code, links.
 */
function parseInline(text) {
  if (!text) return text;

  const parts = [];
  const regex = /(\*\*[^*]+\*\*|\*[^*]+|`[^`]+`|\[[^\]]+\]\([^)]+\))/g;
  let lastIndex = 0;
  let match;
  let keyIdx = 0;

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index));
    }

    const segment = match[0];
    if (segment.startsWith('**') && segment.endsWith('**')) {
      parts.push(<strong key={`b-${keyIdx++}`}>{segment.slice(2, -2)}</strong>);
    } else if (segment.startsWith('*') && segment.endsWith('*')) {
      parts.push(<em key={`i-${keyIdx++}`}>{segment.slice(1, -1)}</em>);
    } else if (segment.startsWith('`') && segment.endsWith('`')) {
      parts.push(<code key={`c-${keyIdx++}`}>{segment.slice(1, -1)}</code>);
    } else if (segment.startsWith('[')) {
      const linkMatch = segment.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
      if (linkMatch) {
        parts.push(
          <a key={`a-${keyIdx++}`} href={linkMatch[2]} target="_blank" rel="noopener noreferrer" className="message-link">
            {linkMatch[1]}
          </a>
        );
      } else {
        parts.push(segment);
      }
    } else {
      parts.push(segment);
    }

    lastIndex = match.index + segment.length;
  }

  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex));
  }

  return parts.length > 0 ? parts : text;
}

/**
 * Parse a simple markdown table from lines.
 */
function parseTable(lines) {
  if (lines.length < 2) return null;

  const parseRow = (line) =>
    line.split('|').map((c) => c.trim()).filter(Boolean);

  const headers = parseRow(lines[0]);
  const rows = lines.slice(2).map(parseRow);

  return (
    <table>
      <thead>
        <tr>
          {headers.map((h, i) => (
            <th key={i}>{parseInline(h)}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row, ri) => (
          <tr key={ri}>
            {row.map((cell, ci) => (
              <td key={ci}>{parseInline(cell)}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function formatMessageContent(content) {
  if (!content) return null;

  const parts = [];
  const lines = content.split('\n');
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    // Code block
    if (line.trim().startsWith('```')) {
      const lang = line.trim().replace(/^```/, '').trim();
      const codeLines = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i]);
        i++;
      }
      parts.push(
        <CodeBlock key={`code-${i}`} language={lang}>
          {codeLines.join('\n')}
        </CodeBlock>
      );
      i++;
      continue;
    }

    // Table detection
    if (line.trim().startsWith('|') && line.trim().endsWith('|')) {
      const tableLines = [];
      while (i < lines.length && lines[i].trim().startsWith('|') && lines[i].trim().endsWith('|')) {
        tableLines.push(lines[i]);
        i++;
      }
      const table = parseTable(tableLines);
      if (table) {
        parts.push(table);
      }
      continue;
    }

    // Heading
    const headingMatch = line.match(/^(#{1,6})\s+(.+)$/);
    if (headingMatch) {
      const level = headingMatch[1].length;
      const Tag = `h${level}`;
      parts.push(
        <Tag key={`h-${i}`} className={`message-heading message-heading-${level}`}>
          {parseInline(headingMatch[2])}
        </Tag>
      );
      i++;
      continue;
    }

    // Horizontal rule
    if (/^(-{3,}|\*{3,}|_{3,})\s*$/.test(line.trim())) {
      parts.push(<hr key={`hr-${i}`} className="message-hr" />);
      i++;
      continue;
    }

    // Blockquote
    if (line.trim().startsWith('>')) {
      const quoteLines = [];
      while (i < lines.length && lines[i].trim().startsWith('>')) {
        quoteLines.push(lines[i].trim().replace(/^>\s?/, ''));
        i++;
      }
      parts.push(
        <blockquote key={`bq-${i}`} className="message-blockquote">
          {quoteLines.map((ql, j) => (
            <p key={j}>{parseInline(ql)}</p>
          ))}
        </blockquote>
      );
      continue;
    }

    // Unordered list
    if (/^[\s]*[-*+]\s/.test(line)) {
      const listItems = [];
      while (i < lines.length && /^[\s]*[-*+]\s/.test(lines[i])) {
        listItems.push(lines[i].replace(/^[\s]*[-*+]\s/, ''));
        i++;
      }
      parts.push(
        <ul key={`ul-${i}`} className="message-list">
          {listItems.map((item, j) => <li key={j}>{parseInline(item)}</li>)}
        </ul>
      );
      continue;
    }

    // Ordered list
    if (/^\d+\.\s/.test(line.trim())) {
      const listItems = [];
      while (i < lines.length && /^\d+\.\s/.test(lines[i].trim())) {
        listItems.push(lines[i].trim().replace(/^\d+\.\s/, ''));
        i++;
      }
      parts.push(
        <ol key={`ol-${i}`} className="message-list message-list-ordered">
          {listItems.map((item, j) => <li key={j}>{parseInline(item)}</li>)}
        </ol>
      );
      continue;
    }

    // Empty line
    if (line.trim() === '') {
      i++;
      continue;
    }

    // Regular paragraph with inline formatting
    parts.push(<p key={`p-${i}`}>{parseInline(line)}</p>);
    i++;
  }

  return parts;
}

function CopyButton({ text }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard?.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <button
      className={`msg-action-btn ${copied ? 'copied' : ''}`}
      onClick={handleCopy}
      title={copied ? 'Copied!' : 'Copy'}
      aria-label={copied ? 'Copied' : 'Copy message'}
    >
      {copied ? <Check size={14} /> : <Copy size={14} />}
      {copied && <span className="msg-action-label">Copied</span>}
    </button>
  );
}

/**
 * Format model name for display in the message header.
 */
function formatModelLabel(modelName) {
  if (!modelName) return '';
  if (modelName === 'qwen3:8b') return 'Qwen3 8B';
  if (modelName === 'qwen3-vl:4b') return 'Qwen3-VL 4B';
  return modelName;
}

/**
 * MessageThread renders the list of messages.
 *
 * The assistant message is a SINGLE persistent element.
 * During generation, it shows "Thinking..." → then transitions to streaming content.
 * There is NO duplicate assistant message.
 */
export default function MessageThread({ messages, onCopy, onEdit, onRegenerate, isTyping, onStop }) {
  return (
    <div className="message-thread">
      <AnimatePresence mode="popLayout">
        {messages.map((msg) => {
          const isUser = msg.role === 'user';
          const isAssistant = msg.role === 'assistant';

          return (
            <motion.div
              key={msg.id}
              className={`message ${isUser ? 'user-message' : 'ai-message'} ${msg.error ? 'message-error' : ''}`}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
            >
              <div className="message-avatar-wrap">
                <div className={`message-avatar ${isUser ? 'user-avatar' : 'ai-avatar'}`}>
                  {isUser ? 'U' : <Logo size={18} />}
                </div>
              </div>
              <div className="message-body">
                <div className="message-header">
                  <span className="message-header-name">
                    {isUser ? 'You' : 'NativeMind'}
                  </span>
                  {isAssistant && msg.used_model && !msg.thinking && (
                    <span className="message-model-badge">
                      {formatModelLabel(msg.used_model)}
                    </span>
                  )}
                  <span className="message-header-time">{msg.timestamp}</span>
                </div>

                {/* Show attachments on user messages */}
                {isUser && msg.attachments && msg.attachments.length > 0 && (
                  <div className="message-attachments">
                    {msg.attachments.map((att, i) => (
                      <div key={i} className="message-attachment-item">
                        {att.type?.startsWith('image/') && att.imagePreview ? (
                          <div className="message-image-preview">
                            <img
                              src={att.imagePreview}
                              alt={att.name}
                              className="message-image-preview-img"
                            />
                          </div>
                        ) : (
                          <span className="message-attachment-badge">
                            {att.type?.startsWith('image/') ? <Image size={12} /> : <FileText size={12} />}
                            {att.name}
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                <div className="message-content">
                  {isAssistant && msg.thinking && !msg.content ? (
                    <div className="generation-dots" aria-label="Generating response">
                      <span className="gen-dot" />
                      <span className="gen-dot" />
                      <span className="gen-dot" />
                    </div>
                  ) : (
                    formatMessageContent(msg.content)
                  )}
                </div>
                {/* User message actions */}
                {isUser && (
                  <div className="message-actions message-actions-user">
                    <CopyButton text={msg.content} />
                    {onEdit && (
                      <button
                        className="msg-action-btn"
                        onClick={() => onEdit(msg)}
                        title="Edit"
                        aria-label="Edit message"
                      >
                        <Pencil size={14} />
                      </button>
                    )}
                  </div>
                )}
                {/* Assistant message actions */}
                {isAssistant && !msg.thinking && msg.content && (
                  <div className="message-actions message-actions-assistant">
                    <CopyButton text={msg.content} />
                    {onRegenerate && (
                      <button
                        className="msg-action-btn"
                        onClick={() => onRegenerate(msg.id)}
                        title="Regenerate"
                        aria-label="Regenerate response"
                      >
                        <RotateCcw size={14} />
                      </button>
                    )}
                  </div>
                )}
              </div>
            </motion.div>
          );
        })}
      </AnimatePresence>
    </div>
  );
}
