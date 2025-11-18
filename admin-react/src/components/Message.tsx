import { useEffect } from 'react';
import type { Message as MessageType } from '../types';

interface MessageProps {
  message: MessageType | null;
  onClear: () => void;
}

export default function Message({ message, onClear }: MessageProps) {
  useEffect(() => {
    if (message) {
      const timer = setTimeout(() => {
        onClear();
      }, 5000);
      return () => clearTimeout(timer);
    }
  }, [message, onClear]);

  if (!message) return null;

  return (
    <div className={`message ${message.type}`}>
      {message.text}
    </div>
  );
}

