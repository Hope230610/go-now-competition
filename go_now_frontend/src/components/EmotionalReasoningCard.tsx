import React from 'react';
import { motion } from 'motion/react';
import type { ExplainabilityData } from '../services/apiService';
import { Lightbulb, Target, MapPin, Shield, ArrowRightLeft } from 'lucide-react';

interface EmotionalReasoningCardProps {
  explainability: ExplainabilityData;
}

const sections = [
  { key: 'psychological_need' as const, icon: Lightbulb, label: '你现在可能需要' },
  { key: 'behavior_goal' as const, icon: Target, label: '帮助你' },
  { key: 'why_this_scene' as const, icon: MapPin, label: '推荐这里因为' },
  { key: 'why_low_pressure' as const, icon: Shield, label: '不会给你压力' },
  { key: 'expected_emotional_shift' as const, icon: ArrowRightLeft, label: '希望' },
];

export const EmotionalReasoningCard: React.FC<EmotionalReasoningCardProps> = ({ explainability }) => {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className="bg-slate-50 rounded-3xl p-5 border border-slate-100"
    >
      <p className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3">
        AI 思考过程
      </p>
      <div className="space-y-3">
        {sections.map(({ key, icon: Icon, label }) => {
          const value = explainability[key];
          if (!value) return null;
          return (
            <div key={key} className="flex gap-3 items-start">
              <div className="w-6 h-6 rounded-full bg-white shadow-sm flex items-center justify-center flex-shrink-0 mt-0.5">
                <Icon size={12} className="text-slate-500" />
              </div>
              <div className="min-w-0">
                <p className="text-[10px] font-medium text-slate-400 uppercase tracking-wider">{label}</p>
                <p className="text-slate-600 text-sm leading-relaxed">{value}</p>
              </div>
            </div>
          );
        })}
      </div>
    </motion.div>
  );
};
