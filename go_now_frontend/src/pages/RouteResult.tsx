import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronUp,
  Clock,
  Loader2,
  LocateFixed,
  RefreshCw,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  ThumbsDown,
} from 'lucide-react';
import {
  abandonRoute,
  adjustRoute,
  completeRoute,
  planRoutes,
  replanRoute,
  RoutePlanData,
  RoutePlanResponse,
  startRoute,
} from '../services/apiService';
import { getCurrentUserLocation, UserLocation } from '../lib/location';
import { RouteCard } from '../components/route/RouteCard';
import { RouteCompareView } from '../components/route/RouteCompareView';
import { useAppStore } from '../store/useAppStore';

const DEFAULT_LOCATION: UserLocation = { lat: 39.9042, lng: 116.4074 };

const QUEUE_LABELS: Record<string, string> = {
  none: '不排队',
  low: '短排队',
  moderate: '可接受',
};

const FOOD_LABELS: Record<string, string> = {
  any: '都可以',
  good: '好吃优先',
  premium: '精致一点',
};

const PACE_LABELS: Record<string, string> = {
  slow: '慢一点',
  normal: '正常',
  fast: '紧凑',
};

function sourceLabel(source?: string): string {
  if (source === 'amap_reality_first') return '高德现实路线';
  if (source === 'local_fast_path') return '本地快速路线';
  if (source === 'amap_poi_estimated_route') return '高德 POI 估算';
  return source || '路线规划';
}

function executionLabel(level?: string): string {
  if (level === 'amap_verified') return '真实路线已校验';
  if (level === 'local_estimated') return '本地估算可执行';
  return level || '可执行路线';
}

function formatDistance(meters: number): string {
  if (meters >= 1000) return `${(meters / 1000).toFixed(1)} km`;
  return `${Math.round(meters)} m`;
}

function formatLocation(location: UserLocation | null): string {
  if (!location) return '定位获取中';
  return `${location.lat.toFixed(5)}, ${location.lng.toFixed(5)}`;
}

function extractPoiNames(text: string): string[] | undefined {
  const markerMatch = text.match(/poi_names\s*[:：]\s*([\s\S]+)/i);
  const source = markerMatch?.[1] || text;
  const names = source
    .split(/\n|,|，|;|；/)
    .map((line) => line.replace(/^[-*•\d.\s]+/, '').trim())
    .filter((line) => {
      if (!line) return false;
      if (line.length > 42) return false;
      return /店|书店|咖啡|茶|公园|步道|港湾|摩天轮|餐厅|Coffee|Stand|Park/i.test(line);
    });

  return names.length >= 2 ? Array.from(new Set(names)).slice(0, 6) : undefined;
}

function firstRoute(response: RoutePlanResponse | null): RoutePlanData | null {
  return response?.routes?.[0] ?? null;
}

export const RouteResult: React.FC = () => {
  const {
    emotionAnalysis,
    userInput,
    routeSession,
    startRouteSession,
    arriveAtStop,
    completeRouteSession,
    abandonRouteSession,
  } = useAppStore();
  const navigate = useNavigate();

  const [loading, setLoading] = useState(true);
  const [routeData, setRouteData] = useState<RoutePlanResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [expandedIndex, setExpandedIndex] = useState<number | null>(0);
  const [isAdjusting, setIsAdjusting] = useState(false);
  const [isRegenerating, setIsRegenerating] = useState(false);
  const [isReplanning, setIsReplanning] = useState(false);
  const [showEliminated, setShowEliminated] = useState(false);
  const [constraintPanelOpen, setConstraintPanelOpen] = useState(false);
  const [userLocation, setUserLocation] = useState<UserLocation | null>(null);
  const [usingFallbackLocation, setUsingFallbackLocation] = useState(false);

  const [timeBudget, setTimeBudget] = useState(240);
  const [maxWalkDistance, setMaxWalkDistance] = useState(3000);
  const [queueTolerance, setQueueTolerance] = useState('moderate');
  const [foodPreference, setFoodPreference] = useState('any');
  const [pace, setPace] = useState('normal');

  const userText = userInput || '想出去走走，放松一下';
  const poiNames = useMemo(() => extractPoiNames(userText), [userText]);

  const resolveLocation = useCallback(async (): Promise<UserLocation> => {
    const location = await getCurrentUserLocation({
      enableHighAccuracy: false,
      timeout: 5000,
      maximumAge: 60000,
    });

    if (location) {
      setUserLocation(location);
      setUsingFallbackLocation(false);
      return location;
    }

    setUserLocation(DEFAULT_LOCATION);
    setUsingFallbackLocation(true);
    return DEFAULT_LOCATION;
  }, []);

  const generateRoutes = useCallback(async (showPageLoading: boolean) => {
    if (!emotionAnalysis) {
      setError('缺少情绪分析结果，请先完成一次推荐。');
      setLoading(false);
      return;
    }

    if (showPageLoading) setLoading(true);
    setError(null);

    try {
      const location = await resolveLocation();
      const response = await planRoutes({
        emotion: emotionAnalysis.primary_emotion,
        user_lat: location.lat,
        user_lng: location.lng,
        time_budget_minutes: timeBudget,
        constraints: {
          time_budget_minutes: timeBudget,
          max_walking_distance_meters: maxWalkDistance,
          queue_tolerance: queueTolerance,
          food_preference: foodPreference,
          pace,
        },
        user_text: userText,
        poi_names: poiNames,
      });

      setRouteData(response);
      setExpandedIndex(0);
    } catch (err) {
      setError(err instanceof Error ? err.message : '路线规划失败，请稍后再试。');
    } finally {
      if (showPageLoading) setLoading(false);
    }
  }, [
    emotionAnalysis,
    foodPreference,
    maxWalkDistance,
    pace,
    poiNames,
    queueTolerance,
    resolveLocation,
    timeBudget,
    userText,
  ]);

  useEffect(() => {
    generateRoutes(true);
    // Preference changes should wait for the explicit regenerate button.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [emotionAnalysis]);

  const handleAdjust = async (routeId: string, adjustmentType: string) => {
    setIsAdjusting(true);
    try {
      const response = await adjustRoute(routeId, adjustmentType);
      if (response.routes) {
        setRouteData((prev) => prev ? { ...prev, routes: response.routes } : prev);
        setExpandedIndex(0);
      }
    } catch (err) {
      console.error('Route adjustment failed:', err);
    } finally {
      setIsAdjusting(false);
    }
  };

  const handleStartRoute = async (route: RoutePlanData) => {
    try {
      await startRoute(route.route_id);
    } catch (err) {
      console.error('Start route failed:', err);
    } finally {
      startRouteSession(route);
      const index = routeData?.routes.findIndex((item) => item.route_id === route.route_id) ?? -1;
      if (index >= 0) setExpandedIndex(index);
    }
  };

  const handleCompleteRoute = async () => {
    if (!routeSession) return;
    try {
      await completeRoute(routeSession.routeId, routeSession.visitedStops.length);
    } catch (err) {
      console.error('Complete route failed:', err);
    } finally {
      completeRouteSession();
    }
  };

  const handleAbandonRoute = async () => {
    if (!routeSession) return;
    try {
      await abandonRoute(routeSession.routeId, 'user_choice');
    } catch (err) {
      console.error('Abandon route failed:', err);
    } finally {
      abandonRouteSession();
    }
  };

  const handleReplan = async () => {
    if (!routeSession || !routeData) return;
    setIsReplanning(true);
    setError(null);

    try {
      const completedPoiIds = routeSession.visitedStops
        .map((index) => String(routeSession.route.stops[index]?.place_id ?? ''))
        .filter(Boolean);
      const latestLocation = userLocation && !usingFallbackLocation
        ? userLocation
        : await resolveLocation();

      const result = await replanRoute({
        original_route_id: routeSession.routeId,
        completed_poi_ids: completedPoiIds,
        replan_reason: 'user_choice',
        user_lat: latestLocation.lat,
        user_lng: latestLocation.lng,
      });

      setRouteData((prev) => {
        if (!prev) return prev;
        const routes = prev.routes.map((route) =>
          route.route_id === routeSession.routeId ? result.route : route,
        );
        return { ...prev, routes };
      });
    } catch (err) {
      console.error('Replan failed:', err);
      setError('重新规划失败，请稍后再试。');
    } finally {
      setIsReplanning(false);
    }
  };

  const handleEliminateStop = async (routeId: string, placeId: string) => {
    setIsReplanning(true);
    setError(null);

    try {
      const latestLocation = userLocation && !usingFallbackLocation
        ? userLocation
        : await resolveLocation();

      const result = await replanRoute({
        original_route_id: routeId,
        completed_poi_ids: [placeId],
        replan_reason: 'eliminate_stop',
        user_lat: latestLocation.lat,
        user_lng: latestLocation.lng,
      });

      setRouteData((prev) => {
        if (!prev) return prev;
        const routes = prev.routes.map((route) =>
          route.route_id === routeId ? result.route : route,
        );
        return { ...prev, routes };
      });
    } catch (err) {
      console.error('Eliminate stop failed:', err);
      setError('重新规划失败，请稍后再试。');
    } finally {
      setIsReplanning(false);
    }
  };

  const handleRegenerate = async () => {
    if (!emotionAnalysis) return;
    setIsRegenerating(true);
    setError(null);

    try {
      await generateRoutes(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : '路线规划失败，请稍后再试。');
    } finally {
      setIsRegenerating(false);
    }
  };

  const primaryRoute = firstRoute(routeData);
  const realityVerified = Boolean(routeData?.reality_verified || primaryRoute?.reality_verified);
  const degraded = Boolean(routeData?.degraded || primaryRoute?.degraded);

  if (loading) {
    return (
      <div className="flex h-[60vh] flex-col items-center justify-center space-y-4 text-center">
        <div className="flex h-16 w-16 items-center justify-center rounded-full bg-brand-soft">
          <Loader2 className="h-8 w-8 animate-spin text-brand-primary" />
        </div>
        <div>
          <p className="font-bold text-slate-800">正在生成可执行路线</p>
          <p className="mt-1 text-sm text-slate-400">会先尝试使用当前位置和真实门店数据</p>
        </div>
      </div>
    );
  }

  if (error || !routeData) {
    return (
      <div className="flex h-[60vh] flex-col items-center justify-center space-y-6 text-center">
        <div className="flex h-14 w-14 items-center justify-center rounded-3xl bg-red-50">
          <AlertCircle className="h-7 w-7 text-red-500" />
        </div>
        <p className="text-sm leading-relaxed text-slate-500">
          {error || '路线规划失败，请稍后再试。'}
        </p>
        <button
          onClick={() => navigate('/')}
          className="rounded-full bg-slate-900 px-8 py-3 text-sm font-bold text-white"
        >
          返回首页
        </button>
      </div>
    );
  }

  if (routeData.routes.length === 0) {
    return (
      <div className="flex h-[60vh] flex-col items-center justify-center space-y-6 text-center">
        <p className="text-sm leading-relaxed text-slate-500">
          {routeData.fallback_message || '当前区域暂时没有足够地点生成路线。'}
        </p>
        <button
          onClick={() => navigate('/')}
          className="rounded-full bg-slate-900 px-8 py-3 text-sm font-bold text-white"
        >
          返回首页
        </button>
      </div>
    );
  }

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
          <ChevronLeft className="h-4 w-4" />
          返回
        </button>

        <div className="space-y-2">
          <div className="inline-flex items-center gap-2 rounded-full bg-brand-soft px-3 py-1 text-xs font-bold text-brand-primary">
            <ShieldCheck className="h-3.5 w-3.5" />
            {realityVerified ? '现实路线已校验' : '已生成可执行路线'}
          </div>
          <h2 className="font-display text-3xl font-extrabold leading-tight text-slate-800">
            给你串好了一条
            <br />
            <span className="gradient-text">可以直接走的路线</span>
          </h2>
          <p className="text-sm leading-relaxed text-slate-400">
            从当前位置出发，按时间、步行距离和排队风险做了取舍。
          </p>
        </div>
      </motion.header>

      <motion.section
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.05 }}
        className="rounded-[32px] bg-slate-50 p-5"
      >
        <div className="flex items-start justify-between gap-4">
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <LocateFixed
                className={`h-4 w-4 ${
                  usingFallbackLocation ? 'text-amber-500' : 'text-brand-primary'
                }`}
              />
              <span className="text-sm font-bold text-slate-800">
                {usingFallbackLocation ? '使用默认定位' : '已使用当前位置'}
              </span>
            </div>
            <p className="text-xs leading-relaxed text-slate-500">
              {formatLocation(userLocation)}
            </p>
          </div>
          <div className="rounded-2xl bg-white px-3 py-2 text-right shadow-sm">
            <p className="text-sm font-extrabold text-slate-800">
              {routeData.generation_time_ms}ms
            </p>
            <p className="text-[11px] text-slate-400">生成耗时</p>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-2">
          <div className="rounded-2xl bg-white px-4 py-3">
            <p className="text-[11px] font-medium text-slate-400">数据来源</p>
            <p className="mt-1 text-sm font-bold text-slate-800">
              {sourceLabel(routeData.source)}
            </p>
          </div>
          <div className="rounded-2xl bg-white px-4 py-3">
            <p className="text-[11px] font-medium text-slate-400">执行级别</p>
            <p className="mt-1 text-sm font-bold text-slate-800">
              {executionLabel(routeData.execution_level)}
            </p>
          </div>
        </div>

        {(usingFallbackLocation || degraded || routeData.degraded_reasons?.length) && (
          <div className="mt-4 rounded-2xl bg-amber-50 px-4 py-3">
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              <p className="text-xs leading-relaxed text-amber-800">
                {usingFallbackLocation
                  ? '当前没有拿到浏览器定位，路线已降级到默认坐标生成。'
                  : '部分外部依赖不可用，系统已使用降级路线。'}
                {routeData.degraded_reasons?.length
                  ? ` ${routeData.degraded_reasons.slice(0, 2).join('、')}`
                  : ''}
              </p>
            </div>
          </div>
        )}

        {poiNames && (
          <div className="mt-4 flex flex-wrap gap-2">
            {poiNames.map((name) => (
              <span
                key={name}
                className="rounded-full bg-white px-3 py-1 text-xs font-medium text-slate-500"
              >
                {name}
              </span>
            ))}
          </div>
        )}
      </motion.section>

      <motion.section
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="rounded-3xl border border-slate-100 bg-white p-4 shadow-lg shadow-slate-200/30"
      >
        <button
          onClick={() => setConstraintPanelOpen((open) => !open)}
          className="flex w-full items-center justify-between gap-3"
        >
          <div className="flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-2xl bg-slate-50">
              <SlidersHorizontal className="h-4 w-4 text-slate-500" />
            </div>
            <div className="text-left">
              <p className="text-sm font-bold text-slate-800">出行偏好</p>
              <p className="text-xs text-slate-400">
                {Math.floor(timeBudget / 60)}h · {formatDistance(maxWalkDistance)} ·{' '}
                {QUEUE_LABELS[queueTolerance]}
              </p>
            </div>
          </div>
          {constraintPanelOpen ? (
            <ChevronUp className="h-4 w-4 text-slate-400" />
          ) : (
            <ChevronDown className="h-4 w-4 text-slate-400" />
          )}
        </button>

        <AnimatePresence>
          {constraintPanelOpen && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="overflow-hidden"
            >
              <div className="mt-4 space-y-4 border-t border-slate-100 pt-4">
                <PreferenceGroup
                  label="时间预算"
                  options={[
                    { label: '1h', value: 60 },
                    { label: '2h', value: 120 },
                    { label: '3h', value: 180 },
                    { label: '4h', value: 240 },
                  ]}
                  selected={timeBudget}
                  onSelect={setTimeBudget}
                />
                <PreferenceGroup
                  label="最多步行"
                  options={[
                    { label: '500m', value: 500 },
                    { label: '1km', value: 1000 },
                    { label: '2km', value: 2000 },
                    { label: '3km', value: 3000 },
                  ]}
                  selected={maxWalkDistance}
                  onSelect={setMaxWalkDistance}
                />
                <PreferenceGroup
                  label="排队容忍"
                  options={Object.entries(QUEUE_LABELS).map(([value, label]) => ({ label, value }))}
                  selected={queueTolerance}
                  onSelect={setQueueTolerance}
                />
                <PreferenceGroup
                  label="美食偏好"
                  options={Object.entries(FOOD_LABELS).map(([value, label]) => ({ label, value }))}
                  selected={foodPreference}
                  onSelect={setFoodPreference}
                />
                <PreferenceGroup
                  label="节奏"
                  options={Object.entries(PACE_LABELS).map(([value, label]) => ({ label, value }))}
                  selected={pace}
                  onSelect={setPace}
                />

                <button
                  onClick={handleRegenerate}
                  disabled={isRegenerating}
                  className="flex w-full items-center justify-center gap-2 rounded-3xl bg-brand-primary py-4 text-sm font-bold text-white shadow-xl shadow-brand-primary/20 disabled:opacity-50"
                >
                  {isRegenerating ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      生成中...
                    </>
                  ) : (
                    <>
                      <Settings className="h-4 w-4" />
                      按当前偏好重新生成
                    </>
                  )}
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </motion.section>

      <div className="space-y-4">
        {routeData.routes.map((route, index) => {
          const strategyLabel =
            route.tradeoff?.route_label ||
            route.route_score.explanation.overall_summary ||
            (index === 0 ? '恢复优先' : index === 1 ? '探索优先' : '效率优先');

          return (
            <RouteCard
              key={route.route_id}
              route={route}
              index={index}
              isExpanded={
                expandedIndex === index ||
                (routeSession?.routeId === route.route_id && routeSession.status === 'started')
              }
              onToggle={() => setExpandedIndex(expandedIndex === index ? null : index)}
              onAdjust={handleAdjust}
              isAdjusting={isAdjusting}
              strategyLabel={strategyLabel}
              departureTime={routeData.departure_time}
              routeSession={routeSession}
              onStartRoute={handleStartRoute}
              onArriveAtStop={arriveAtStop}
              onCompleteRoute={handleCompleteRoute}
              onAbandonRoute={handleAbandonRoute}
              onEliminateStop={handleEliminateStop}
            />
          );
        })}
      </div>

      {routeSession && routeSession.status === 'started' && (
        <motion.div
          initial={{ opacity: 0, y: 5 }}
          animate={{ opacity: 1, y: 0 }}
          className="sticky bottom-24 z-20"
        >
          <button
            onClick={handleReplan}
            disabled={isReplanning}
            className="flex w-full items-center justify-center gap-2 rounded-3xl bg-brand-primary py-4 text-sm font-black text-white shadow-2xl shadow-brand-primary/25 disabled:opacity-50"
          >
            {isReplanning ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                重新规划中...
              </>
            ) : (
              <>
                <RefreshCw className="h-4 w-4" />
                根据当前位置重新规划
              </>
            )}
          </button>
        </motion.div>
      )}

      {routeData.eliminated_pois && routeData.eliminated_pois.length > 0 && (
        <section className="rounded-3xl bg-slate-50 p-4">
          <button
            onClick={() => setShowEliminated((show) => !show)}
            className="flex w-full items-center justify-between"
          >
            <div className="flex items-center gap-2">
              <ThumbsDown className="h-4 w-4 text-slate-400" />
              <span className="text-sm font-bold text-slate-700">
                已排除的地点 ({routeData.eliminated_pois.length})
              </span>
            </div>
            {showEliminated ? (
              <ChevronUp className="h-4 w-4 text-slate-400" />
            ) : (
              <ChevronDown className="h-4 w-4 text-slate-400" />
            )}
          </button>

          <AnimatePresence>
            {showEliminated && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: 'auto', opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                transition={{ duration: 0.2 }}
                className="overflow-hidden"
              >
                <div className="mt-3 space-y-2 border-t border-slate-200 pt-3">
                  {routeData.eliminated_pois.map((poi, index) => (
                    <div
                      key={poi.place_id || index}
                      className="flex items-start justify-between gap-3 rounded-2xl bg-white px-4 py-3"
                    >
                      <span className="text-sm font-medium text-slate-700">{poi.place_name}</span>
                      <span className="text-right text-xs leading-relaxed text-slate-400">
                        {poi.reason}
                      </span>
                    </div>
                  ))}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </section>
      )}

      {routeData.routes.length >= 2 && (
        <RouteCompareView
          routes={routeData.routes}
          strategyLabels={routeData.routes.map((route, index) =>
            route.tradeoff?.route_label ||
            (index === 0 ? '恢复优先' : index === 1 ? '探索优先' : '效率优先'),
          )}
        />
      )}

      <div className="flex items-center justify-center gap-2 pb-6 text-xs text-slate-400">
        <CheckCircle2 className="h-3.5 w-3.5" />
        <span>10 秒内返回路线结果；外部依赖异常时自动降级。</span>
      </div>
    </div>
  );
};

interface PreferenceGroupProps<T extends string | number> {
  label: string;
  options: Array<{ label: string; value: T }>;
  selected: T;
  onSelect: (value: T) => void;
}

function PreferenceGroup<T extends string | number>({
  label,
  options,
  selected,
  onSelect,
}: PreferenceGroupProps<T>) {
  return (
    <div>
      <p className="mb-2 text-xs font-bold text-slate-400">{label}</p>
      <div className="flex flex-wrap gap-2">
        {options.map((option) => (
          <button
            key={String(option.value)}
            onClick={() => onSelect(option.value)}
            className={`rounded-full px-3 py-1.5 text-xs font-bold transition-colors ${
              selected === option.value
                ? 'bg-slate-900 text-white'
                : 'bg-slate-100 text-slate-500 hover:bg-slate-200'
            }`}
          >
            {option.label}
          </button>
        ))}
      </div>
    </div>
  );
}
