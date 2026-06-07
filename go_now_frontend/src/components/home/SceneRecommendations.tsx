import React from 'react';
import { motion } from 'motion/react';

const SCENES = [
  { icon: "🌿", label: "河边散步" },
  { icon: "☕", label: "安静咖啡馆" },
  { icon: "📷", label: "看日落" },
];

export const SceneRecommendations: React.FC = () => {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.3 }}
      className="space-y-4 pt-4"
    >
      <h3 className="text-sm font-semibold text-slate-400">最近适合</h3>
      <div className="space-y-3">
        {SCENES.map((scene) => (
          <div
            key={scene.label}
            className="flex items-center gap-4 p-4 bg-slate-50 rounded-2xl"
          >
            <span className="text-xl">{scene.icon}</span>
            <span className="text-sm font-medium text-slate-700">{scene.label}</span>
          </div>
        ))}
      </div>
    </motion.div>
  );
};
