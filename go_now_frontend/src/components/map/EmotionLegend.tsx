import React from 'react';

const EMOTIONS = [
  { label: '安慰', color: '#F59E0B' },
  { label: '放松', color: '#22C55E' },
  { label: '释放', color: '#F87171' },
  { label: '探索', color: '#3B82F6' },
  { label: '治愈', color: '#A78BFA' },
  { label: '刺激', color: '#F97316' },
  { label: '回忆', color: '#EC4899' },
];

export const EmotionLegend: React.FC = () => {
  return (
    <div className="bg-white/90 backdrop-blur-sm rounded-2xl px-3 py-2 shadow-sm">
      <div className="flex flex-wrap gap-x-3 gap-y-1">
        {EMOTIONS.map((e) => (
          <div key={e.label} className="flex items-center gap-1">
            <div
              className="w-2 h-2 rounded-full"
              style={{ backgroundColor: e.color }}
            />
            <span className="text-[10px] text-slate-500">{e.label}</span>
          </div>
        ))}
      </div>
    </div>
  );
};
