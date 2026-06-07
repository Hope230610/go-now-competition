import React, { useEffect, useState, useCallback } from 'react';
import { motion } from 'motion/react';
import { useNavigate } from 'react-router-dom';
import {
  getDiscoveryFeed,
  getNearbyPlaces,
  DiscoveryFeed,
  NearbyPlace,
  SpaceCurationCard,
} from '../services/apiService';
import { EmotionSpaceCard } from '../components/discovery/EmotionSpaceCard';
import { EmotionFeedCard } from '../components/discovery/EmotionFeedCard';
import { AmbientMemory } from '../components/discovery/AmbientMemory';
import { ContextualSuggestion } from '../components/discovery/ContextualSuggestion';
import { MapExplorer } from '../components/map/MapExplorer';
import { getCurrentUserLocation, UserLocation } from '../lib/location';
import { targetFromNearbyPlace, targetFromSpaceCard } from '../lib/discoveryPlaceTarget';
import { trackDiscoverOpen, trackDiscoverCardClick } from '../services/eventService';
import { useAppStore } from '../store/useAppStore';

type ViewMode = 'map' | 'feed';

export const Discover: React.FC = () => {
  const [feed, setFeed] = useState<DiscoveryFeed | null>(null);
  const [places, setPlaces] = useState<NearbyPlace[]>([]);
  const [userLocation, setUserLocation] = useState<UserLocation | null>(null);
  const [loading, setLoading] = useState(true);
  const [viewMode, setViewMode] = useState<ViewMode>('map');
  const [selectedPlaceId, setSelectedPlaceId] = useState<number | null>(null);
  const [locationMode, setLocationMode] = useState<'current' | 'fallback'>('fallback');
  const sessionId = useAppStore((s) => s.sessionId);
  const navigate = useNavigate();

  useEffect(() => {
    trackDiscoverOpen(sessionId);
    const load = async () => {
      try {
        const location = await getCurrentUserLocation();
        setUserLocation(location);
        setLocationMode(location ? 'current' : 'fallback');

        const feedData = await getDiscoveryFeed(
          undefined,
          undefined,
          location ? { location, limit: 20 } : undefined
        );
        setFeed(feedData);
        setPlaces(feedData.nearby_places ?? []);

        if (location && (feedData.nearby_places ?? []).length === 0) {
          try {
            const nearbyData = await getNearbyPlaces(location.lat, location.lng, {
              limit: 20,
            });
            setPlaces(nearbyData.places);
          } catch {
            console.error('Failed to load nearby places');
          }
        }
      } catch (error) {
        console.error('Failed to load discovery feed:', error);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  // Feed card click -> open reason analysis + route plan for that place
  const handleFeedCardClick = useCallback(
    (card: SpaceCurationCard) => {
      const nearby = card.place_id
        ? places.find((place) => place.id === card.place_id)
        : undefined;
      const target = targetFromSpaceCard(card, nearby);
      if (!target) return;

      if (sessionId) {
        trackDiscoverCardClick(sessionId, card.place_id);
      }
      setSelectedPlaceId(target.placeId);
      navigate(`/discover/place/${target.placeId}`, {
        state: { place: target },
      });
    },
    [navigate, places, sessionId]
  );

  const handleNearbyPlaceClick = useCallback(
    (place: NearbyPlace) => {
      if (sessionId) {
        trackDiscoverCardClick(sessionId, place.id);
      }
      setSelectedPlaceId(place.id);
      navigate(`/discover/place/${place.id}`, {
        state: { place: targetFromNearbyPlace(place) },
      });
    },
    [navigate, sessionId]
  );

  // Map marker click -> highlight corresponding feed card
  const handleMapPlaceSelect = useCallback((place: NearbyPlace) => {
    setSelectedPlaceId(place.id);
    setViewMode('feed');
  }, []);

  if (loading) {
    return (
      <div className="space-y-6 py-4">
        <div className="h-8 w-32 bg-slate-100 rounded-lg animate-pulse" />
        <div className="space-y-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-24 bg-slate-50 rounded-3xl animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  if (!feed) return null;

  return (
    <div className="space-y-4 py-4">
      {/* View toggle */}
      <div className="flex items-center justify-between gap-3">
        <div className="flex gap-2">
          <button
            onClick={() => setViewMode('map')}
            className={`px-4 py-2 rounded-full text-sm font-medium transition-colors ${
              viewMode === 'map'
                ? 'bg-slate-800 text-white'
                : 'bg-slate-100 text-slate-500'
            }`}
          >
            地图
          </button>
          <button
            onClick={() => setViewMode('feed')}
            className={`px-4 py-2 rounded-full text-sm font-medium transition-colors ${
              viewMode === 'feed'
                ? 'bg-slate-800 text-white'
                : 'bg-slate-100 text-slate-500'
            }`}
          >
            卡片
          </button>
        </div>
        <span className="text-xs text-slate-400">
          {locationMode === 'current' ? '当前位置' : '通用建议'}
        </span>
      </div>

      {/* Map view */}
      {viewMode === 'map' && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
        >
          <MapExplorer
            places={places}
            center={userLocation ?? undefined}
            userLocation={userLocation}
            selectedPlaceId={selectedPlaceId}
            onPlaceSelect={handleMapPlaceSelect}
            onPlaceOpen={handleNearbyPlaceClick}
          />
        </motion.div>
      )}

      {/* Feed view (always visible, shows alongside or below map) */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
      >
        <h2 className="text-xl font-bold text-slate-800">情绪空间</h2>
        <p className="text-sm text-slate-400 mt-1">适合现在的你的地方</p>
      </motion.div>

      {/* Section 1: Space Curation */}
      <div className="space-y-3">
        {feed.space_curation.map((card, index) => (
          <motion.div
            key={card.place_id ?? `${card.space_type}-${index}`}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
            onClick={() => handleFeedCardClick(card)}
            className={card.place_id ? 'cursor-pointer' : undefined}
          >
            <EmotionSpaceCard card={card} />
          </motion.div>
        ))}
      </div>

      {/* Section 2: Ambient Memory */}
      {feed.ambient_memory && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.3 }}
        >
          <AmbientMemory memory={feed.ambient_memory} />
        </motion.div>
      )}

      {/* Section 3: Contextual Suggestion */}
      {feed.contextual_suggestion && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.4 }}
        >
          <ContextualSuggestion suggestion={feed.contextual_suggestion} />
        </motion.div>
      )}

      {/* Section 4: Emotion Feed — rich nearby place cards */}
      {places.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.5 }}
          className="space-y-3"
        >
          <h2 className="text-lg font-bold text-slate-800">附近推荐</h2>
          <p className="text-sm text-slate-400 -mt-1">适合你的地方</p>
          {places.slice(0, 6).map((place, index) => (
            <motion.div
              key={place.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.5 + index * 0.08 }}
            >
              <EmotionFeedCard place={place} onOpen={handleNearbyPlaceClick} />
            </motion.div>
          ))}
        </motion.div>
      )}
    </div>
  );
};
