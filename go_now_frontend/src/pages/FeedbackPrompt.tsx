import React from 'react';
import { motion } from 'motion/react';
import { PendingFeedbackContext } from '../services/apiService';

interface FeedbackPromptProps {
  feedback: PendingFeedbackContext;
  onSubmit: (wentOut: boolean, satisfaction?: number) => void;
}

export const FeedbackPrompt: React.FC<FeedbackPromptProps> = ({ feedback, onSubmit }) => {
  return (
    <motion.div
      initial={{ opacity: 0, y: -10 }}
      animate={{ opacity: 1, y: 0 }}
      className="bg-brand-soft border border-brand-primary/10 rounded-3xl p-6 space-y-4"
    >
      <p className="text-slate-700 font-medium text-sm">
        上次你去了{feedback.location_name || '推荐的地方'}，感觉怎么样？
      </p>
      <div className="flex gap-3">
        <button
          onClick={() => onSubmit(true, 5)}
          className="flex-1 py-3 bg-white rounded-2xl text-sm font-medium text-slate-700 hover:bg-green-50 hover:text-green-600 transition-colors border border-slate-100"
        >
          😊 很不错
        </button>
        <button
          onClick={() => onSubmit(true, 3)}
          className="flex-1 py-3 bg-white rounded-2xl text-sm font-medium text-slate-700 hover:bg-yellow-50 hover:text-yellow-600 transition-colors border border-slate-100"
        >
          😐 一般
        </button>
        <button
          onClick={() => onSubmit(false)}
          className="flex-1 py-3 bg-white rounded-2xl text-sm font-medium text-slate-700 hover:bg-red-50 hover:text-red-600 transition-colors border border-slate-100"
        >
          😒 没去
        </button>
      </div>
    </motion.div>
  );
};
