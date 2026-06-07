import React, { useState } from 'react';
import { motion } from 'motion/react';
import { Navigation, Clock, MapPin } from 'lucide-react';
import { NearbyPlace } from '../../services/apiService';
import { CollectionButton } from '../CollectionButton';
import { useAppStore } from '../../store/useAppStore';
import { openMapNavigation } from '../../lib/mapNavigation';

interface Props {
  place: NearbyPlace;
  onOpen?: (place: NearbyPlace) => void;
}

const ACTIVITY_GRADIENTS: Record<string, string> = {
  cafe: 'from-amber-100 to-orange-50',
  coffee: 'from-amber-100 to-orange-50',
  park: 'from-green-100 to-emerald-50',
  garden: 'from-green-100 to-emerald-50',
  museum: 'from-purple-100 to-violet-50',
  gallery: 'from-purple-100 to-violet-50',
  bookstore: 'from-sky-100 to-blue-50',
  library: 'from-sky-100 to-blue-50',
  restaurant: 'from-rose-100 to-pink-50',
  mall: 'from-slate-100 to-gray-50',
  gym: 'from-orange-100 to-red-50',
};

function getGradient(placeType: string): string {
  const normalized = placeType.toLowerCase();
  for (const [key, gradient] of Object.entries(ACTIVITY_GRADIENTS)) {
    if (normalized.includes(key)) return gradient;
  }
  return 'from-slate-100 to-gray-50';
}

function formatDistance(km: number): string {
  if (km < 1) return `${Math.round(km * 1000)}m`;
  return `${km.toFixed(1)}km`;
}

export const EmotionFeedCard: React.FC<Props> = ({ place, onOpen }) => {
  const sessionId = useAppStore((s) => s.sessionId);
  const [showCollection, setShowCollection] = useState(false);
  const longPressTimer = React.useRef<ReturnType<typeof setTimeout> | null>(null);

  const handleNavigate = (e: React.MouseEvent) => {
    e.stopPropagation();
    openMapNavigation({
      latitude: place.latitude,
      longitude: place.longitude,
      name: place.name,
    });
  };

  const handleTouchStart = () => {
    longPressTimer.current = setTimeout(() => {
      setShowCollection(true);
    }, 500);
  };

  const handleTouchEnd = () => {
    if (longPressTimer.current) {
      clearTimeout(longPressTimer.current);
    }
  };

  const handleKeyDown = (event: React.KeyboardEvent) => {
    if (!onOpen) return;
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      onOpen(place);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden cursor-pointer focus:outline-none focus:ring-2 focus:ring-brand-primary/20"
      tabIndex={onOpen ? 0 : undefined}
      onClick={() => onOpen?.(place)}
      onKeyDown={handleKeyDown}
      onTouchStart={handleTouchStart}
      onTouchEnd={handleTouchEnd}
      onTouchCancel={handleTouchEnd}
      onContextMenu={(e) => {
        e.preventDefault();
        setShowCollection(true);
      }}
    >
      {/* Image or gradient fallback */}
      <div className="relative h-40 overflow-hidden">
        {place.image_url ? (
          <img
            src={place.image_url}
            alt={place.name}
            loading="lazy"
            className="w-full h-full object-cover"
          />
        ) : (
          <div
            className={`w-full h-full bg-gradient-to-br ${getGradient(place.place_type)} flex items-center justify-center`}
          >
            <span className="text-4xl opacity-40">
              {place.place_type.includes('cafe') || place.place_type.includes('coffee')
                ? '☕'
                : place.place_type.includes('park') || place.place_type.includes('garden')
                  ? '🌿'
                  : place.place_type.includes('museum') || place.place_type.includes('gallery')
                    ? '🎨'
                    : '📍'}
            </span>
          </div>
        )}

        {/* Collection button overlay — shows on long-press */}
        {sessionId && showCollection && (
          <motion.div
            initial={{ opacity: 0, scale: 0.8 }}
            animate={{ opacity: 1, scale: 1 }}
            className="absolute top-3 right-3"
          >
            <CollectionButton
              placeId={String(place.id)}
              sessionId={sessionId}
              size="sm"
            />
          </motion.div>
        )}

        {/* Distance badge */}
        <div className="absolute bottom-3 left-3">
          <span className="bg-black/50 text-white text-xs px-2 py-1 rounded-full backdrop-blur-sm">
            {formatDistance(place.distance_km)}
          </span>
        </div>
      </div>

      {/* Content */}
      <div className="p-4 space-y-2.5">
        {/* Title + stay time */}
        <div className="flex items-start justify-between gap-2">
          <h3 className="font-bold text-slate-800 text-base leading-tight">
            {place.name}
          </h3>
          {place.avg_stay_minutes && (
            <span className="flex items-center gap-1 text-xs text-slate-400 shrink-0 mt-0.5">
              <Clock size={12} />
              {place.avg_stay_minutes}min
            </span>
          )}
        </div>

        {/* Address */}
        {place.address && (
          <p className="flex items-center gap-1 text-xs text-slate-400">
            <MapPin size={11} />
            {place.address}
          </p>
        )}

        {/* Atmosphere description or emotion reason */}
        {(place.atmosphere_description || place.emotion_reason) && (
          <p className="text-sm text-slate-500 leading-relaxed">
            {place.atmosphere_description || place.emotion_reason}
          </p>
        )}

        {/* Emotion + type tags */}
        <div className="flex flex-wrap gap-1.5">
          {place.primary_emotion && (
            <span className="text-xs bg-brand-soft text-brand-primary px-2 py-0.5 rounded-full font-medium">
              {place.primary_emotion}
            </span>
          )}
          <span className="text-xs bg-slate-100 text-slate-500 px-2 py-0.5 rounded-full">
            {place.place_type}
          </span>
        </div>

        {/* Navigation CTA */}
        <button
          onClick={handleNavigate}
          className="w-full flex items-center justify-center gap-2 bg-slate-800 text-white text-sm font-medium py-2.5 rounded-xl hover:bg-slate-700 active:scale-[0.98] transition-all mt-1"
        >
          <Navigation size={14} />
          出发
        </button>
      </div>
    </motion.div>
  );
};
