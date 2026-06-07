import React from 'react';
import { motion } from 'motion/react';
import { Route } from 'lucide-react';
import { NearbyPlace } from '../../services/apiService';
import { CollectionButton } from '../CollectionButton';
import { useAppStore } from '../../store/useAppStore';

interface PlaceDetailModalProps {
  place: NearbyPlace;
  onClose: () => void;
  onOpenDetail?: (place: NearbyPlace) => void;
}

export const PlaceDetailModal: React.FC<PlaceDetailModalProps> = ({
  place,
  onClose,
  onOpenDetail,
}) => {
  const sessionId = useAppStore((s) => s.sessionId);

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: 20 }}
      className="absolute bottom-0 left-0 right-0 bg-white rounded-t-3xl p-6 shadow-lg"
    >
      {/* Close button + collection */}
      <div className="absolute top-3 right-4 flex items-center gap-1">
        <CollectionButton
          placeId={place.public_id}
          sessionId={sessionId}
          size="sm"
        />
        <button
          onClick={onClose}
          className="text-slate-300 hover:text-slate-500 text-xl"
        >
          &times;
        </button>
      </div>

      {/* Place info */}
      <div className="space-y-3">
        <div>
          <h3 className="text-lg font-bold text-slate-800">{place.name}</h3>
          {place.address && (
            <p className="text-sm text-slate-400 mt-0.5">{place.address}</p>
          )}
        </div>

        {/* Emotion reason */}
        {place.emotion_reason && (
          <p className="text-sm text-slate-600 leading-relaxed">
            {place.emotion_reason}
          </p>
        )}

        {/* Meta info */}
        <div className="flex items-center gap-4 text-xs text-slate-400">
          {place.distance_km !== undefined && (
            <span>{place.distance_km}km</span>
          )}
          {place.avg_stay_minutes && (
            <span>约{place.avg_stay_minutes}分钟</span>
          )}
          <span className="px-2 py-0.5 bg-slate-50 rounded-full">
            {place.place_type}
          </span>
        </div>

        {/* Action prompt */}
        <div className="pt-2">
          <p className="text-sm text-slate-500 italic">
            {place.primary_emotion === '安慰' && '也许可以去这里坐坐'}
            {place.primary_emotion === '放松' && '这里适合放松一下'}
            {place.primary_emotion === '释放' && '去动一动，释放一下'}
            {place.primary_emotion === '探索' && '去发现点新东西'}
            {place.primary_emotion === '治愈' && '这个地方可能会让你感觉好一些'}
            {place.primary_emotion === '刺激' && '来点新鲜感'}
            {place.primary_emotion === '回忆' && '也许能想起些什么'}
            {!place.primary_emotion && '如果愿意的话，可以去看看'}
          </p>
        </div>

        {onOpenDetail && (
          <button
            onClick={() => onOpenDetail(place)}
            className="flex w-full items-center justify-center gap-2 rounded-2xl bg-slate-900 py-3 text-sm font-bold text-white shadow-lg shadow-slate-900/15"
          >
            <Route className="h-4 w-4" />
            查看原因与路线
          </button>
        )}
      </div>
    </motion.div>
  );
};
