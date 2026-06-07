import React, { useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { useAppStore } from '../store/useAppStore';
import { useNavigate } from 'react-router-dom';
import { Loader2, CheckCircle2 } from 'lucide-react';

export const Analysis: React.FC = () => {
  const { isAnalyzing, emotionAnalysis } = useAppStore();
  const navigate = useNavigate();
  const [step, setStep] = useState(0);

  const steps = [
    "正在感知你的情绪...",
    "分析心理需求空间...",
    "寻找最合拍的去处...",
    "正在生成出发指引..."
  ];

  useEffect(() => {
    if (!isAnalyzing && emotionAnalysis) {
      const timer = setTimeout(() => navigate('/result'), 1000);
      return () => clearTimeout(timer);
    }
  }, [isAnalyzing, emotionAnalysis, navigate]);

  useEffect(() => {
    const timer = setInterval(() => {
      setStep(prev => (prev < steps.length - 1 ? prev + 1 : prev));
    }, 1500);
    return () => clearInterval(timer);
  }, []);

  return (
    <div className="h-[60vh] flex flex-col items-center justify-center space-y-12">
      <div className="relative">
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ duration: 4, repeat: Infinity, ease: "linear" }}
          className="w-48 h-48 border-4 border-dashed border-slate-100 rounded-full"
        />
        <motion.div
           animate={{ scale: [1, 1.1, 1] }}
           transition={{ duration: 2, repeat: Infinity }}
           className="absolute inset-0 flex items-center justify-center"
        >
          <div className="w-32 h-32 bg-brand-primary/5 rounded-full flex items-center justify-center">
            {isAnalyzing ? (
              <Loader2 className="text-brand-primary animate-spin" size={40} />
            ) : (
              <CheckCircle2 className="text-green-500" size={40} />
            )}
          </div>
        </motion.div>
      </div>

      <div className="text-center space-y-4">
        <AnimatePresence mode="wait">
          <motion.p
            key={step}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="text-lg font-bold text-slate-800"
          >
            {steps[step]}
          </motion.p>
        </AnimatePresence>
        <p className="text-slate-400 text-sm">
          深呼吸，精彩即将呈现
        </p>
      </div>

      {emotionAnalysis && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="bg-brand-soft px-6 py-3 rounded-full flex items-center gap-2"
        >
          <span className="text-xl">✨</span>
          <span className="text-brand-primary font-bold">已识别：{emotionAnalysis.primary_emotion}</span>
        </motion.div>
      )}
    </div>
  );
};
