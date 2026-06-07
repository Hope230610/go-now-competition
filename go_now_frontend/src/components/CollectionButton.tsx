import React, { useState } from 'react';
import { Bookmark, BookmarkCheck } from 'lucide-react';
import { useAppStore } from '../store/useAppStore';
import { createCollection, deleteCollection } from '../services/apiService';

interface CollectionButtonProps {
  placeId: string;
  sessionId?: string | null;
  size?: 'sm' | 'md';
  className?: string;
}

export const CollectionButton: React.FC<CollectionButtonProps> = ({
  placeId,
  sessionId,
  size = 'md',
  className = '',
}) => {
  const { isCollected, addCollection, removeCollection } = useAppStore();
  const collected = isCollected(placeId);
  const [loading, setLoading] = useState(false);

  if (!sessionId) return null;

  const iconSize = size === 'sm' ? 16 : 20;

  const handleToggle = async (e: React.MouseEvent) => {
    e.stopPropagation();
    if (loading || !sessionId) return;

    setLoading(true);
    try {
      if (collected) {
        await deleteCollection(sessionId, placeId);
        removeCollection(placeId);
      } else {
        const result = await createCollection(sessionId, placeId);
        addCollection(result);
      }
    } catch {
      // Silent fail — collection is observational
    } finally {
      setLoading(false);
    }
  };

  return (
    <button
      onClick={handleToggle}
      disabled={loading || !sessionId}
      className={`p-1.5 rounded-full transition-colors ${
        collected
          ? 'text-amber-500 hover:text-amber-600'
          : 'text-slate-300 hover:text-slate-500'
      } ${loading ? 'opacity-50' : ''} ${className}`}
      aria-label={collected ? '取消收藏' : '收藏'}
    >
      {collected ? (
        <BookmarkCheck size={iconSize} fill="currentColor" />
      ) : (
        <Bookmark size={iconSize} />
      )}
    </button>
  );
};
