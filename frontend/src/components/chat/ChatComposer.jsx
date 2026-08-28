import { useState, useRef, useEffect, useCallback } from 'react';
import { Paperclip, Send, Mic, X, Image, FileText, ChevronDown, Check, Sparkles, Square, Upload, AlertCircle } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

const MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024; // 20MB — matches backend

const ALLOWED_TYPES = {
  'image/png': { kind: 'image', label: 'PNG' },
  'image/jpeg': { kind: 'image', label: 'JPG' },
  'image/webp': { kind: 'image', label: 'WEBP' },
  'image/gif': { kind: 'image', label: 'GIF' },
  'application/pdf': { kind: 'pdf', label: 'PDF' },
};

function formatFileSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function getFileTypeInfo(type) {
  return ALLOWED_TYPES[type] || null;
}

export default function ChatComposer({
  onSend,
  onStop,
  disabled = false,
  models = [],
  activeModel,
  onSelectModel,
  editingMessage,
  onCancelEdit,
  hasImageAttachment = false,
  chatInputRef,
}) {
  const [input, setInput] = useState('');
  const [localAttachments, setLocalAttachments] = useState([]);
  const [modelOpen, setModelOpen] = useState(false);
  const [imagePreviews, setImagePreviews] = useState({});
  const [isDragging, setIsDragging] = useState(false);
  const [fileError, setFileError] = useState(null);
  const textareaRef = useRef(null);
  const fileInputRef = useRef(null);
  const modelDropdownRef = useRef(null);
  const dragCounterRef = useRef(0);
  const composerRef = useRef(null);

  const hasContent = input.trim().length > 0 || localAttachments.length > 0;
  const hasPdfAttachment = localAttachments.some(a => a.type === 'application/pdf');
  const hasImageInComposer = localAttachments.some(a => a.type?.startsWith('image/'));

  // Clear file error after 4 seconds
  useEffect(() => {
    if (fileError) {
      const timer = setTimeout(() => setFileError(null), 4000);
      return () => clearTimeout(timer);
    }
  }, [fileError]);

  // Load editing message content into the textarea
  useEffect(() => {
    if (editingMessage) {
      setInput(editingMessage.content || '');
      setTimeout(() => {
        if (textareaRef.current) {
          textareaRef.current.focus();
          textareaRef.current.setSelectionRange(
            textareaRef.current.value.length,
            textareaRef.current.value.length
          );
        }
      }, 100);
    }
  }, [editingMessage]);

  // Auto-resize textarea
  useEffect(() => {
    const textarea = textareaRef.current;
    if (textarea) {
      textarea.style.height = 'auto';
      textarea.style.height = `${Math.min(textarea.scrollHeight, 160)}px`;
    }
  }, [input]);

  // Close model dropdown on outside click
  useEffect(() => {
    const handleClick = (e) => {
      if (modelDropdownRef.current && !modelDropdownRef.current.contains(e.target)) {
        setModelOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClick);
    return () => document.removeEventListener('mousedown', handleClick);
  }, []);

  // Focus textarea on mount and when not disabled
  useEffect(() => {
    if (!disabled && !editingMessage && textareaRef.current) {
      textareaRef.current.focus();
    }
  }, [disabled, editingMessage]);

  // Sync external ref with internal ref
  useEffect(() => {
    if (chatInputRef) {
      chatInputRef.current = textareaRef.current;
    }
  }, [chatInputRef]);

  // Cleanup image previews on unmount
  useEffect(() => {
    return () => {
      Object.values(imagePreviews).forEach(url => URL.revokeObjectURL(url));
    };
  }, []);

  // ── Drag and drop handlers ──────────────────────────────────────
  const handleDragEnter = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
    dragCounterRef.current++;
    if (dragCounterRef.current === 1) {
      setIsDragging(true);
    }
  }, []);

  const handleDragLeave = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
    dragCounterRef.current--;
    if (dragCounterRef.current === 0) {
      setIsDragging(false);
    }
  }, []);

  const handleDragOver = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
  }, []);

  const processFiles = useCallback((files) => {
    const fileList = Array.from(files);
    const rejected = [];

    const validFiles = fileList.filter(f => {
      const info = getFileTypeInfo(f.type);
      if (!info) {
        rejected.push({ name: f.name, reason: 'type' });
        return false;
      }
      if (f.size > MAX_FILE_SIZE_BYTES) {
        rejected.push({ name: f.name, reason: 'size' });
        return false;
      }
      return true;
    });

    if (rejected.length > 0) {
      const typeRejections = rejected.filter(r => r.reason === 'type');
      const sizeRejections = rejected.filter(r => r.reason === 'size');
      let msg = '';
      if (typeRejections.length > 0) {
        msg = `Unsupported file type. Please upload a PDF or supported image (PNG, JPG, WEBP, GIF).`;
      } else if (sizeRejections.length > 0) {
        msg = `File too large. Maximum size is 20 MB.`;
      }
      setFileError(msg);
    }

    const newAttachments = validFiles.map((file) => ({
      name: file.name,
      size: file.size,
      type: file.type,
      file,
    }));

    // Generate image previews
    validFiles.forEach(file => {
      if (file.type.startsWith('image/')) {
        const previewUrl = URL.createObjectURL(file);
        setImagePreviews(prev => ({ ...prev, [file.name]: previewUrl }));
      }
    });

    setLocalAttachments((prev) => [...prev, ...newAttachments]);
  }, []);

  const handleDrop = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
    dragCounterRef.current = 0;
    setIsDragging(false);

    if (disabled && !editingMessage) return;

    const files = e.dataTransfer?.files;
    if (files && files.length > 0) {
      processFiles(files);
    }
  }, [disabled, editingMessage, processFiles]);

  const handleSend = () => {
    if (!hasContent || disabled) return;
    const attachmentsWithPreview = localAttachments.map(att => ({
      ...att,
      imagePreview: att.type?.startsWith('image/') ? imagePreviews[att.name] || null : null,
    }));
    onSend(input.trim(), attachmentsWithPreview);
    setInput('');
    setLocalAttachments([]);
    setImagePreviews({});
    setFileError(null);
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleCancelEdit = () => {
    setInput('');
    setFileError(null);
    onCancelEdit?.();
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      handleSend();
    }
    if (e.key === 'Escape' && editingMessage) {
      handleCancelEdit();
    }
  };

  const handleFileSelect = (e) => {
    const files = e.target.files;
    if (files && files.length > 0) {
      processFiles(files);
    }
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const removeAttachment = (index) => {
    const att = localAttachments[index];
    if (att && imagePreviews[att.name]) {
      URL.revokeObjectURL(imagePreviews[att.name]);
      setImagePreviews(prev => {
        const next = { ...prev };
        delete next[att.name];
        return next;
      });
    }
    setLocalAttachments((prev) => prev.filter((_, i) => i !== index));
  };

  const isAuto = activeModel?.id === 'auto';
  const isVisionModel = activeModel?.id === 'qwen3-vl:4b';
  const showVisionIndicator = isAuto && (hasImageAttachment || hasImageInComposer);

  // ── Placeholder text ────────────────────────────────────────────
  let placeholder = 'Ask NativeMind anything...';
  if (editingMessage) {
    placeholder = 'Edit your message...';
  } else if (disabled) {
    placeholder = 'NativeMind is thinking...';
  } else if (hasPdfAttachment && !hasImageInComposer) {
    placeholder = 'Ask about this document...';
  } else if (hasImageInComposer) {
    placeholder = 'Describe this image...';
  }

  return (
    <div
      className={`composer-wrap ${isDragging ? 'composer-drag-active' : ''}`}
      ref={composerRef}
      onDragEnter={handleDragEnter}
      onDragLeave={handleDragLeave}
      onDragOver={handleDragOver}
      onDrop={handleDrop}
    >
      {/* Edit mode banner */}
      <AnimatePresence>
        {editingMessage && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="composer-edit-banner"
          >
            <span>Editing message</span>
            <button
              onClick={handleCancelEdit}
              className="composer-edit-cancel"
              aria-label="Cancel editing"
            >
              <X size={14} />
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* File error toast */}
      <AnimatePresence>
        {fileError && (
          <motion.div
            className="composer-file-error"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
          >
            <AlertCircle size={14} />
            <span>{fileError}</span>
            <button
              onClick={() => setFileError(null)}
              className="composer-file-error-close"
              aria-label="Dismiss error"
            >
              <X size={12} />
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Drag-and-drop overlay */}
      <AnimatePresence>
        {isDragging && (
          <motion.div
            className="composer-drop-overlay"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
          >
            <Upload size={24} />
            <span>Drop file here</span>
            <span className="composer-drop-hint">PDF or image (PNG, JPG, WEBP, GIF)</span>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="composer">
        {/* Hidden file input */}
        <input
          ref={fileInputRef}
          type="file"
          multiple
          onChange={handleFileSelect}
          style={{ display: 'none' }}
          accept="image/png,image/jpeg,image/webp,image/gif,application/pdf"
        />

        {/* Attachments */}
        <AnimatePresence>
          {localAttachments.length > 0 && (
            <motion.div
              className="composer-attachments"
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: 'auto' }}
              exit={{ opacity: 0, height: 0 }}
            >
              {localAttachments.map((att, i) => {
                const isImage = att.type?.startsWith('image/');
                const typeInfo = getFileTypeInfo(att.type);
                return (
                  <motion.div
                    key={`${att.name}-${i}`}
                    className={`composer-attachment ${isImage ? 'composer-attachment-image' : 'composer-attachment-file'}`}
                    initial={{ opacity: 0, scale: 0.8 }}
                    animate={{ opacity: 1, scale: 1 }}
                    exit={{ opacity: 0, scale: 0.8 }}
                    transition={{ duration: 0.15 }}
                  >
                    {isImage && imagePreviews[att.name] ? (
                      <img
                        src={imagePreviews[att.name]}
                        alt={att.name}
                        className="composer-attachment-preview"
                      />
                    ) : (
                      <div className="composer-attachment-icon">
                        <FileText size={16} />
                      </div>
                    )}
                    <div className="composer-attachment-info">
                      <span className="composer-attachment-name" title={att.name}>{att.name}</span>
                      <span className="composer-attachment-meta">
                        {typeInfo?.label || att.type?.split('/')[1]?.toUpperCase() || 'File'}
                        {' · '}
                        {formatFileSize(att.size)}
                      </span>
                    </div>
                    <button
                      onClick={() => removeAttachment(i)}
                      className="composer-attachment-remove"
                      aria-label={`Remove ${att.name}`}
                      title="Remove attachment"
                    >
                      <X size={12} />
                    </button>
                  </motion.div>
                );
              })}
            </motion.div>
          )}
        </AnimatePresence>

        {/* Textarea */}
        <div className="composer-input-row">
          <textarea
            ref={textareaRef}
            className="composer-input"
            placeholder={placeholder}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            rows={1}
            disabled={disabled && !editingMessage}
            aria-label="Chat input"
          />
        </div>

        {/* Bottom toolbar */}
        <div className="composer-bottom">
          {/* Left tools — single attachment button */}
          <div className="composer-tools-left">
            <button
              className="composer-tool-btn"
              title="Attach file"
              onClick={() => fileInputRef.current?.click()}
              disabled={disabled && !editingMessage}
              aria-label="Attach file (PDF or image)"
            >
              <Paperclip size={18} />
            </button>
          </div>

          {/* Model selector */}
          {!editingMessage && (
            <div className="composer-model-select" ref={modelDropdownRef}>
              <button
                className="model-trigger"
                onClick={() => setModelOpen(!modelOpen)}
                disabled={disabled}
                aria-label="Select model"
                aria-expanded={modelOpen}
              >
                {isAuto ? (
                  <Sparkles size={14} className="model-trigger-icon auto" />
                ) : isVisionModel ? (
                  <Image size={14} className="model-trigger-icon vision" />
                ) : (
                  <Sparkles size={14} className="model-trigger-icon" />
                )}
                <span className="model-trigger-name">{activeModel?.name || 'Auto'}</span>
                {showVisionIndicator && (
                  <span className="model-trigger-vision-badge">Vision</span>
                )}
                <ChevronDown size={14} className={`model-trigger-chevron ${modelOpen ? 'open' : ''}`} />
              </button>

              <AnimatePresence>
                {modelOpen && (
                  <motion.div
                    className="model-dropdown"
                    initial={{ opacity: 0, y: 4, scale: 0.98 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: 4, scale: 0.98 }}
                    transition={{ duration: 0.15, ease: [0.23, 1, 0.32, 1] }}
                  >
                    <div className="model-dropdown-label">Select model</div>
                    {models.map((model) => (
                      <button
                        key={model.id}
                        className={`model-dropdown-item ${model.id === activeModel?.id ? 'selected' : ''} ${model.available === false ? 'unavailable' : ''}`}
                        onClick={() => {
                          if (model.available === false) return;
                          onSelectModel?.(model);
                          setModelOpen(false);
                        }}
                      >
                        <div className="model-dropdown-item-info">
                          <span className="model-dropdown-item-name">{model.name}</span>
                          <span className="model-dropdown-item-desc">{model.description}</span>
                          <span className={`model-dropdown-item-status ${model.available !== false ? 'available' : 'unavailable'}`}>
                            {model.available !== false ? '● Available' : '○ Not installed'}
                          </span>
                        </div>
                        {model.id === activeModel?.id && <Check size={14} className="model-dropdown-item-check" />}
                      </button>
                    ))}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          )}

          {/* Spacer */}
          <span className="composer-hint">
            {(disabled || editingMessage) ? '' : 'Shift+Enter for new line'}
          </span>

          {/* Right tools */}
          <div className="composer-tools-right">
            {!editingMessage && (
              <button
                className="composer-tool-btn"
                title="Voice input"
                disabled={disabled}
                aria-label="Voice input"
              >
                <Mic size={18} />
              </button>
            )}

            {/* Stop button while generating */}
            {disabled && onStop ? (
              <button
                className="send-btn active"
                onClick={onStop}
                aria-label="Stop generating"
                title="Stop generating"
              >
                <Square size={14} />
              </button>
            ) : (
              <button
                className={`send-btn ${hasContent && !disabled ? 'active' : ''}`}
                onClick={handleSend}
                disabled={!hasContent || disabled}
                aria-label={editingMessage ? 'Submit edit' : 'Send message'}
              >
                <Send size={16} />
              </button>
            )}
          </div>
        </div>
      </div>
      <div className="composer-footnote">
        NativeMind can make mistakes. Verify important information.
      </div>
    </div>
  );
}
