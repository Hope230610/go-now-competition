import React from 'react';
import { motion } from 'motion/react';
import { Sparkles } from 'lucide-react';

interface Props {
  onClick: () => void;
}

export const PrimaryCTA: React.FC<Props> = ({ onClick }) => {
  return (
    <motion.button
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      onClick={onClick}
      className="w-full h-[72px] bg-brand-primary text-white rounded-3xl text-xl font-bold shadow-xl shadow-brand-primary/20 flex items-center justify-center gap-3"
    >
      <Sparkles size={22} />
      帮我做决定
    </motion.button>
  );
};
