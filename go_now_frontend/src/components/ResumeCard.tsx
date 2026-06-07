import React from 'react';
import { motion } from 'motion/react';
import { MapPin, Clock, ArrowRight, X } from 'lucide-react';

export interface ReentrySession {
  session_id: string;
  action_state: string;
  place_name: string | null;
  place_id: string | null;
  resume_priority: string;
  priority_score: number;
  pending_intervention: string | null;
  intervention_copy: string | null;
  minutes_since_last_activity: number;
  navigation_opened_at: string | null;
}

interface ResumeCardProps {
  sessions: ReentrySession[];
  onResume: (sessionId: string, actionState: string) => void;
  onDismiss: (sessionId: string) => void;
}

function formatTime(minutes: number): string {
  if (minutes < 60) return `${minutes}分钟`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}小时`;
  const days = Math.floor(hours / 24);
  return `${days}天`;
}

function getPriorityLabel(priority: string): string {
  const labels: Record<string, string> = {
    P0: '需要反馈',
    P1: '待确认',
    P2: '可继续',
  };
  return labels[priority] || '可继续';
}

function getStateLabel(state: string): string {
  const labels: Record<string, string> = {
    NAVIGATING: '准备出发',
    DEPARTED: '已出发',
    ARRIVED: '已到达',
  };
  return labels[state] || state;
}

export const ResumeCard: React.FC<ResumeCardProps> = ({
  sessions,
  onResume,
  onDismiss,
}) => {
  if (sessions.length === 0) return null;

  const topSession = sessions[0];
  const interventionText = topSession.intervention_copy || getResumeText(topSession);

  return (
    <motion.div
      initial={{ opacity: 0, y: -10 }}
      animate={{ opacity: 1, y: 0 }}
      className="bg-gradient-to-br from-amber-50 to-orange-50 border border-amber-100/60 rounded-3xl p-5 space-y-3"
    >
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium px-2 py-0.5 bg-amber-100 text-amber-700 rounded-full">
            {getPriorityLabel(topSession.resume_priority)}
          </span>
          <span className="text-xs text-slate-400">
            {formatTime(topSession.minutes_since_last_activity)}前
          </span>
        </div>
        <button
          onClick={() => onDismiss(topSession.session_id)}
          className="text-slate-300 hover:text-slate-500 transition-colors p-1"
        >
          <X size={14} />
        </button>
      </div>

      <p className="text-slate-700 text-sm leading-relaxed">
        {interventionText}
      </p>

      <div className="flex items-center gap-2">
        {topSession.place_name && (
          <div className="flex items-center gap-1 text-xs text-slate-400">
            <MapPin size={12} />
            <span>{topSession.place_name}</span>
          </div>
        )}
      </div>

      <div className="flex gap-2 pt-1">
        <button
          onClick={() => onResume(topSession.session_id, topSession.action_state)}
          className="flex-1 flex items-center justify-center gap-2 py-2.5 bg-white rounded-2xl text-sm font-medium text-slate-700 hover:bg-amber-50 hover:text-amber-700 transition-colors border border-slate-100"
        >
          <ArrowRight size={14} />
          {getResumeActionText(topSession)}
        </button>
        <button
          onClick={() => onDismiss(topSession.session_id)}
          className="px-4 py-2.5 bg-white/60 rounded-2xl text-sm text-slate-400 hover:text-slate-600 hover:bg-white transition-colors"
        >
          不了
        </button>
      </div>

      {sessions.length > 1 && (
        <p className="text-xs text-slate-300 text-center">
          还有{sessions.length - 1}个未完成的出行
        </p>
      )}
    </motion.div>
  );
};

function getResumeText(session: ReentrySession): string {
  const place = session.place_name || '上次的地方';

  switch (session.action_state) {
    case 'NAVIGATING':
      return `上次你说想去${place}，准备好了吗？`;
    case 'DEPARTED':
      return `上次出发去${place}，后来怎么样了？`;
    case 'ARRIVED':
      return `上次去${place}，现在感觉怎么样？想说说吗？`;
    default:
      return `上次关于${place}的出行还没结束。`;
  }
}

function getResumeActionText(session: ReentrySession): string {
  switch (session.action_state) {
    case 'NAVIGATING':
      return '继续出发';
    case 'DEPARTED':
      return '确认到达';
    case 'ARRIVED':
      return '说说感受';
    default:
      return '去看看';
  }
}