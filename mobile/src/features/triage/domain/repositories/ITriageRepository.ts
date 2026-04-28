/**
 * Triage Repository Interface — Domain-layer contract.
 * Data layer provides the implementation; domain only knows this interface.
 * This is the Dependency Inversion Principle in action.
 */
import {
  TriageSession,
  TriageMessage,
  TriageAssessment,
} from '../entities/TriageSession';

export interface ITriageRepository {
  /** Start a new triage session with initial complaint */
  startSession(
    patientId: string,
    complaint: string,
    context?: PatientContext
  ): Promise<{ session: TriageSession; initialMessage: TriageMessage }>;

  /** Send a follow-up message in an active session */
  sendMessage(
    sessionId: string,
    message: string
  ): Promise<TriageMessage>;

  /** Get the final triage assessment */
  getAssessment(sessionId: string): Promise<TriageAssessment>;

  /** Get conversation history for a session */
  getMessages(sessionId: string): Promise<TriageMessage[]>;

  /** Get all sessions for a patient (paginated) */
  getPatientSessions(
    patientId: string,
    limit?: number,
    offset?: number
  ): Promise<TriageSession[]>;

  /** Pre-classify urgency on-device (TFLite) */
  preClassifyUrgency(complaint: string): Promise<{
    urgencyScore: number;
    isEmergency: boolean;
  }>;
}

export interface PatientContext {
  age?: number;
  sex?: string;
  conditions?: string[];
  medications?: string[];
  allergies?: string[];
}
