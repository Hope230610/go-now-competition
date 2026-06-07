import React from 'react';
import { TimelineEntry as EntryType } from '../../services/apiService';
import { EmotionBadge } from './EmotionBadge';
import { MapPin, TrendingUp, TrendingDown, Minus } from 'lucide-react';

interface Props {
  entry: EntryType;
}

const SATISFACTION_LABELS: Record<number, { text: string; color: string }> = {
  5: { text: '很不错', color: 'text-green-500' },
  4: { text: '不错', color: 'text-green-400' },
  3: { text: '还行', color: 'text-slate-400' },
  2: { text: '一般', color: 'text-orange-400' },
  1: { text: '不太好', color: 'text-red-400' },
};

const MOOD_ICONS: Record<string, React.ReactNode> = {
  much_better: <TrendingUp size={14} className="text-green-500" />,
  better: <TrendingUp size={14} className="text-green-400" />,
  same: <Minus size={14} className="text-slate-400" />,
  worse: <TrendingDown size={14} className="text-orange-400" />,
};

function formatDate(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  if (diffDays === 0) return '今天';
  if (diffDays === 1) return '昨天';
  if (diffDays < 7) return `${diffDays}天前`;

  return `${date.getMonth() + 1}月${date.getDate()}日`;
}

export const TimelineEntry: React.FC<Props> = ({ entry }) => {
  const satisfaction = entry.satisfaction
    ? SATISFACTION_LABELS[entry.satisfaction]
    : null;

  return (
    <div className="flex gap-4">
      {/* Timeline dot */}
      <div className="flex flex-col items-center">
        <div className="w-3 h-3 rounded-full bg-brand-primary mt-1.5 shrink-0" />
        <div className="w-px flex-1 bg-slate-200" />
      </div>

      {/* Entry content */}
      <div className="pb-8 flex-1 min-w-0">
        <p className="text-xs text-slate-400 mb-1">{formatDate(entry.date)}</p>

        <div className="flex items-center gap-2 flex-wrap">
          {entry.emotion_before && <EmotionBadge emotion={entry.emotion_before} />}
          {entry.visit_status === 'visited' && (
            <span className="text-xs bg-green-50 text-green-600 px-2 py-0.5 rounded-full font-medium">
              已到访
            </span>
          )}
          {entry.location && (
            <span className="flex items-center gap-1 text-xs text-slate-500">
              <MapPin size={12} />
              {entry.location}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 mt-2">
          {satisfaction && (
            <span className={`text-xs font-medium ${satisfaction.color}`}>
              {satisfaction.text}
            </span>
          )}
          {entry.mood_after && MOOD_ICONS[entry.mood_after]}
        </div>
      </div>
    </div>
  );
};
