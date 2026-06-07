import React, { useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Check } from 'lucide-react';

interface ReflectionPromptProps {
  actionSessionId: string;
  placeName: string | null;
  onSubmit: (emotion: string, text?: string) => void;
  onSkip: () => void;
}

const EMOTION_OPTIONS = [
  { key: 'happy', label: '开心', icon: '😊', color: 'bg-green-50 hover:bg-green-100 text-green-700 border-green-100' },
  { key: 'neutral', label: '一般', icon: '😐', color: 'bg-slate-50 hover:bg-slate-100 text-slate-600 border-slate-100' },
  { key: 'nothing', label: '没感觉', icon: '😶', color: 'bg-blue-50 hover:bg-blue-100 text-blue-600 border-blue-100' },
  { key: 'tired', label: '更累了', icon: '😩', color: 'bg-orange-50 hover:bg-orange-100 text-orange-600 border-orange-100' },
];

export const ReflectionPrompt: React.FC<ReflectionPromptProps> = ({
  actionSessionId,
  placeName,
  onSubmit,
  onSkip,
}) => {
  const [selectedEmotion, setSelectedEmotion] = useState<string | null>(null);
  const [text, setText] = useState('');
  const [submitted, setSubmitted] = useState(false);

  const handleSubmit = () => {
    if (!selectedEmotion) return;
    setSubmitted(true);
    onSubmit(selectedEmotion, text || undefined);
  };

  if (submitted) {
    return (
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className="bg-gradient-to-br from-violet-50 to-indigo-50 border border-violet-100/60 rounded-3xl p-6 text-center"
      >
        <div className="flex justify-center mb-3">
          <div className="w-10 h-10 bg-violet-100 rounded-2xl flex items-center justify-center">
            <Check size={20} className="text-violet-600" />
          </div>
        </div>
        <p className="text-slate-600 text-sm">
          谢谢你的反馈，这会帮助我更好地理解你。
        </p>
      </motion.div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className="bg-gradient-to-br from-violet-50 to-indigo-50 border border-violet-100/60 rounded-3xl p-5 space-y-4"
    >
      <p className="text-slate-700 text-sm leading-relaxed">
        {placeName
          ? `刚去${placeName}，现在感觉怎么样？`
          : '刚回来，现在感觉怎么样？'}
      </p>

      <div className="grid grid-cols-4 gap-2">
        {EMOTION_OPTIONS.map((option) => (
          <button
            key={option.key}
            onClick={() => setSelectedEmotion(option.key)}
            className={`flex flex-col items-center gap-1 py-3 px-2 rounded-2xl text-xs font-medium border transition-all ${
              selectedEmotion === option.key
                ? `${option.color} ring-2 ring-offset-1 ring-violet-300`
                : 'bg-white/60 text-slate-400 border-transparent hover:bg-white'
            }`}
          >
            <span className="text-lg">{option.icon}</span>
            <span>{option.label}</span>
          </button>
        ))}
      </div>

      <input
        type="text"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="想多说点什么吗？（可选）"
        className="w-full px-4 py-2.5 bg-white/60 rounded-2xl text-sm text-slate-600 placeholder:text-slate-300 border border-transparent focus:border-violet-200 focus:outline-none transition-colors"
      />

      <div className="flex gap-2">
        <button
          onClick={handleSubmit}
          disabled={!selectedEmotion}
          className={`flex-1 py-2.5 rounded-2xl text-sm font-medium transition-colors ${
            selectedEmotion
              ? 'bg-violet-500 text-white hover:bg-violet-600'
              : 'bg-slate-100 text-slate-300 cursor-not-allowed'
          }`}
        >
          提交
        </button>
        <button
          onClick={onSkip}
          className="px-4 py-2.5 bg-white/60 rounded-2xl text-sm text-slate-400 hover:text-slate-600 hover:bg-white transition-colors"
        >
          跳过
        </button>
      </div>
    </motion.div>
  );
};