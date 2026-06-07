import React, { useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import {
  getMemoryTimeline,
  getCollections,
  getFootprintPlaces,
  getWeeklySummary,
  getUserProfile,
  MemoryTimeline,
  CollectionItem,
  FootprintPlace,
  WeeklySummary,
  UserProfile,
} from '../services/apiService';
import { TimelineEntry } from '../components/footprint/TimelineEntry';
import { MapExplorer } from '../components/map/MapExplorer';
import { useAppStore } from '../store/useAppStore';
import { getCurrentUserLocation, UserLocation } from '../lib/location';
import { Map, List, Heart, TrendingUp, TrendingDown, Minus, Calendar } from 'lucide-react';

type ViewMode = 'timeline' | 'map';

const MOOD_TREND_CONFIG = {
  improving: { icon: TrendingUp, label: '在变好', color: 'text-green-500' },
  stable: { icon: Minus, label: '稳定', color: 'text-slate-400' },
  declining: { icon: TrendingDown, label: '需要关注', color: 'text-orange-400' },
};

export const Footprint: React.FC = () => {
  const [timeline, setTimeline] = useState<MemoryTimeline | null>(null);
  const [footprintPlaces, setFootprintPlaces] = useState<FootprintPlace[]>([]);
  const [weeklySummary, setWeeklySummary] = useState<WeeklySummary | null>(null);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [viewMode, setViewMode] = useState<ViewMode>('timeline');
  const [userLocation, setUserLocation] = useState<UserLocation | null>(null);
  const { collections, setCollections } = useAppStore();

  useEffect(() => {
    const load = async () => {
      try {
        const location = await getCurrentUserLocation();
        setUserLocation(location);

        const [timelineData, collectionData, placesData, weeklyData, profileData] =
          await Promise.allSettled([
            getMemoryTimeline(),
            getCollections(),
            getFootprintPlaces(),
            getWeeklySummary(),
            getUserProfile(),
          ]);

        if (timelineData.status === 'fulfilled') setTimeline(timelineData.value);
        if (collectionData.status === 'fulfilled') setCollections(collectionData.value.collections);
        if (placesData.status === 'fulfilled') setFootprintPlaces(placesData.value.places);
        if (weeklyData.status === 'fulfilled') setWeeklySummary(weeklyData.value);
        if (profileData.status === 'fulfilled') setProfile(profileData.value);
      } catch (error) {
        console.error('Failed to load footprint data:', error);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [setCollections]);

  if (loading) {
    return (
      <div className="space-y-6 py-4">
        <div className="h-8 w-24 bg-slate-100 rounded-lg animate-pulse" />
        <div className="h-32 bg-slate-50 rounded-3xl animate-pulse" />
        <div className="space-y-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-20 bg-slate-50 rounded-2xl animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  const entries = timeline?.entries || [];
  const recovery = profile?.recovery;
  const TrendIcon = weeklySummary?.mood_trend
    ? MOOD_TREND_CONFIG[weeklySummary.mood_trend as keyof typeof MOOD_TREND_CONFIG]?.icon || Minus
    : Minus;

  // Convert footprint places to NearbyPlace format for MapExplorer
  const mapPlaces = footprintPlaces.map((p, i) => ({
    id: i + 1,
    public_id: `footprint-${i}`,
    name: p.place_name,
    address: null,
    latitude: p.latitude,
    longitude: p.longitude,
    place_type: p.place_type || 'visit',
    avg_stay_minutes: null,
    city_id: null,
    distance_km: 0,
    emotion_match_score: null,
    ranking_score: null,
    primary_emotion: p.emotion_before,
    emotion_reason: null,
  }));

  return (
    <div className="space-y-5 py-4">
      {/* Header with view toggle */}
      <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}>
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-xl font-bold text-slate-800">足迹</h2>
            <p className="text-sm text-slate-400 mt-1">你的恢复轨迹</p>
          </div>
          <div className="flex gap-1.5 bg-slate-100 rounded-full p-1">
            <button
              onClick={() => setViewMode('timeline')}
              className={`flex items-center gap-1 px-3 py-1.5 rounded-full text-xs font-medium transition-colors ${
                viewMode === 'timeline'
                  ? 'bg-white text-slate-800 shadow-sm'
                  : 'text-slate-400'
              }`}
            >
              <List size={12} />
              时间线
            </button>
            <button
              onClick={() => setViewMode('map')}
              className={`flex items-center gap-1 px-3 py-1.5 rounded-full text-xs font-medium transition-colors ${
                viewMode === 'map'
                  ? 'bg-white text-slate-800 shadow-sm'
                  : 'text-slate-400'
              }`}
            >
              <Map size={12} />
              地图
            </button>
          </div>
        </div>
      </motion.div>

      {/* Recovery index card */}
      {recovery && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.05 }}
          className="bg-gradient-to-br from-brand-soft to-white rounded-3xl p-5 border border-brand-primary/10"
        >
          <div className="flex items-center gap-2 mb-3">
            <Heart size={14} className="text-brand-primary" />
            <h3 className="text-sm font-bold text-slate-700">恢复指数</h3>
          </div>
          <div className="flex items-center gap-4">
            <div className="relative w-14 h-14">
              <svg className="w-14 h-14 -rotate-90" viewBox="0 0 56 56">
                <circle cx="28" cy="28" r="24" fill="none" stroke="#f1f5f9" strokeWidth="5" />
                <motion.circle
                  cx="28" cy="28" r="24"
                  fill="none" stroke="#FF5D3D" strokeWidth="5"
                  strokeLinecap="round"
                  strokeDasharray={`${2 * Math.PI * 24}`}
                  initial={{ strokeDashoffset: 2 * Math.PI * 24 }}
                  animate={{ strokeDashoffset: 2 * Math.PI * 24 * (1 - recovery.resilience_score) }}
                  transition={{ duration: 1, delay: 0.3 }}
                />
              </svg>
              <span className="absolute inset-0 flex items-center justify-center text-xs font-bold text-slate-800">
                {Math.round(recovery.resilience_score * 100)}%
              </span>
            </div>
            <div className="space-y-1">
              <p className="text-sm text-slate-600">
                恢复速度: {recovery.recovery_velocity > 0 ? '在变好' : '需要时间'}
              </p>
              <p className="text-xs text-slate-400">
                最长稳定期: {recovery.stabilization_window} 次
              </p>
            </div>
          </div>
        </motion.div>
      )}

      {/* Weekly summary */}
      {weeklySummary && weeklySummary.total_outings > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
          className="bg-white rounded-3xl border border-slate-100 p-5"
        >
          <div className="flex items-center gap-2 mb-3">
            <Calendar size={14} className="text-slate-500" />
            <h3 className="text-sm font-bold text-slate-700">本周总结</h3>
          </div>
          <div className="flex items-center gap-3 mb-2">
            <span className="text-2xl font-extrabold text-slate-800">
              {weeklySummary.total_outings}
            </span>
            <span className="text-sm text-slate-400">次出行</span>
            <div className="flex items-center gap-1 ml-auto">
              <TrendIcon size={14} className={MOOD_TREND_CONFIG[weeklySummary.mood_trend as keyof typeof MOOD_TREND_CONFIG]?.color || 'text-slate-400'} />
              <span className="text-xs text-slate-400">
                {MOOD_TREND_CONFIG[weeklySummary.mood_trend as keyof typeof MOOD_TREND_CONFIG]?.label || '稳定'}
              </span>
            </div>
          </div>
          {weeklySummary.narrative && (
            <p className="text-sm text-slate-500 leading-relaxed">{weeklySummary.narrative}</p>
          )}
        </motion.div>
      )}

      {/* Map view */}
      <AnimatePresence mode="wait">
        {viewMode === 'map' && (
          <motion.div
            key="map"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
          >
            {footprintPlaces.length > 0 ? (
              <MapExplorer
                places={mapPlaces}
                center={userLocation ?? undefined}
                userLocation={userLocation}
              />
            ) : (
              <div className="h-64 bg-slate-50 rounded-3xl flex items-center justify-center">
                <p className="text-sm text-slate-400 text-center">
                  还没有去过的地方<br />出门走走就会有了
                </p>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Collection section */}
      {collections.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.15 }}
        >
          <h3 className="text-sm font-medium text-slate-500 mb-3">收藏地点</h3>
          <div className="space-y-2">
            {collections.map((item) => (
              <div
                key={item.id}
                className="p-4 bg-slate-50 rounded-2xl flex items-center gap-3"
              >
                <div className="flex-1">
                  <p className="font-medium text-slate-800 text-sm">
                    {item.place_name || '未知地点'}
                  </p>
                  <div className="flex items-center gap-2 mt-1">
                    {item.place_type && (
                      <span className="text-xs bg-white text-slate-400 px-2 py-0.5 rounded-full">
                        {item.place_type}
                      </span>
                    )}
                    <span className="text-xs text-slate-300">
                      {new Date(item.collected_at).toLocaleDateString('zh-CN')}
                    </span>
                  </div>
                </div>
                <span className="text-amber-500">★</span>
              </div>
            ))}
          </div>
        </motion.div>
      )}

      {/* Timeline section */}
      {viewMode === 'timeline' && (
        <motion.div
          key="timeline"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
        >
          {entries.length === 0 ? (
            <div className="text-center py-16">
              <p className="text-slate-400 text-sm leading-relaxed">
                你还没有出行记录<br />
                下次试试出门走走？
              </p>
            </div>
          ) : (
            <div className="pt-2">
              {entries.map((entry, i) => (
                <motion.div
                  key={`${entry.date}-${i}`}
                  initial={{ opacity: 0, x: -10 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.05 }}
                >
                  <TimelineEntry entry={entry} />
                </motion.div>
              ))}
            </div>
          )}
        </motion.div>
      )}
    </div>
  );
};
