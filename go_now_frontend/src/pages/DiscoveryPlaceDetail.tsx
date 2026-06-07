import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { motion } from 'motion/react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Clock,
  Footprints,
  Loader2,
  MapPin,
  Navigation,
  Route as RouteIcon,
  Sparkles,
} from 'lucide-react';
import {
  getDiscoveryFeed,
  getNearbyPlaces,
  RouteLeg,
  RouteStop,
} from '../services/apiService';
import { RouteMap } from '../components/route/RouteMap';
import { RouteTimeline } from '../components/route/RouteTimeline';
import { getCurrentUserLocation, UserLocation } from '../lib/location';
import { openMapNavigation } from '../lib/mapNavigation';
import {
  targetFromNearbyPlace,
  targetFromSpaceCard,
} from '../lib/discoveryPlaceTarget';
import { trackDiscoverNavigationStart } from '../services/eventService';
import { useAppStore } from '../store/useAppStore';
import type {
  DiscoveryPlaceDetailState,
  DiscoveryPlaceTarget,
} from '../types/discovery';

const WALK_SPEED_METERS_PER_MINUTE = 80;

function haversineMeters(a: UserLocation, b: { lat: number; lng: number }): number {
  const radius = 6371000;
  const dLat = ((b.lat - a.lat) * Math.PI) / 180;
  const dLng = ((b.lng - a.lng) * Math.PI) / 180;
  const lat1 = (a.lat * Math.PI) / 180;
  const lat2 = (b.lat * Math.PI) / 180;
  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLng / 2) ** 2;
  return Math.round(radius * 2 * Math.atan2(Math.sqrt(h), Math.sqrt(1 - h)));
}

function formatDistance(meters?: number | null, distanceKm?: number | null): string {
  if (meters != null) {
    if (meters >= 1000) return `${(meters / 1000).toFixed(1)} km`;
    return `${Math.max(1, Math.round(meters))} m`;
  }
  if (distanceKm != null) {
    if (distanceKm < 1) return `${Math.round(distanceKm * 1000)} m`;
    return `${distanceKm.toFixed(1)} km`;
  }
  return '交给地图应用定位';
}

function buildRouteStop(
  target: DiscoveryPlaceTarget,
  arrivalMinutes: number,
): RouteStop | null {
  if (target.latitude == null || target.longitude == null) return null;

  return {
    place_id: target.placeId,
    place_name: target.name,
    stop_type: target.placeType || 'destination',
    scene_id: target.source,
    latitude: target.latitude,
    longitude: target.longitude,
    address: target.address ?? null,
    estimated_arrival_minutes: arrivalMinutes,
    estimated_dwell_minutes: target.avgStayMinutes || 45,
    stop_reason: target.reason,
    crowd_risk: 0.4,
  };
}

function buildFallbackReason(target: DiscoveryPlaceTarget): string {
  if (target.reason) return target.reason;
  if (target.primaryEmotion) return `这里和「${target.primaryEmotion}」状态比较贴近。`;
  return '这个地方足够具体，也比较适合把想法变成一次低压力的小出门。';
}

export const DiscoveryPlaceDetail: React.FC = () => {
  const navigate = useNavigate();
  const { placeId } = useParams();
  const location = useLocation();
  const state = location.state as DiscoveryPlaceDetailState | null;
  const sessionId = useAppStore((s) => s.sessionId);
  const storedLocation = useAppStore((s) => s.userLocation);
  const setStoredLocation = useAppStore((s) => s.setUserLocation);
  const emotionAnalysis = useAppStore((s) => s.emotionAnalysis);

  const [target, setTarget] = useState<DiscoveryPlaceTarget | null>(state?.place ?? null);
  const [currentLocation, setCurrentLocation] = useState<UserLocation | null>(storedLocation);
  const [loading, setLoading] = useState(!state?.place);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    const resolveLocation = async () => {
      if (storedLocation) {
        setCurrentLocation(storedLocation);
        return storedLocation;
      }

      const nextLocation = await getCurrentUserLocation({
        enableHighAccuracy: false,
        timeout: 5000,
        maximumAge: 60000,
      });
      if (!cancelled && nextLocation) {
        setCurrentLocation(nextLocation);
        setStoredLocation(nextLocation);
      }
      return nextLocation;
    };

    resolveLocation();

    return () => {
      cancelled = true;
    };
  }, [setStoredLocation, storedLocation]);

  useEffect(() => {
    if (target || !placeId) return;

    let cancelled = false;
    const numericPlaceId = Number(placeId);

    const loadTarget = async () => {
      if (!Number.isFinite(numericPlaceId)) {
        setError('没有找到这个地点。');
        setLoading(false);
        return;
      }

      setLoading(true);
      setError(null);

      try {
        const locationForFeed =
          currentLocation ||
          (await getCurrentUserLocation({
            enableHighAccuracy: false,
            timeout: 5000,
            maximumAge: 60000,
          }));

        if (!cancelled && locationForFeed) {
          setCurrentLocation(locationForFeed);
          setStoredLocation(locationForFeed);
        }

        const feed = await getDiscoveryFeed(
          undefined,
          undefined,
          locationForFeed ? { location: locationForFeed, limit: 20 } : { limit: 20 },
        );
        const nearby = feed.nearby_places.find((place) => place.id === numericPlaceId);
        const spaceCard = feed.space_curation.find((card) => card.place_id === numericPlaceId);
        let resolved = nearby
          ? targetFromNearbyPlace(nearby)
          : spaceCard
            ? targetFromSpaceCard(spaceCard, nearby)
            : null;

        if (!resolved && locationForFeed) {
          const nearbyData = await getNearbyPlaces(locationForFeed.lat, locationForFeed.lng, {
            limit: 20,
          });
          const place = nearbyData.places.find((item) => item.id === numericPlaceId);
          resolved = place ? targetFromNearbyPlace(place) : null;
        }

        if (!cancelled) {
          if (resolved) {
            setTarget(resolved);
          } else {
            setError('这个地点暂时不在当前发现列表里。');
          }
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : '地点详情加载失败。');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    loadTarget();

    return () => {
      cancelled = true;
    };
  }, [currentLocation, placeId, setStoredLocation, target]);

  const routeLeg = useMemo<RouteLeg | null>(() => {
    if (!target) return null;
    const targetHasCoordinates = target.latitude != null && target.longitude != null;
    const distanceMeters = currentLocation && targetHasCoordinates
      ? haversineMeters(currentLocation, {
          lat: target.latitude as number,
          lng: target.longitude as number,
        })
      : target.distanceKm != null
        ? Math.round(target.distanceKm * 1000)
        : null;

    if (distanceMeters == null) return null;

    return {
      from_place_id: 0,
      to_place_id: target.placeId,
      distance_meters: distanceMeters,
      estimated_walk_minutes: Math.max(3, Math.round(distanceMeters / WALK_SPEED_METERS_PER_MINUTE)),
    };
  }, [currentLocation, target]);

  const routeStop = useMemo(
    () => (target ? buildRouteStop(target, routeLeg?.estimated_walk_minutes ?? 0) : null),
    [routeLeg?.estimated_walk_minutes, target],
  );

  const reasons = useMemo(() => {
    if (!target) return [];
    return [
      buildFallbackReason(target),
      target.emotionRationale,
      target.atmosphereDescription,
    ].filter((item, index, list): item is string =>
      Boolean(item && list.indexOf(item) === index),
    );
  }, [target]);

  const handleStartNavigation = useCallback(() => {
    if (!target) return;
    if (sessionId) {
      trackDiscoverNavigationStart(sessionId, target.placeId);
    }
    openMapNavigation({
      latitude: target.latitude ?? undefined,
      longitude: target.longitude ?? undefined,
      name: target.name,
    });
  }, [sessionId, target]);

  if (loading) {
    return (
      <div className="flex h-[60vh] flex-col items-center justify-center space-y-4 text-center">
        <div className="flex h-14 w-14 items-center justify-center rounded-full bg-brand-soft">
          <Loader2 className="h-7 w-7 animate-spin text-brand-primary" />
        </div>
        <p className="text-sm font-bold text-slate-800">正在整理这个地点的行动信息</p>
      </div>
    );
  }

  if (error || !target) {
    return (
      <div className="flex h-[60vh] flex-col items-center justify-center space-y-5 text-center">
        <div className="flex h-14 w-14 items-center justify-center rounded-3xl bg-red-50">
          <AlertCircle className="h-7 w-7 text-red-500" />
        </div>
        <p className="text-sm leading-relaxed text-slate-500">
          {error || '没有找到这个地点。'}
        </p>
        <button
          onClick={() => navigate('/discover')}
          className="rounded-full bg-slate-900 px-8 py-3 text-sm font-bold text-white"
        >
          回到发现
        </button>
      </div>
    );
  }

  const hasCoordinates = target.latitude != null && target.longitude != null;
  const scoreLabel = target.matchScore != null
    ? `${Math.round(target.matchScore * 100)}%`
    : emotionAnalysis?.primary_emotion || target.primaryEmotion || '已匹配';

  return (
    <div className="space-y-6 py-4">
      <motion.header
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 1, y: 0 }}
        className="space-y-5"
      >
        <button
          onClick={() => navigate(-1)}
          className="flex items-center gap-1 text-sm font-medium text-slate-400 transition-colors hover:text-slate-600"
        >
          <ArrowLeft className="h-4 w-4" />
          返回
        </button>

        <div className="space-y-3">
          <div className="inline-flex items-center gap-2 rounded-full bg-brand-soft px-3 py-1 text-xs font-bold text-brand-primary">
            <Sparkles className="h-3.5 w-3.5" />
            情绪匹配 {scoreLabel}
          </div>
          <div>
            <h2 className="font-display text-3xl font-extrabold leading-tight text-slate-800">
              {target.name}
            </h2>
            {target.address && (
              <p className="mt-2 flex items-start gap-1.5 text-sm leading-relaxed text-slate-400">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{target.address}</span>
              </p>
            )}
          </div>
        </div>
      </motion.header>

      {target.imageUrl && (
        <motion.div
          initial={{ opacity: 0, scale: 0.98 }}
          animate={{ opacity: 1, scale: 1 }}
          className="h-56 overflow-hidden rounded-[28px]"
        >
          <img
            src={target.imageUrl}
            alt={target.name}
            className="h-full w-full object-cover"
          />
        </motion.div>
      )}

      <motion.section
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.05 }}
        className="space-y-4"
      >
        <div>
          <h3 className="text-lg font-black text-slate-800">为什么推荐这里</h3>
          <p className="mt-1 text-sm text-slate-400">先确认它和你现在的状态是否对得上。</p>
        </div>

        <div className="space-y-3">
          {reasons.map((reason, index) => (
            <div
              key={`${reason}-${index}`}
              className="rounded-3xl bg-slate-50 px-5 py-4 text-sm leading-relaxed text-slate-600"
            >
              {reason}
            </div>
          ))}
        </div>

        {target.tags.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {target.tags.slice(0, 5).map((tag) => (
              <span
                key={tag}
                className="rounded-full bg-white px-3 py-1 text-xs font-medium text-slate-500 shadow-sm shadow-slate-200/60"
              >
                {tag}
              </span>
            ))}
          </div>
        )}
      </motion.section>

      <motion.section
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="space-y-4"
      >
        <div className="flex items-center justify-between gap-3">
          <div>
            <h3 className="text-lg font-black text-slate-800">路径规划</h3>
            <p className="mt-1 text-sm text-slate-400">从当前位置到这里，先走最简单的一步。</p>
          </div>
          <div className="rounded-2xl bg-slate-50 px-3 py-2 text-right">
            <p className="text-sm font-extrabold text-slate-800">
              {formatDistance(routeLeg?.distance_meters, target.distanceKm)}
            </p>
            <p className="text-[11px] text-slate-400">距离</p>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div className="rounded-3xl bg-slate-50 p-4">
            <Clock className="h-4 w-4 text-brand-primary" />
            <p className="mt-2 text-sm font-bold text-slate-800">
              {routeLeg ? `约 ${routeLeg.estimated_walk_minutes} 分钟` : '打开地图后估算'}
            </p>
            <p className="mt-0.5 text-xs text-slate-400">步行时间</p>
          </div>
          <div className="rounded-3xl bg-slate-50 p-4">
            <Footprints className="h-4 w-4 text-brand-primary" />
            <p className="mt-2 text-sm font-bold text-slate-800">
              {target.avgStayMinutes ? `${target.avgStayMinutes} 分钟` : '30-45 分钟'}
            </p>
            <p className="mt-0.5 text-xs text-slate-400">建议停留</p>
          </div>
        </div>

        {hasCoordinates && routeStop && (
          <>
            <RouteMap stops={[routeStop]} />
            <div className="rounded-3xl bg-white p-1">
              <RouteTimeline
                stops={[routeStop]}
                legs={routeLeg ? [routeLeg] : []}
                totalMinutes={(routeLeg?.estimated_walk_minutes ?? 0) + routeStop.estimated_dwell_minutes}
                routeScore={target.matchScore ?? undefined}
              />
            </div>
          </>
        )}

        {!hasCoordinates && (
          <div className="rounded-3xl bg-amber-50 px-5 py-4">
            <div className="flex items-start gap-2">
              <RouteIcon className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              <p className="text-xs leading-relaxed text-amber-800">
                这个卡片暂时没有经纬度，点击出发后会用地点名交给地图应用搜索。
              </p>
            </div>
          </div>
        )}
      </motion.section>

      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.15 }}
        className="sticky bottom-24 z-20"
      >
        <button
          onClick={handleStartNavigation}
          className="flex w-full items-center justify-center gap-2 rounded-3xl bg-slate-900 py-4 text-base font-black text-white shadow-2xl shadow-slate-900/20"
        >
          <Navigation className="h-5 w-5" />
          打开地图出发
        </button>
      </motion.div>

      <div className="flex items-center justify-center gap-2 pb-6 text-xs text-slate-400">
        <CheckCircle2 className="h-3.5 w-3.5" />
        <span>先给你一个低压力行动入口；地图应用会继续完成实时导航。</span>
      </div>
    </div>
  );
};
