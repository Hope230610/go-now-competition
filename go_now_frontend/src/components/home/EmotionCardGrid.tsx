import React from 'react';
import { motion } from 'motion/react';

const EMOTIONS = [
  { label: "疲劳", icon: "😫" },
  { label: "想散心", icon: "🌿" },
  { label: "想拍照", icon: "📷" },
  { label: "想一个人待着", icon: "☕" },
  { label: "不想回家", icon: "😶" },
];

interface Props {
  selected: string | null;
  onSelect: (label: string) => void;
}

export const EmotionCardGrid: React.FC<Props> = ({ selected, onSelect }) => {
  return (
    <div className="grid grid-cols-2 gap-3">
      {EMOTIONS.map((e) => {
        const isSelected = selected === e.label;
        return (
          <motion.button
            key={e.label}
            whileHover={{ scale: 1.03 }}
            whileTap={{ scale: 0.97 }}
            onClick={() => onSelect(e.label)}
            className={`flex items-center gap-3 px-4 py-4 rounded-2xl text-left transition-colors ${
              isSelected
                ? 'bg-brand-primary/10 border-2 border-brand-primary/30 shadow-md text-brand-primary'
                : 'bg-slate-50 border-2 border-transparent text-slate-700 hover:bg-slate-100'
            }`}
          >
            <span className="text-2xl">{e.icon}</span>
            <span className="text-sm font-medium">{e.label}</span>
          </motion.button>
        );
      })}
    </div>
  );
};

export { EMOTIONS };
