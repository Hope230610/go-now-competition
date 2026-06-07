import React from 'react';
import { ThumbsUp, Meh, ThumbsDown } from 'lucide-react';

interface ReactionBarProps {
  onReact: (reaction: 'like' | 'neutral' | 'dislike') => void;
  activeReaction?: 'like' | 'neutral' | 'dislike' | null;
}

export const ReactionBar: React.FC<ReactionBarProps> = ({ onReact, activeReaction }) => {
  return (
    <div className="flex items-center justify-center gap-3 pt-2">
      <button
        onClick={() => onReact('like')}
        className={`w-10 h-10 rounded-full flex items-center justify-center transition-all ${
          activeReaction === 'like'
            ? 'bg-green-100 text-green-600 scale-110'
            : 'bg-slate-100 text-slate-400 hover:bg-slate-200'
        }`}
        aria-label="喜欢"
      >
        <ThumbsUp size={16} />
      </button>
      <button
        onClick={() => onReact('neutral')}
        className={`w-10 h-10 rounded-full flex items-center justify-center transition-all ${
          activeReaction === 'neutral'
            ? 'bg-amber-100 text-amber-600 scale-110'
            : 'bg-slate-100 text-slate-400 hover:bg-slate-200'
        }`}
        aria-label="一般"
      >
        <Meh size={16} />
      </button>
      <button
        onClick={() => onReact('dislike')}
        className={`w-10 h-10 rounded-full flex items-center justify-center transition-all ${
          activeReaction === 'dislike'
            ? 'bg-red-100 text-red-500 scale-110'
            : 'bg-slate-100 text-slate-400 hover:bg-slate-200'
        }`}
        aria-label="不喜欢"
      >
        <ThumbsDown size={16} />
      </button>
    </div>
  );
};
