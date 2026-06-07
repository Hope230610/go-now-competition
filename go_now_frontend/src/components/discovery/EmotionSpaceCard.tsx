import React from 'react';
import { SpaceCurationCard as CardType } from '../../services/apiService';
import { CollectionButton } from '../CollectionButton';
import { useAppStore } from '../../store/useAppStore';

interface Props {
  card: CardType;
}

const SPACE_ICONS: Record<string, string> = {
  quiet_cafe: '☕',
  slow_walk: '🌿',
  cozy_rest: '🛋️',
  social_hub: '👥',
  active_outdoor: '🏃',
  cultural_exploration: '🎨',
};

export const EmotionSpaceCard: React.FC<Props> = ({ card }) => {
  const sessionId = useAppStore((s) => s.sessionId);

  return (
    <div className="p-5 bg-slate-50 rounded-3xl space-y-2 relative">
      <div className="flex items-center gap-3">
        <span className="text-2xl">{SPACE_ICONS[card.space_type] || '📍'}</span>
        <h3 className="font-bold text-slate-800 flex-1">{card.title}</h3>
        {card.place_id && (
          <CollectionButton
            placeId={String(card.place_id)}
            sessionId={sessionId}
            size="sm"
          />
        )}
      </div>
      <p className="text-sm text-slate-500 leading-relaxed">
        {card.emotion_match_reason}
      </p>
      {card.tags.length > 0 && (
        <div className="flex flex-wrap gap-1.5 pt-1">
          {card.tags.slice(0, 3).map((tag) => (
            <span
              key={tag}
              className="text-xs bg-white text-slate-400 px-2 py-0.5 rounded-full"
            >
              {tag}
            </span>
          ))}
        </div>
      )}
    </div>
  );
};
