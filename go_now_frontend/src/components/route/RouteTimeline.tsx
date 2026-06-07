import React from 'react';
import { motion } from 'motion/react';
import { MapPin, Navigation2 } from 'lucide-react';
import { RouteLeg, RouteStop } from '../../services/apiService';

interface RouteTimelineProps {
  stops: RouteStop[];
  legs: RouteLeg[];
  departureTime?: string;
  totalMinutes?: number;
  routeScore?: number;
}

const STOP_TYPE_LABELS: Record<string, string> = {
  rest: '休息',
  restorative_environment: '恢复',
  light_activity: '轻活动',
  walk: '散步',
  release: '释放',
  soothe: '安静',
  pleasure: '愉悦',
  comfort: '舒适',
  explore: '探索',
  interact: '互动',
  immerse: '沉浸',
  enjoy: '享受',
  relax: '放松',
  cafe: '咖啡',
  food: '餐饮',
  bookstore: '书店',
};

function formatArrival(minutes: number, departureTime?: string): string {
  let baseHour = 14;
  let baseMin = 0;

  if (departureTime) {
    const parts = departureTime.split(':');
    if (parts.length === 2) {
      baseHour = parseInt(parts[0], 10);
      baseMin = parseInt(parts[1], 10);
    }
  }

  const totalMin = baseHour * 60 + baseMin + minutes;
  const h = Math.floor(totalMin / 60) % 24;
  const m = totalMin % 60;
  return `${h.toString().padStart(2, '0')}:${m.toString().padStart(2, '0')}`;
}

function formatDistance(meters: number): string {
  if (meters >= 1000) return `${(meters / 1000).toFixed(1)} km`;
  return `${Math.round(meters)} m`;
}

function formatWalkLeg(leg: RouteLeg): string {
  return `步行 ${formatDistance(leg.distance_meters)} · 约 ${leg.estimated_walk_minutes} 分钟`;
}

function getArrivalLeg(stops: RouteStop[], legs: RouteLeg[], index: number): RouteLeg | null {
  const hasOriginLeg = legs.length === stops.length && legs[0]?.from_place_id === 0;
  if (hasOriginLeg) return legs[index] ?? null;
  if (index === 0) return null;
  return legs[index - 1] ?? null;
}

export const RouteTimeline: React.FC<RouteTimelineProps> = ({
  stops,
  legs,
  departureTime,
  totalMinutes,
  routeScore,
}) => {
  if (stops.length === 0) return null;

  return (
    <div className="pt-2">
      <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
        <div>
          <p className="text-xs font-medium text-slate-500">路线顺序</p>
          <p className="mt-0.5 text-sm font-semibold text-slate-900">
            从当前位置开始，按下方顺序执行
          </p>
        </div>
        {(totalMinutes != null || routeScore != null) && (
          <div className="text-right text-xs text-slate-500">
            {totalMinutes != null && <p>{totalMinutes} 分钟内</p>}
            {routeScore != null && <p>匹配度 {Math.round(routeScore * 100)}%</p>}
          </div>
        )}
      </div>

      <div className="space-y-1">
        {stops.map((stop, index) => {
          const leg = getArrivalLeg(stops, legs, index);
          const typeLabel = STOP_TYPE_LABELS[stop.stop_type] || '地点';
          const legLabel = index === 0 ? '从当前位置出发' : '从上一站前往';

          return (
            <motion.div
              key={`${stop.place_id}-${index}`}
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: index * 0.06 }}
              className="relative pl-10"
            >
              {index < stops.length - 1 && (
                <div className="absolute left-[15px] top-8 h-[calc(100%-8px)] w-px bg-slate-200" />
              )}

              {leg && (
                <div className="mb-2 flex items-center gap-2 text-xs text-slate-500">
                  <Navigation2 className="h-3.5 w-3.5 text-emerald-600" />
                  <span>{legLabel}</span>
                  <span className="text-slate-300">|</span>
                  <span>{formatWalkLeg(leg)}</span>
                </div>
              )}

              <div className="absolute left-0 top-6 flex h-8 w-8 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white shadow-sm">
                {index + 1}
              </div>

              <div className="pb-5">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h4 className="truncate text-sm font-semibold text-slate-950">
                        {stop.place_name}
                      </h4>
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                        {typeLabel}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      {formatArrival(stop.estimated_arrival_minutes, departureTime)} 到达 · 停留{' '}
                      {stop.estimated_dwell_minutes} 分钟
                    </p>
                    {stop.address && (
                      <p className="mt-1 flex items-center gap-1 text-xs text-slate-400">
                        <MapPin className="h-3 w-3" />
                        <span className="truncate">{stop.address}</span>
                      </p>
                    )}
                  </div>
                  {stop.crowd_risk >= 0.7 && (
                    <span className="shrink-0 rounded-full bg-amber-50 px-2 py-1 text-[11px] font-medium text-amber-700">
                      可能拥挤
                    </span>
                  )}
                </div>
                {stop.stop_reason && (
                  <p className="mt-2 text-xs leading-relaxed text-slate-600">
                    {stop.stop_reason}
                  </p>
                )}
              </div>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
};
