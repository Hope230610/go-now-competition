import React from 'react';
import { motion } from 'motion/react';
import { RoutePlanData } from '../../services/apiService';

interface RouteCompareViewProps {
  routes: RoutePlanData[];
  strategyLabels: string[];
}

const DIMENSIONS = [
  { key: 'emotion_fit', label: '情绪匹配', color: '#FF5D3D' },
  { key: 'preference_match', label: '偏好匹配', color: '#4F46E5' },
  { key: 'novelty', label: '新鲜感', color: '#f59e0b' },
  { key: 'distance_cost', label: '距离舒适', color: '#10b981' },
  { key: 'time_cost', label: '时间合理', color: '#0ea5e9' },
  { key: 'recovery_value', label: '恢复推进', color: '#fb7185' },
  { key: '_departure_probability', label: '出门概率', color: '#22c55e' },
];

export const RouteCompareView: React.FC<RouteCompareViewProps> = ({
  routes,
  strategyLabels,
}) => {
  if (routes.length < 2) return null;

  return (
    <motion.section
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className="rounded-3xl border border-slate-100 bg-white p-5 shadow-lg shadow-slate-200/30"
    >
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h3 className="text-sm font-bold text-slate-800">路线对比</h3>
          <p className="mt-1 text-xs text-slate-400">用于快速看出每条方案的取舍。</p>
        </div>
        <span className="rounded-full bg-slate-50 px-3 py-1 text-xs font-medium text-slate-500">
          {routes.length} 条
        </span>
      </div>

      <div className="space-y-3">
        {DIMENSIONS.map((dimension) => {
          const values = routes.map((route) => {
            if (dimension.key === '_departure_probability') {
              return route.departure_probability ?? 0.5;
            }
            return (route.route_score.breakdown as Record<string, number>)[dimension.key] ?? 0.5;
          });
          const maxValue = Math.max(...values);

          return (
            <div key={dimension.key}>
              <p className="mb-1.5 text-xs font-medium text-slate-400">{dimension.label}</p>
              <div className="flex gap-2">
                {routes.map((route, routeIndex) => {
                  const value = values[routeIndex];
                  const isHighlight =
                    value === maxValue && values.filter((item) => item === maxValue).length === 1;

                  return (
                    <div key={route.route_id} className="min-w-0 flex-1">
                      <div className="flex items-center gap-1.5">
                        <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100">
                          <motion.div
                            initial={{ width: 0 }}
                            animate={{ width: `${Math.round(value * 100)}%` }}
                            transition={{ duration: 0.5, delay: routeIndex * 0.08 }}
                            className="h-full rounded-full"
                            style={{
                              backgroundColor: isHighlight ? dimension.color : '#cbd5e1',
                            }}
                          />
                        </div>
                        <span
                          className={`w-7 text-right text-xs ${
                            isHighlight ? 'font-bold text-slate-800' : 'text-slate-400'
                          }`}
                        >
                          {Math.round(value * 100)}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>

      <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-3">
        {routes.map((route, index) => (
          <div key={route.route_id} className="flex items-center gap-1.5">
            <div
              className="h-2 w-2 rounded-full"
              style={{ backgroundColor: DIMENSIONS[index % DIMENSIONS.length].color }}
            />
            <span className="text-xs text-slate-500">
              {strategyLabels[index] || route.title}
            </span>
          </div>
        ))}
      </div>
    </motion.section>
  );
};
