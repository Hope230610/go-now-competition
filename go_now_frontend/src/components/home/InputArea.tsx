import React, { useState, useEffect } from 'react';

const PLACEHOLDERS = [
  "刚下班有点累",
  "不想回宿舍",
  "想找个地方坐会儿",
  "想出去透透气",
];

interface Props {
  value: string;
  onChange: (value: string) => void;
}

export const InputArea: React.FC<Props> = ({ value, onChange }) => {
  const [placeholderIndex, setPlaceholderIndex] = useState(0);

  useEffect(() => {
    if (value) return; // Don't rotate when user has typed
    const interval = setInterval(() => {
      setPlaceholderIndex((prev) => (prev + 1) % PLACEHOLDERS.length);
    }, 3000);
    return () => clearInterval(interval);
  }, [value]);

  return (
    <div className="relative">
      <textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={PLACEHOLDERS[placeholderIndex]}
        className="w-full h-40 p-6 rounded-3xl bg-slate-50 border-none focus:ring-2 focus:ring-brand-primary/20 text-slate-800 placeholder:text-slate-300 resize-none transition-all block"
      />
    </div>
  );
};
