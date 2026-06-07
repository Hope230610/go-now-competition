import { create } from 'zustand';
import { RecommendationItem, EmotionAnalysis, PendingFeedbackContext, ActionSessionResponse, RoutePlanData } from '../services/apiService';
import type { UserLocation } from '../lib/location';

export interface CollectionItem {
  id: string;
  place_id: string;
  place_name: string | null;
  place_type: string | null;
  tags: string[] | null;
  collected_at: string;
}

export type RouteSessionStatus = 'idle' | 'started' | 'completed' | 'abandoned';
export type LocationStatus = 'idle' | 'requesting' | 'granted' | 'denied' | 'unavailable';

export interface RouteSessionState {
  routeId: string;
  route: RoutePlanData;
  status: RouteSessionStatus;
  currentStopIndex: number;
  visitedStops: number[];
  startedAt: string;
  completedAt: string | null;
}

interface AppStore {
  userInput: string;
  setUserInput: (input: string) => void;

  emotionAnalysis: EmotionAnalysis | null;
  setEmotionAnalysis: (state: EmotionAnalysis | null) => void;

  recommendations: RecommendationItem[];
  setRecommendations: (recs: RecommendationItem[]) => void;

  isAnalyzing: boolean;
  setIsAnalyzing: (loading: boolean) => void;

  userLocation: UserLocation | null;
  setUserLocation: (location: UserLocation | null) => void;
  locationStatus: LocationStatus;
  setLocationStatus: (status: LocationStatus) => void;

  // P2: Session identity
  sessionId: string | null;
  setSessionId: (id: string) => void;

  // P2: Recommendation item IDs for event tracking
  recommendationItemIds: string[];
  setRecommendationItemIds: (ids: string[]) => void;

  // P2: Pending feedback from previous session
  pendingFeedback: PendingFeedbackContext | null;
  setPendingFeedback: (ctx: PendingFeedbackContext | null) => void;

  // Retention: continuation prompt for next-session return
  continuationPrompt: string | null;
  setContinuationPrompt: (prompt: string | null) => void;

  // MBAL: Action session state
  actionSession: ActionSessionResponse | null;
  setActionSession: (session: ActionSessionResponse | null) => void;

  // Top-K: Selected recommendation index
  selectedRecommendationIndex: number | null;
  setSelectedRecommendation: (index: number | null) => void;

  // Collection state
  collections: CollectionItem[];
  setCollections: (items: CollectionItem[]) => void;
  addCollection: (item: CollectionItem) => void;
  removeCollection: (placeId: string) => void;
  isCollected: (placeId: string) => boolean;

  history: { date: string; input: string; recommendations: RecommendationItem[] }[];
  addToHistory: (input: string, recs: RecommendationItem[]) => void;

  // Route Session lifecycle
  routeSession: RouteSessionState | null;
  startRouteSession: (route: RoutePlanData) => void;
  arriveAtStop: (stopIndex: number) => void;
  completeRouteSession: () => void;
  abandonRouteSession: () => void;
  clearRouteSession: () => void;
}

export const useAppStore = create<AppStore>((set, get) => ({
  userInput: '',
  setUserInput: (userInput) => set({ userInput }),

  emotionAnalysis: null,
  setEmotionAnalysis: (emotionAnalysis) => set({ emotionAnalysis }),

  recommendations: [],
  setRecommendations: (recommendations) => set({ recommendations }),

  isAnalyzing: false,
  setIsAnalyzing: (isAnalyzing) => set({ isAnalyzing }),

  userLocation: null,
  setUserLocation: (userLocation) => set({ userLocation }),
  locationStatus: 'idle',
  setLocationStatus: (locationStatus) => set({ locationStatus }),

  sessionId: null,
  setSessionId: (sessionId) => set({ sessionId }),

  recommendationItemIds: [],
  setRecommendationItemIds: (recommendationItemIds) => set({ recommendationItemIds }),

  pendingFeedback: null,
  setPendingFeedback: (pendingFeedback) => set({ pendingFeedback }),

  continuationPrompt: null,
  setContinuationPrompt: (continuationPrompt) => set({ continuationPrompt }),

  actionSession: null,
  setActionSession: (actionSession) => set({ actionSession }),

  // Top-K: Selected recommendation index
  selectedRecommendationIndex: null,
  setSelectedRecommendation: (selectedRecommendationIndex) => set({ selectedRecommendationIndex }),

  // Collection state
  collections: [],
  setCollections: (collections) => set({ collections }),
  addCollection: (item) => set((state) => ({
    collections: [item, ...state.collections],
  })),
  removeCollection: (placeId) => set((state) => ({
    collections: state.collections.filter((c) => c.place_id !== placeId),
  })),
  isCollected: (placeId) => {
    return get().collections.some((c) => c.place_id === placeId);
  },

  history: [],
  addToHistory: (input, recs) => set((state) => ({
    history: [{ date: new Date().toISOString(), input, recommendations: recs }, ...state.history].slice(0, 50)
  })),

  // Route Session lifecycle
  routeSession: null,
  startRouteSession: (route) => set({
    routeSession: {
      routeId: route.route_id,
      route,
      status: 'started',
      currentStopIndex: 0,
      visitedStops: [],
      startedAt: new Date().toISOString(),
      completedAt: null,
    },
  }),
  arriveAtStop: (stopIndex) => set((state) => {
    if (!state.routeSession) return {};
    const visited = state.routeSession.visitedStops.includes(stopIndex)
      ? state.routeSession.visitedStops
      : [...state.routeSession.visitedStops, stopIndex];
    const totalStops = state.routeSession.route.stops.length;
    const nextIndex = stopIndex < totalStops - 1 ? stopIndex + 1 : stopIndex;
    return {
      routeSession: {
        ...state.routeSession,
        currentStopIndex: nextIndex,
        visitedStops: visited,
      },
    };
  }),
  completeRouteSession: () => set((state) => {
    if (!state.routeSession) return {};
    return {
      routeSession: {
        ...state.routeSession,
        status: 'completed',
        completedAt: new Date().toISOString(),
      },
    };
  }),
  abandonRouteSession: () => set((state) => {
    if (!state.routeSession) return {};
    return {
      routeSession: {
        ...state.routeSession,
        status: 'abandoned',
        completedAt: new Date().toISOString(),
      },
    };
  }),
  clearRouteSession: () => set({ routeSession: null }),
}));
