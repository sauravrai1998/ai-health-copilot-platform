/**
 * Triage Use Cases — Domain-layer business logic.
 * Each use case encapsulates a single business operation.
 * Use cases are framework-agnostic and testable in isolation.
 */
import {
  TriageAssessment,
  TriageMessage,
  TriageSession,
} from '../entities/TriageSession';
import { ITriageRepository, PatientContext } from '../repositories/ITriageRepository';

/**
 * Start a new triage session.
 *
 * Flow:
 * 1. Pre-classify urgency on-device (TFLite) for immediate emergency detection
 * 2. If emergency → return immediately with emergency instructions
 * 3. Otherwise → create server session with AI agent
 */
export class StartTriageUseCase {
  constructor(private readonly repository: ITriageRepository) {}

  async execute(
    patientId: string,
    complaint: string,
    context?: PatientContext
  ): Promise<{
    session: TriageSession;
    initialMessage: TriageMessage;
    isEmergency: boolean;
  }> {
    // Step 1: On-device pre-classification
    const preCheck = await this.repository.preClassifyUrgency(complaint);

    if (preCheck.isEmergency) {
      // Create a local-only emergency session
      const emergencySession: TriageSession = {
        id: `emergency-${Date.now()}`,
        patientId,
        state: 'escalated',
        initialComplaint: complaint,
        urgencyLevel: 'emergency',
        confidenceScore: preCheck.urgencyScore,
        createdAt: new Date(),
      };

      const emergencyMessage: TriageMessage = {
        id: `msg-emergency-${Date.now()}`,
        sessionId: emergencySession.id,
        role: 'assistant',
        content:
          '⚠️ EMERGENCY: Based on your symptoms, this may require ' +
          'immediate medical attention. Please call 911 or go to your ' +
          'nearest emergency room. If you believe this is not an emergency, ' +
          'you can continue with the triage assessment.',
        confidenceScore: 0.99,
        createdAt: new Date(),
      };

      return {
        session: emergencySession,
        initialMessage: emergencyMessage,
        isEmergency: true,
      };
    }

    // Step 2: Start server-side triage session
    const { session, initialMessage } = await this.repository.startSession(
      patientId,
      complaint,
      context
    );

    return { session, initialMessage, isEmergency: false };
  }
}

/**
 * Send a follow-up symptom message in an active triage session.
 */
export class SendSymptomUseCase {
  constructor(private readonly repository: ITriageRepository) {}

  async execute(sessionId: string, message: string): Promise<TriageMessage> {
    if (!message.trim()) {
      throw new Error('Message cannot be empty');
    }

    if (message.length > 2000) {
      throw new Error('Message too long. Please be concise.');
    }

    return this.repository.sendMessage(sessionId, message.trim());
  }
}

/**
 * Get the final triage assessment for a completed session.
 */
export class GetAssessmentUseCase {
  constructor(private readonly repository: ITriageRepository) {}

  async execute(sessionId: string): Promise<TriageAssessment> {
    const assessment = await this.repository.getAssessment(sessionId);

    // Business rule: low confidence triggers escalation flag
    if (assessment.confidenceScore < 0.5) {
      assessment.requiresEscalation = true;
      assessment.recommendations.unshift(
        'This assessment has low confidence. Please consult a healthcare provider for a thorough evaluation.'
      );
    }

    return assessment;
  }
}

/**
 * On-device urgency pre-classification using TFLite.
 * Runs entirely on-device — no network required.
 */
export class PreClassifyUrgencyUseCase {
  constructor(private readonly repository: ITriageRepository) {}

  async execute(complaint: string): Promise<{
    urgencyScore: number;
    isEmergency: boolean;
    latencyMs: number;
  }> {
    const start = Date.now();
    const result = await this.repository.preClassifyUrgency(complaint);
    const latencyMs = Date.now() - start;

    return {
      urgencyScore: result.urgencyScore,
      isEmergency: result.isEmergency,
      latencyMs,
    };
  }
}
