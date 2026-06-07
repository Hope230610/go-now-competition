import React from 'react';
import { motion } from 'motion/react';

export const HeroSection: React.FC = () => {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="space-y-3"
    >
      <h2 className="text-[36px] font-bold text-slate-800 leading-tight">
        今天想去哪待会？
      </h2>
      <p className="text-base text-slate-500 leading-relaxed">
        把现在的状态告诉我<br />
        我帮你减少一点决定压力
      </p>
    </motion.div>
  );
};
