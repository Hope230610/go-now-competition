import React from 'react';
import { AmbientMemory as AmbientMemoryType } from '../../services/apiService';

interface Props {
  memory: AmbientMemoryType;
}

export const AmbientMemory: React.FC<Props> = ({ memory }) => {
  return (
    <div className="px-4 py-3 bg-brand-soft/50 rounded-2xl">
      <p className="text-sm text-slate-500 leading-relaxed">
        {memory.narrative}
      </p>
    </div>
  );
};
