import React, { useEffect, useState } from 'react';
import { motion } from 'motion/react';
import {
  getUserProfile,
  getEncouragement,
  getMemoryTimeline,
  UserProfile,
  Encouragement,
  TimelineEntry as TimelineEntryType,
} from '../services/apiService';
import { MiniLineChart } from '../components/charts/MiniLineChart';
import { trackProfileOpen, trackEncouragementView } from '../services/eventService';
import {
  Heart,
  TrendingUp,
  TrendingDown,
  Minus,
  MapPin,
  Calendar,
  Flame,
  User,
  ChevronRight,
  Sparkles,
} from 'lucide-react';

const STATE_LABELS: Record<string, { label: string; color: string }> = {
  activated: { label: '活跃', color: 'text-green-600 bg-green-50' },
  exploratory: { label: '探索中', color: 'text-blue-600 bg-blue-50' },
  recovering: { label: '恢复中', color: 'text-amber-600 bg-amber-50' },
  resistant: { label: '犹豫中', color: 'text-orange-600 bg-orange-50' },
  frozen: { label: '静止', color: 'text-slate-600 bg-slate-50' },
  overloaded: { label: '疲惫', color: 'text-red-600 bg-red-50' },
  first_session: { label: '新用户', color: 'text-purple-600 bg-purple-50' },
};

const SIGNAL_LABELS: Record<string, string> = {
  quiet_space_preference: '安静空间',
  outdoor_affinity: '户外活动',
  exploration_tendency: '探索新地方',
  cultural_curiosity: '文化体验',
  social_openness: '社交场所',
  indoor_affinity: '室内空间',
  active_lifestyle: '运动健身',
};

const TREND_ICONS = {
  improving: TrendingUp,
  declining: TrendingDown,
  stable: Minus,
};

function aggregateByDay(entries: TimelineEntryType[]) {
  const dayMap = new Map<string, { count: number; satisfactions: number[] }>();

  for (const entry of entries) {
    const day = entry.date.slice(0, 10); // YYYY-MM-DD
    const existing = dayMap.get(day) || { count: 0, satisfactions: [] };
    existing.count += 1;
    if (entry.satisfaction) existing.satisfactions.push(entry.satisfaction);
    dayMap.set(day, existing);
  }

  const sorted = Array.from(dayMap.entries()).sort(([a], [b]) => a.localeCompare(b));

  return {
    frequency: sorted.map(([date, d]) => ({ date, value: d.count })),
    satisfaction: sorted
      .filter(([, d]) => d.satisfactions.length > 0)
      .map(([date, d]) => ({
        date,
        value: d.satisfactions.reduce((a, b) => a + b, 0) / d.satisfactions.length,
      })),
  };
}

export const Profile: React.FC = () => {
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [encouragement, setEncouragement] = useState<Encouragement | null>(null);
  const [timelineEntries, setTimelineEntries] = useState<TimelineEntryType[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    trackProfileOpen();
    const load = async () => {
      try {
        const [profileData, encouragementData, timelineData] = await Promise.allSettled([
          getUserProfile(),
          getEncouragement(),
          getMemoryTimeline(1, 30),
        ]);
        if (profileData.status === 'fulfilled') setProfile(profileData.value);
        if (encouragementData.status === 'fulfilled') setEncouragement(encouragementData.value);
        if (timelineData.status === 'fulfilled') setTimelineEntries(timelineData.value.entries);
      } catch (error) {
        console.error('Failed to load profile:', error);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  if (loading) {
    return (
      <div className="space-y-6 py-4">
        <div className="h-32 bg-slate-50 rounded-3xl animate-pulse" />
        <div className="h-24 bg-slate-50 rounded-3xl animate-pulse" />
        <div className="h-40 bg-slate-50 rounded-3xl animate-pulse" />
      </div>
    );
  }

  if (!profile) {
    return (
      <div className="h-[60vh] flex items-center justify-center">
        <p className="text-slate-400">加载失败，请稍后再试</p>
      </div>
    );
  }

  const TrendIcon = TREND_ICONS[profile.motivational_context.recent_emotion_trend as keyof typeof TREND_ICONS] || Minus;

  return (
    <div className="space-y-5 py-4">
      {/* Encouragement card — top prominence */}
      {encouragement && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="relative overflow-hidden bg-gradient-to-br from-brand-soft to-white rounded-3xl p-6 border border-brand-primary/10"
          onAnimationComplete={() => {
            setTimeout(() => trackEncouragementView(), 1000);
          }}
        >
          <Sparkles className="absolute top-3 right-3 text-brand-primary/20" size={24} />
          <p className="text-lg font-medium text-slate-800 leading-relaxed">
            {encouragement.message}
          </p>
          <p className="text-xs text-slate-400 mt-2">来自你的出行伙伴</p>
        </motion.div>
      )}

      {/* Cold start guide */}
      {profile.cold_start ? (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
          className="bg-slate-50 rounded-3xl p-8 text-center space-y-4"
        >
          <div className="text-4xl">🌱</div>
          <h3 className="text-lg font-bold text-slate-700">欢迎来到你的空间</h3>
          <p className="text-sm text-slate-500 leading-relaxed">
            多出门走走，我会慢慢了解你的喜好和节奏。每一次出行都会让我更好地陪伴你。
          </p>
        </motion.div>
      ) : (
        <>
          {/* Stats overview */}
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
            className="grid grid-cols-3 gap-3"
          >
            <div className="bg-slate-50 rounded-2xl p-4 text-center">
              <p className="text-2xl font-extrabold text-slate-800">
                {profile.summary_stats.total_outings}
              </p>
              <p className="text-xs text-slate-400 mt-1">出行次数</p>
            </div>
            <div className="bg-slate-50 rounded-2xl p-4 text-center">
              <div className="flex items-center justify-center gap-1">
                <Flame size={16} className="text-orange-500" />
                <p className="text-2xl font-extrabold text-slate-800">
                  {profile.summary_stats.streak_days}
                </p>
              </div>
              <p className="text-xs text-slate-400 mt-1">连续天数</p>
            </div>
            <div className="bg-slate-50 rounded-2xl p-4 text-center">
              <p className="text-2xl font-extrabold text-slate-800">
                {profile.summary_stats.avg_satisfaction
                  ? profile.summary_stats.avg_satisfaction.toFixed(1)
                  : '—'}
              </p>
              <p className="text-xs text-slate-400 mt-1">平均满意度</p>
            </div>
          </motion.div>

          {/* Behavior state */}
          {profile.behavior_state && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.15 }}
              className="bg-white rounded-3xl border border-slate-100 p-5 space-y-3"
            >
              <h3 className="text-sm font-bold text-slate-700 flex items-center gap-2">
                <User size={14} />
                当前状态
              </h3>
              <div className="flex items-center gap-3">
                <span
                  className={`px-3 py-1 rounded-full text-xs font-medium ${
                    STATE_LABELS[profile.behavior_state.current_state]?.color || 'text-slate-600 bg-slate-50'
                  }`}
                >
                  {STATE_LABELS[profile.behavior_state.current_state]?.label || profile.behavior_state.current_state}
                </span>
                <div className="flex items-center gap-1 text-xs text-slate-400">
                  <TrendIcon size={12} />
                  <span>
                    {profile.motivational_context.recent_emotion_trend === 'improving'
                      ? '趋势向好'
                      : profile.motivational_context.recent_emotion_trend === 'declining'
                        ? '需要关注'
                        : '状态稳定'}
                  </span>
                </div>
              </div>
              {/* Momentum bar */}
              <div className="space-y-1">
                <div className="flex justify-between text-xs text-slate-400">
                  <span>动力指数</span>
                  <span>{Math.round((profile.behavior_state.momentum + 1) * 50)}%</span>
                </div>
                <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: `${(profile.behavior_state.momentum + 1) * 50}%` }}
                    transition={{ duration: 0.8, delay: 0.3 }}
                    className={`h-full rounded-full ${
                      profile.behavior_state.momentum > 0 ? 'bg-green-400' : 'bg-amber-400'
                    }`}
                  />
                </div>
              </div>
            </motion.div>
          )}

          {/* Preferences */}
          {profile.preferences.length > 0 && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.2 }}
              className="bg-white rounded-3xl border border-slate-100 p-5 space-y-3"
            >
              <h3 className="text-sm font-bold text-slate-700 flex items-center gap-2">
                <MapPin size={14} />
                偏好空间
              </h3>
              <div className="space-y-2">
                {profile.preferences.map((pref) => (
                  <div key={pref.signal_key} className="flex items-center gap-3">
                    <span className="text-sm text-slate-600 w-24">
                      {SIGNAL_LABELS[pref.signal_key] || pref.signal_key}
                    </span>
                    <div className="flex-1 h-2 bg-slate-100 rounded-full overflow-hidden">
                      <motion.div
                        initial={{ width: 0 }}
                        animate={{ width: `${pref.value * 100}%` }}
                        transition={{ duration: 0.6, delay: 0.3 }}
                        className="h-full bg-brand-primary/60 rounded-full"
                      />
                    </div>
                    <span className="text-xs text-slate-400 w-10 text-right">
                      {Math.round(pref.value * 100)}%
                    </span>
                  </div>
                ))}
              </div>
            </motion.div>
          )}

          {/* Recovery index */}
          {profile.recovery && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.25 }}
              className="bg-white rounded-3xl border border-slate-100 p-5 space-y-3"
            >
              <h3 className="text-sm font-bold text-slate-700 flex items-center gap-2">
                <Heart size={14} />
                恢复指数
              </h3>
              <div className="flex items-center gap-4">
                <div className="relative w-16 h-16">
                  <svg className="w-16 h-16 -rotate-90" viewBox="0 0 64 64">
                    <circle
                      cx="32" cy="32" r="28"
                      fill="none" stroke="#f1f5f9" strokeWidth="6"
                    />
                    <motion.circle
                      cx="32" cy="32" r="28"
                      fill="none" stroke="#FF5D3D" strokeWidth="6"
                      strokeLinecap="round"
                      strokeDasharray={`${2 * Math.PI * 28}`}
                      initial={{ strokeDashoffset: 2 * Math.PI * 28 }}
                      animate={{ strokeDashoffset: 2 * Math.PI * 28 * (1 - profile.recovery.resilience_score) }}
                      transition={{ duration: 1, delay: 0.4 }}
                    />
                  </svg>
                  <span className="absolute inset-0 flex items-center justify-center text-sm font-bold text-slate-800">
                    {Math.round(profile.recovery.resilience_score * 100)}%
                  </span>
                </div>
                <div className="space-y-1 text-sm">
                  <p className="text-slate-600">
                    恢复速度: {profile.recovery.recovery_velocity > 0 ? '在变好' : '需要时间'}
                  </p>
                  <p className="text-slate-400 text-xs">
                    最长稳定期: {profile.recovery.stabilization_window} 次
                  </p>
                </div>
              </div>
            </motion.div>
          )}

          {/* Temporal patterns */}
          {profile.temporal && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.3 }}
              className="bg-white rounded-3xl border border-slate-100 p-5 space-y-3"
            >
              <h3 className="text-sm font-bold text-slate-700 flex items-center gap-2">
                <Calendar size={14} />
                出行规律
              </h3>
              <div className="space-y-2 text-sm">
                {profile.temporal.preferred_time_slots.length > 0 && (
                  <p className="text-slate-600">
                    偏好时段: {profile.temporal.preferred_time_slots.join('、')}
                  </p>
                )}
                {profile.temporal.preferred_days.length > 0 && (
                  <p className="text-slate-600">
                    偏好日期: {profile.temporal.preferred_days.join('、')}
                  </p>
                )}
                <p className="text-slate-400 text-xs">
                  平均每周 {profile.temporal.session_frequency.toFixed(1)} 次
                </p>
              </div>
            </motion.div>
          )}
        </>
      )}

      {/* Trend charts */}
      {!profile.cold_start && timelineEntries.length >= 3 && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3 }}
          className="bg-white rounded-3xl border border-slate-100 p-5 space-y-4"
        >
          <h3 className="text-sm font-bold text-slate-700 flex items-center gap-2">
            <TrendingUp size={14} />
            趋势
          </h3>
          {/* Outing frequency chart — count per day */}
          <MiniLineChart
            data={aggregateByDay(timelineEntries).frequency}
            label="出行频率"
            color="#4F46E5"
          />
          {/* Satisfaction trend */}
          {aggregateByDay(timelineEntries).satisfaction.length >= 2 && (
            <MiniLineChart
              data={aggregateByDay(timelineEntries).satisfaction}
              label="满意度趋势"
              color="#FF5D3D"
              minY={1}
              maxY={5}
            />
          )}
        </motion.div>
      )}

      {/* Account binding section */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.35 }}
        className="bg-white rounded-3xl border border-slate-100 p-5"
      >
        <button className="w-full flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-slate-100 rounded-full flex items-center justify-center">
              <User size={14} className="text-slate-500" />
            </div>
            <div className="text-left">
              <p className="text-sm font-medium text-slate-700">绑定手机号</p>
              <p className="text-xs text-slate-400">保护你的数据</p>
            </div>
          </div>
          <ChevronRight size={16} className="text-slate-300" />
        </button>
      </motion.div>
    </div>
  );
};
