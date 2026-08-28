import { motion } from 'framer-motion';
import Logo from '../common/Logo.jsx';

/**
 * GenerationIndicator - Premium three-dot AI generation animation.
 *
 * Shows animated dots while the AI is thinking but before the first token arrives.
 * Uses the same message container/alignment as normal assistant messages.
 */
export default function GenerationIndicator() {
  return (
    <motion.div
      className="message ai-message generation-indicator"
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -4 }}
      transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
    >
      <div className="message-avatar-wrap">
        <div className="message-avatar ai-avatar">
          <Logo size={18} />
        </div>
      </div>
      <div className="message-body">
        <div className="message-header">
          <span className="message-header-name">NativeMind</span>
        </div>
        <div className="generation-dots" aria-label="Generating response">
          <span className="gen-dot" />
          <span className="gen-dot" />
          <span className="gen-dot" />
        </div>
      </div>
    </motion.div>
  );
}
