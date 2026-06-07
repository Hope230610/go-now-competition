import React, { useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Footprints,
  MapPin,
  Navigation,
  Play,
  ShieldCheck,
  ThumbsDown,
  ThumbsUp,
  XCircle,
} from 'lucide-react';
import { RoutePlanData, submitRouteFeedback } from '../../services/apiService';
import { RouteSessionState } from '../../store/useAppStore';
import { RouteMap } from './RouteMap';
import { RouteTimeline } from './RouteTimeline';

interface RouteCardProps {
  route: RoutePlanData;
  index: number;
  isExpanded: boolean;
  onToggle: () => void;
  onAdjust?: (routeId: string, adjustmentType: string) => void;
  isAdjusting?: boolean;
  strategyLabel?: string;
  departureTime?: string;
  routeSession?: RouteSessionState | null;
  onStartRoute?: (route: RoutePlanData) => void;
  onArriveAtStop?: (stopIndex: number) => void;
  onCompleteRoute?: () => void;
  onAbandonRoute?: () => void;
  onEliminateStop?: (routeId: string, placeId: string) => void;
}

const STRATEGY_STYLES: Record<string, string> = {
  恢复优先: 'bg-brand-soft text-brand-primary',
  探索优先: 'bg-indigo-50 text-indigo-600',
  效率优先: 'bg-slate-100 text-slate-700',
  偏好优先: 'bg-violet-50 text-violet-600',
  品质优先: 'bg-emerald-50 text-emerald-700',
  美食优先: 'bg-orange-50 text-orange-700',
  性价比优先: 'bg-teal-50 text-teal-700',
};

const CONSTRAINT_LABELS: Record<string, string> = {
  time: '时间',
  walking: '步行',
  queue: '排队',
  budget: '预算',
  preference: '偏好',
};

function formatDistance(meters: number): string {
  if (meters >= 1000) return `${(meters / 1000).toFixed(1)} km`;
  return `${Math.round(meters)} m`;
}

function formatTime(minutes: number): string {
  if (minutes >= 60) {
    const hours = Math.floor(minutes / 60);
    const mins = minutes % 60;
    return mins > 0 ? `${hours}小时${mins}分钟` : `${hours}小时`;
  }
  return `${minutes}分钟`;
}

function routeSourceLabel(route: RoutePlanData): string {
  if (route.reality_verified || route.execution_level === 'amap_verified') {
    return '高德已验证';
  }
  if (route.degraded || route.execution_level === 'local_estimated') {
    return '本地估算';
  }
  return '路线可执行';
}

function getReadableValue(value: unknown): string {
  if (value == null) return '';
  if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') {
    return String(value);
  }
  if (Array.isArray(value)) return value.map(getReadableValue).filter(Boolean).join('、');
  if (typeof value === 'object') {
    const record = value as Record<string, unknown>;
    return getReadableValue(record.reason ?? record.description ?? record.label ?? record.value);
  }
  return '';
}

function tradeoffTitle(tradeoff: Record<string, unknown>, index: number): string {
  return getReadableValue(
    tradeoff.label ?? tradeoff.dimension ?? tradeoff.type ?? tradeoff.title,
  ) || `取舍 ${index + 1}`;
}

function tradeoffDescription(tradeoff: Record<string, unknown>): string {
  return getReadableValue(
    tradeoff.reason ?? tradeoff.description ?? tradeoff.note ?? tradeoff.value,
  );
}

function constraintRecord(value: unknown): Record<string, unknown> {
  if (value && typeof value === 'object' && !Array.isArray(value)) {
    return value as Record<string, unknown>;
  }
  return {};
}

export const RouteCard: React.FC<RouteCardProps> = ({
  route,
  index,
  isExpanded,
  onToggle,
  onAdjust,
  isAdjusting,
  strategyLabel,
  departureTime,
  routeSession,
  onStartRoute,
  onArriveAtStop,
  onCompleteRoute,
  onAbandonRoute,
  onEliminateStop,
}) => {
  const [showAbandonConfirm, setShowAbandonConfirm] = useState(false);
  const [feedbackGiven, setFeedbackGiven] = useState<'liked' | 'disliked' | null>(null);
  const [showFeedbackToast, setShowFeedbackToast] = useState(false);

  const isActive = routeSession?.routeId === route.route_id && routeSession.status === 'started';
  const isCompleted = routeSession?.routeId === route.route_id && routeSession.status === 'completed';
  const isAbandoned = routeSession?.routeId === route.route_id && routeSession.status === 'abandoned';
  const scorePercent = Math.round(route.route_score.final_score * 100);
  const effectiveLabel = route.tradeoff?.route_label || strategyLabel || (index === 0 ? '恢复优先' : '备选路线');
  const strategyStyle = STRATEGY_STYLES[effectiveLabel] || 'bg-slate-100 text-slate-600';
  const constraints = Object.entries(route.constraint_satisfaction || {}).slice(0, 4);
  const whyList = route.why_this_route?.slice(0, isExpanded ? 4 : 2) || [];
  const sourceIsVerified = route.reality_verified || route.execution_level === 'amap_verified';
  const currentStop = isActive ? route.stops[routeSession.currentStopIndex] : null;

  const handleFeedback = async (action: 'liked' | 'disliked') => {
    if (feedbackGiven) return;
    setFeedbackGiven(action);
    setShowFeedbackToast(true);
    try {
      await submitRouteFeedback(route.route_id, action);
    } catch (err) {
      console.error('Feedback submission failed:', err);
    }
    setTimeout(() => setShowFeedbackToast(false), 2000);
  };

  return (
    <motion.article
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.08 }}
      className="overflow-hidden rounded-[32px] border border-slate-100 bg-white shadow-xl shadow-slate-200/40"
    >
      <div className="p-6">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0 flex-1">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <span className={`rounded-full px-2.5 py-1 text-xs font-bold ${strategyStyle}`}>
                {effectiveLabel}
              </span>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-medium ${
                  sourceIsVerified
                    ? 'bg-emerald-50 text-emerald-700'
                    : 'bg-amber-50 text-amber-700'
                }`}
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                {routeSourceLabel(route)}
              </span>
            </div>
            <h3 className="text-xl font-extrabold leading-tight text-slate-900">
              {route.title}
            </h3>
            {(route.tradeoff?.explanation || route.route_score.explanation.overall_summary) && (
              <p className="mt-2 text-sm leading-relaxed text-slate-500">
                {route.tradeoff?.explanation || route.route_score.explanation.overall_summary}
              </p>
            )}
          </div>
          <div className="shrink-0 text-right">
            <p className="text-3xl font-extrabold text-slate-900">{scorePercent}</p>
            <p className="text-[11px] font-medium text-slate-400">匹配度</p>
          </div>
        </div>

        <div className="mt-5 grid grid-cols-3 gap-2">
          <div className="rounded-2xl bg-slate-50 px-3 py-3">
            <Clock className="mb-1 h-4 w-4 text-slate-400" />
            <p className="text-sm font-bold text-slate-800">
              {formatTime(route.estimated_total_minutes)}
            </p>
            <p className="text-[11px] text-slate-400">总耗时</p>
          </div>
          <div className="rounded-2xl bg-slate-50 px-3 py-3">
            <Footprints className="mb-1 h-4 w-4 text-slate-400" />
            <p className="text-sm font-bold text-slate-800">
              {formatDistance(route.total_distance_meters)}
            </p>
            <p className="text-[11px] text-slate-400">步行距离</p>
          </div>
          <div className="rounded-2xl bg-slate-50 px-3 py-3">
            <MapPin className="mb-1 h-4 w-4 text-slate-400" />
            <p className="text-sm font-bold text-slate-800">{route.stops.length} 站</p>
            <p className="text-[11px] text-slate-400">真实地点</p>
          </div>
        </div>

        {whyList.length > 0 && (
          <div className="mt-5 space-y-2">
            {whyList.map((reason, reasonIndex) => (
              <p
                key={`${reason}-${reasonIndex}`}
                className="rounded-2xl bg-brand-soft/70 px-4 py-3 text-sm leading-relaxed text-slate-700"
              >
                {reason}
              </p>
            ))}
          </div>
        )}

        {route.risk_notes.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2">
            {route.risk_notes.slice(0, 3).map((note, noteIndex) => (
              <span
                key={`${note}-${noteIndex}`}
                className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-700"
              >
                <AlertTriangle className="h-3.5 w-3.5" />
                {note}
              </span>
            ))}
          </div>
        )}

        <button
          onClick={onToggle}
          className="mt-5 flex w-full items-center justify-center gap-2 rounded-2xl bg-slate-100 py-3 text-sm font-bold text-slate-700 transition-colors hover:bg-slate-200"
        >
          {isExpanded ? (
            <>
              <ChevronUp className="h-4 w-4" />
              收起路线细节
            </>
          ) : (
            <>
              <ChevronDown className="h-4 w-4" />
              查看完整路线
            </>
          )}
        </button>
      </div>

      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.26 }}
            className="overflow-hidden"
          >
            <div className="border-t border-slate-100 px-6 pb-6 pt-5">
              <RouteTimeline
                stops={route.stops}
                legs={route.legs}
                departureTime={departureTime}
                totalMinutes={route.estimated_total_minutes}
                routeScore={route.route_score.final_score}
              />

              <div className="mt-2 overflow-hidden rounded-3xl border border-slate-100">
                <RouteMap stops={route.stops} />
              </div>

              {constraints.length > 0 && (
                <section className="mt-5">
                  <h4 className="text-sm font-bold text-slate-800">约束检查</h4>
                  <div className="mt-3 grid grid-cols-2 gap-2">
                    {constraints.map(([key, rawValue]) => {
                      const value = constraintRecord(rawValue);
                      const satisfied = value.satisfied !== false;
                      const label = CONSTRAINT_LABELS[key] || key;
                      const detail = getReadableValue(value.reason ?? value.summary ?? value.actual);
                      return (
                        <div key={key} className="rounded-2xl bg-slate-50 px-3 py-3">
                          <div className="flex items-center gap-1.5">
                            <CheckCircle2
                              className={`h-4 w-4 ${
                                satisfied ? 'text-emerald-600' : 'text-amber-600'
                              }`}
                            />
                            <span className="text-sm font-bold text-slate-700">{label}</span>
                          </div>
                          <p className="mt-1 text-xs text-slate-400">
                            {satisfied ? '已满足' : '需要取舍'}
                            {detail ? ` · ${detail}` : ''}
                          </p>
                        </div>
                      );
                    })}
                  </div>
                </section>
              )}

              {(route.tradeoffs?.length > 0 || route.tradeoff) && (
                <section className="mt-5">
                  <h4 className="text-sm font-bold text-slate-800">路线取舍</h4>
                  <div className="mt-3 space-y-2">
                    {route.tradeoff?.gains?.slice(0, 2).map((tag) => (
                      <div key={`gain-${tag.label}`} className="rounded-2xl bg-emerald-50 px-4 py-3">
                        <p className="text-sm font-bold text-emerald-800">{tag.label}</p>
                        <p className="text-xs text-emerald-700/70">这条路线优先保留的收益</p>
                      </div>
                    ))}
                    {route.tradeoff?.sacrifices?.slice(0, 2).map((tag) => (
                      <div key={`sacrifice-${tag.label}`} className="rounded-2xl bg-amber-50 px-4 py-3">
                        <p className="text-sm font-bold text-amber-800">{tag.label}</p>
                        <p className="text-xs text-amber-700/70">系统已经标出的取舍点</p>
                      </div>
                    ))}
                    {route.tradeoffs?.slice(0, 3).map((tradeoff, tradeoffIndex) => (
                      <div
                        key={`tradeoff-${tradeoffIndex}`}
                        className="rounded-2xl bg-slate-50 px-4 py-3"
                      >
                        <p className="text-sm font-bold text-slate-700">
                          {tradeoffTitle(tradeoff, tradeoffIndex)}
                        </p>
                        {tradeoffDescription(tradeoff) && (
                          <p className="mt-1 text-xs leading-relaxed text-slate-500">
                            {tradeoffDescription(tradeoff)}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {onAdjust && !isActive && !isCompleted && !isAbandoned && (
                <div className="mt-5 grid grid-cols-2 gap-2">
                  {[
                    { type: 'less_walking', label: '少走路' },
                    { type: 'less_queuing', label: '少排队' },
                    { type: 'food_priority', label: '美食优先' },
                    { type: 'relaxation_priority', label: '放松优先' },
                  ].map((adjustment) => (
                    <button
                      key={adjustment.type}
                      onClick={() => onAdjust(route.route_id, adjustment.type)}
                      disabled={isAdjusting}
                      className="rounded-2xl bg-slate-50 px-3 py-3 text-sm font-bold text-slate-600 transition-colors hover:bg-slate-100 disabled:opacity-50"
                    >
                      {isAdjusting ? '调整中...' : adjustment.label}
                    </button>
                  ))}
                </div>
              )}

              <div className="mt-5 border-t border-slate-100 pt-5">
                {isCompleted && (
                  <div className="flex items-center gap-2 rounded-2xl bg-emerald-50 px-4 py-3">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    <span className="text-sm font-bold text-emerald-700">路线已完成</span>
                  </div>
                )}

                {isAbandoned && (
                  <div className="flex items-center gap-2 rounded-2xl bg-slate-100 px-4 py-3">
                    <XCircle className="h-4 w-4 text-slate-500" />
                    <span className="text-sm font-bold text-slate-500">路线已放弃</span>
                  </div>
                )}

                {isActive && (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between gap-3">
                      <div className="flex items-center gap-2">
                        <Navigation className="h-4 w-4 text-brand-primary" />
                        <span className="text-sm font-bold text-slate-800">
                          正在执行第 {routeSession.currentStopIndex + 1}/{route.stops.length} 站
                        </span>
                      </div>
                      <span className="text-xs text-slate-400">
                        已到 {routeSession.visitedStops.length} 站
                      </span>
                    </div>

                    {currentStop && (
                      <div className="rounded-3xl bg-brand-soft px-5 py-4">
                        <p className="text-sm font-bold text-slate-900">{currentStop.place_name}</p>
                        <p className="mt-1 text-xs leading-relaxed text-slate-500">
                          {currentStop.stop_reason}
                        </p>
                        {onArriveAtStop && (
                          <button
                            onClick={() => onArriveAtStop(routeSession.currentStopIndex)}
                            className="mt-3 w-full rounded-2xl bg-brand-primary py-3 text-sm font-bold text-white shadow-lg shadow-brand-primary/20"
                          >
                            我已到达这一站
                          </button>
                        )}
                      </div>
                    )}

                    <div className="flex gap-2">
                      {onCompleteRoute && (
                        <button
                          onClick={onCompleteRoute}
                          className="flex-1 rounded-2xl bg-slate-900 py-3 text-sm font-bold text-white"
                        >
                          完成路线
                        </button>
                      )}
                      {onAbandonRoute && (
                        <button
                          onClick={() => setShowAbandonConfirm(true)}
                          className="rounded-2xl bg-slate-100 px-5 py-3 text-sm font-bold text-slate-500"
                        >
                          放弃
                        </button>
                      )}
                    </div>

                    <AnimatePresence>
                      {showAbandonConfirm && (
                        <motion.div
                          initial={{ opacity: 0, height: 0 }}
                          animate={{ opacity: 1, height: 'auto' }}
                          exit={{ opacity: 0, height: 0 }}
                          className="overflow-hidden"
                        >
                          <div className="rounded-2xl bg-slate-50 p-4">
                            <p className="mb-3 text-sm font-medium text-slate-600">
                              确定要放弃这条路线吗？
                            </p>
                            <div className="flex gap-2">
                              <button
                                onClick={() => {
                                  onAbandonRoute?.();
                                  setShowAbandonConfirm(false);
                                }}
                                className="flex-1 rounded-xl bg-slate-200 py-2 text-xs font-bold text-slate-700"
                              >
                                确定放弃
                              </button>
                              <button
                                onClick={() => setShowAbandonConfirm(false)}
                                className="flex-1 rounded-xl bg-white py-2 text-xs font-bold text-slate-500"
                              >
                                继续路线
                              </button>
                            </div>
                          </div>
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </div>
                )}

                {!isActive && !isCompleted && !isAbandoned && onStartRoute && (
                  <button
                    onClick={() => onStartRoute(route)}
                    className="flex w-full items-center justify-center gap-2 rounded-3xl bg-slate-900 py-4 text-base font-black text-white shadow-xl shadow-slate-900/20"
                  >
                    <Play className="h-5 w-5" />
                    开始这条路线
                  </button>
                )}

                {!isActive && !isCompleted && !isAbandoned && (
                  <div className="mt-4 flex items-center gap-3">
                    <button
                      onClick={() => handleFeedback('liked')}
                      disabled={feedbackGiven !== null}
                      className={`flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium transition-colors ${
                        feedbackGiven === 'liked'
                          ? 'bg-green-50 text-green-600'
                          : 'bg-slate-50 text-slate-400 hover:text-green-600'
                      } disabled:cursor-not-allowed`}
                    >
                      <ThumbsUp className="h-3.5 w-3.5" />
                      适合我
                    </button>
                    <button
                      onClick={() => handleFeedback('disliked')}
                      disabled={feedbackGiven !== null}
                      className={`flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium transition-colors ${
                        feedbackGiven === 'disliked'
                          ? 'bg-red-50 text-red-600'
                          : 'bg-slate-50 text-slate-400 hover:text-red-600'
                      } disabled:cursor-not-allowed`}
                    >
                      <ThumbsDown className="h-3.5 w-3.5" />
                      不合适
                    </button>
                    {showFeedbackToast && (
                      <span className="text-xs font-medium text-brand-primary">已记录反馈</span>
                    )}
                  </div>
                )}

                {onEliminateStop && !isActive && route.stops.length > 1 && (
                  <div className="mt-5">
                    <p className="mb-2 text-xs font-medium text-slate-400">不想去某一站？</p>
                    <div className="flex flex-wrap gap-2">
                      {route.stops.slice(0, 4).map((stop) => (
                        <button
                          key={stop.place_id}
                          onClick={() => onEliminateStop(route.route_id, String(stop.place_id))}
                          className="rounded-full bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-500 hover:bg-slate-100"
                        >
                          移除 {stop.place_name}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.article>
  );
};
