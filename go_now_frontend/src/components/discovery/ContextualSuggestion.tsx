import React from 'react';
import { ContextualSuggestion as SuggestionType } from '../../services/apiService';

interface Props {
  suggestion: SuggestionType;
}

export const ContextualSuggestion: React.FC<Props> = ({ suggestion }) => {
  return (
    <div className="px-4 py-3 bg-slate-50 rounded-2xl">
      <p className="text-sm text-slate-400 italic leading-relaxed">
        {suggestion.text}
      </p>
    </div>
  );
};
