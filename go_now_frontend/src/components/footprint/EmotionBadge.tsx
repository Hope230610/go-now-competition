import React from 'react';

interface Props {
  emotion: string;
}

const EMOTION_COLORS: Record<string, string> = {
  fatigue: 'bg-amber-100 text-amber-700',
  exhaustion: 'bg-orange-100 text-orange-700',
  boredom: 'bg-slate-100 text-slate-600',
  restlessness: 'bg-blue-100 text-blue-700',
  stress: 'bg-red-100 text-red-700',
  anxiety: 'bg-purple-100 text-purple-700',
  sadness: 'bg-indigo-100 text-indigo-700',
  loneliness: 'bg-pink-100 text-pink-700',
  overwhelm: 'bg-rose-100 text-rose-700',
  rest: 'bg-green-100 text-green-700',
};

export const EmotionBadge: React.FC<Props> = ({ emotion }) => {
  const colorClass = EMOTION_COLORS[emotion] || 'bg-slate-100 text-slate-600';
  return (
    <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${colorClass}`}>
      {emotion}
    </span>
  );
};
