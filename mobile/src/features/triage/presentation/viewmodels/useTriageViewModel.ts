/**
 * Triage ViewModel — MVVM presentation logic.
 *
 * This hook encapsulates all UI state and business logic for the triage feature.
 * Views (screens/components) only interact with this ViewModel — never with
 * repositories or use cases directly.
 *
 * Architecture: Custom hook acting as ViewModel (React Native MVVM pattern).
 * State management via useReducer for predictable state transitions.
 */
import { useReducer, useCallback, useRef, useEffect } from 'react';
import {
  TriageSession,
  TriageMessage,
  TriageAssessment,
  UrgencyLevel,
} from '../../domain/entities/TriageSession';
import {
  StartTriageUseCase,
  SendSymptomUseCase,
  GetAssessmentUseCase,
  PreClassifyUrgencyUseCase,
} from '../../domain/usecases/TriageUseCases';
import { ITriageRepository } from '../../domain/repositories/ITriageRepository';

// ============================================================
// State
// ============================================================

interface TriageState {
  session: TriageSession | null;
  messages: TriageMessage[];
  assessment: TriageAssessment | null;
  isLoading: boolean;
  isSending: boolean;
  isEmergency: boolean;
  error: string | null;
  phase: 'idle' | 'chatting' | 'assessing' | 'complete' | 'emergency';
}

const initialState: TriageState = {
  session: null,
  messages: [],
  assessment: null,
  isLoading: false,
  isSending: false,
  isEmergency: false,
  error: null,
  phase: 'idle',
};

// ============================================================
// Actions
// ============================================================

type TriageAction =
  | { type: 'START_SESSION' }
  | { type: 'SESSION_STARTED'; session: TriageSession; message: TriageMessage; isEmergency: boolean }
  | { type: 'SEND_MESSAGE' }
  | { type: 'MESSAGE_SENT'; message: TriageMessage }
  | { type: 'ADD_USER_MESSAGE'; content: string }
  | { type: 'REQUEST_ASSESSMENT' }
  | { type: 'ASSESSMENT_RECEIVED'; assessment: TriageAssessment }
  | { type: 'ERROR'; error: string }
  | { type: 'RESET' };

function triageReducer(state: TriageState, action: TriageAction): TriageState {
  switch (action.type) {
    case 'START_SESSION':
      return { ...state, isLoading: true, error: null, phase: 'idle' };

    case 'SESSION_STARTED':
      return {
        ...state,
        session: action.session,
        messages: [action.message],
        isLoading: false,
        isEmergency: action.isEmergency,
        phase: action.isEmergency ? 'emergency' : 'chatting',
      };

    case 'ADD_USER_MESSAGE':
      return {
        ...state,
        messages: [
          ...state.messages,
          {
            id: `user-${Date.now()}`,
            sessionId: state.session?.id || '',
            role: 'user' as const,
            content: action.content,
            createdAt: new Date(),
          },
        ],
      };

    case 'SEND_MESSAGE':
      return { ...state, isSending: true, error: null };

    case 'MESSAGE_SENT':
      return {
        ...state,
        messages: [...state.messages, action.message],
        isSending: false,
      };

    case 'REQUEST_ASSESSMENT':
      return { ...state, isLoading: true, phase: 'assessing' };

    case 'ASSESSMENT_RECEIVED':
      return {
        ...state,
        assessment: action.assessment,
        isLoading: false,
        phase: 'complete',
      };

    case 'ERROR':
      return { ...state, isLoading: false, isSending: false, error: action.error };

    case 'RESET':
      return initialState;

    default:
      return state;
  }
}

// ============================================================
// ViewModel Hook
// ============================================================

export function useTriageViewModel(repository: ITriageRepository) {
  const [state, dispatch] = useReducer(triageReducer, initialState);

  // Use cases (instantiated once via ref)
  const useCases = useRef({
    startTriage: new StartTriageUseCase(repository),
    sendSymptom: new SendSymptomUseCase(repository),
    getAssessment: new GetAssessmentUseCase(repository),
    preClassify: new PreClassifyUrgencyUseCase(repository),
  });

  /**
   * Start a new triage session with initial complaint.
   * Triggers on-device pre-classification before server call.
   */
  const startSession = useCallback(async (complaint: string, context?: any) => {
    dispatch({ type: 'START_SESSION' });
    try {
      const patientId = 'current-patient-id'; // From auth context in production
      const result = await useCases.current.startTriage.execute(
        patientId, complaint, context
      );
      dispatch({
        type: 'SESSION_STARTED',
        session: result.session,
        message: result.initialMessage,
        isEmergency: result.isEmergency,
      });
    } catch (error: any) {
      dispatch({ type: 'ERROR', error: error.message || 'Failed to start session' });
    }
  }, []);

  /**
   * Send a follow-up message in the current session.
   * Optimistically adds user message to UI before API response.
   */
  const sendMessage = useCallback(async (message: string) => {
    if (!state.session) return;

    // Optimistic update: show user message immediately
    dispatch({ type: 'ADD_USER_MESSAGE', content: message });
    dispatch({ type: 'SEND_MESSAGE' });

    try {
      const response = await useCases.current.sendSymptom.execute(
        state.session.id, message
      );
      dispatch({ type: 'MESSAGE_SENT', message: response });
    } catch (error: any) {
      dispatch({ type: 'ERROR', error: error.message || 'Failed to send message' });
    }
  }, [state.session]);

  /**
   * Request final triage assessment.
   */
  const requestAssessment = useCallback(async () => {
    if (!state.session) return;

    dispatch({ type: 'REQUEST_ASSESSMENT' });
    try {
      const assessment = await useCases.current.getAssessment.execute(
        state.session.id
      );
      dispatch({ type: 'ASSESSMENT_RECEIVED', assessment });
    } catch (error: any) {
      dispatch({ type: 'ERROR', error: error.message || 'Failed to get assessment' });
    }
  }, [state.session]);

  /** Reset to start a new triage session. */
  const reset = useCallback(() => {
    dispatch({ type: 'RESET' });
  }, []);

  return {
    // State
    session: state.session,
    messages: state.messages,
    assessment: state.assessment,
    isLoading: state.isLoading,
    isSending: state.isSending,
    isEmergency: state.isEmergency,
    error: state.error,
    phase: state.phase,

    // Actions
    startSession,
    sendMessage,
    requestAssessment,
    reset,
  };
}
