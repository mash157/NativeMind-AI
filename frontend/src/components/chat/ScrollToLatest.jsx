import { ArrowDown } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

/**
 * ScrollToLatest - Floating down arrow button.
 *
 * Appears when the user scrolls up from the bottom of the chat.
 * Clicking it smoothly scrolls to the latest message.
 */
export default function ScrollToLatest({ isVisible, onClick }) {
  return (
    <AnimatePresence>
      {isVisible && (
        <motion.button
          className="scroll-to-latest"
          onClick={onClick}
          initial={{ opacity: 0, y: 8, scale: 0.9 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 8, scale: 0.9 }}
          transition={{ duration: 0.15, ease: [0.23, 1, 0.32, 1] }}
          aria-label="Jump to latest message"
          title="Jump to latest"
        >
          <ArrowDown size={16} />
        </motion.button>
      )}
    </AnimatePresence>
  );
}
