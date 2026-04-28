/**
 * Sync Engine — Offline-first synchronization orchestrator.
 *
 * Handles bidirectional sync between WatermelonDB and backend API.
 * Implements entity-specific conflict resolution strategies.
 *
 * Architecture:
 * - Pull: Server → Local (delta sync via server_version cursor)
 * - Push: Local → Server (queued pending writes)
 * - Conflict: Resolved per entity type (CRDT, server-wins, manual)
 */

export type SyncStatus = 'idle' | 'syncing' | 'error' | 'offline';

export type ConflictStrategy = 'crdt_lww' | 'server_wins' | 'client_wins' | 'manual_merge';

export interface SyncConfig {
  /** Sync interval in milliseconds (default: 30 seconds) */
  intervalMs: number;
  /** Maximum retry attempts for failed sync */
  maxRetries: number;
  /** Batch size for push operations */
  batchSize: number;
  /** Entity-specific conflict resolution strategies */
  conflictStrategies: Record<string, ConflictStrategy>;
}

interface PendingWrite {
  id: string;
  entityType: string;
  entityId: string;
  operation: 'create' | 'update' | 'delete';
  data: any;
  timestamp: number;
  retryCount: number;
}

interface SyncResult {
  pulled: number;
  pushed: number;
  conflicts: number;
  errors: string[];
  durationMs: number;
}

type SyncListener = (status: SyncStatus, result?: SyncResult) => void;

const DEFAULT_CONFIG: SyncConfig = {
  intervalMs: 30000,
  maxRetries: 3,
  batchSize: 50,
  conflictStrategies: {
    vital: 'crdt_lww',
    medication: 'server_wins',
    clinical_note: 'manual_merge',
    chat_message: 'client_wins',  // Append-only, no conflicts
    patient_profile: 'server_wins',
  },
};

export class SyncEngine {
  private config: SyncConfig;
  private pendingWrites: PendingWrite[] = [];
  private lastSyncVersion: Record<string, number> = {};
  private status: SyncStatus = 'idle';
  private syncTimer: any = null;
  private listeners: Set<SyncListener> = new Set();
  private isOnline: boolean = true;

  constructor(
    private apiClient: any,
    private localDB: any,
    config?: Partial<SyncConfig>,
  ) {
    this.config = { ...DEFAULT_CONFIG, ...config };
  }

  /**
   * Start the sync engine. Begins periodic sync and listens for
   * network state changes.
   */
  start(): void {
    this.syncTimer = setInterval(() => {
      if (this.isOnline && this.status === 'idle') {
        this.sync();
      }
    }, this.config.intervalMs);

    // Initial sync on start
    if (this.isOnline) {
      this.sync();
    }
  }

  stop(): void {
    if (this.syncTimer) {
      clearInterval(this.syncTimer);
      this.syncTimer = null;
    }
  }

  /**
   * Subscribe to sync status changes.
   */
  addListener(listener: SyncListener): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  /**
   * Queue a local write for sync. Called when user performs an action offline.
   */
  queueWrite(entityType: string, entityId: string, operation: 'create' | 'update' | 'delete', data: any): void {
    this.pendingWrites.push({
      id: `pw-${Date.now()}-${Math.random().toString(36).slice(2)}`,
      entityType,
      entityId,
      operation,
      data,
      timestamp: Date.now(),
      retryCount: 0,
    });
  }

  /**
   * Get count of pending writes (for UI badge).
   */
  getPendingCount(): number {
    return this.pendingWrites.length;
  }

  /**
   * Trigger an immediate sync (e.g., when app comes to foreground).
   */
  async sync(): Promise<SyncResult> {
    if (this.status === 'syncing') {
      return { pulled: 0, pushed: 0, conflicts: 0, errors: ['Sync already in progress'], durationMs: 0 };
    }

    const start = Date.now();
    this.setStatus('syncing');

    try {
      // Phase 1: Pull changes from server
      const pullResult = await this.pull();

      // Phase 2: Push local changes to server
      const pushResult = await this.push();

      // Phase 3: Resolve conflicts
      const conflicts = await this.resolveConflicts(pullResult.conflicts);

      const result: SyncResult = {
        pulled: pullResult.count,
        pushed: pushResult.count,
        conflicts: conflicts.length,
        errors: [...pullResult.errors, ...pushResult.errors],
        durationMs: Date.now() - start,
      };

      this.setStatus('idle', result);
      return result;
    } catch (error: any) {
      const result: SyncResult = {
        pulled: 0, pushed: 0, conflicts: 0,
        errors: [error.message],
        durationMs: Date.now() - start,
      };
      this.setStatus('error', result);
      return result;
    }
  }

  // ============================================================
  // Pull: Server → Local
  // ============================================================

  private async pull(): Promise<{ count: number; conflicts: any[]; errors: string[] }> {
    /**
     * Delta sync: send last known server_version per entity type,
     * receive only changes since that version.
     *
     * API: GET /sync/changes?since={version}&entity_types=vital,medication
     * Response: { changes: [...], server_version: 12345 }
     */
    try {
      const response = await this.apiClient.get('/sync/changes', {
        params: {
          since: JSON.stringify(this.lastSyncVersion),
          entity_types: Object.keys(this.config.conflictStrategies).join(','),
        },
      });

      const { changes, server_version } = response.data;
      const conflicts: any[] = [];

      for (const change of changes) {
        const localVersion = await this.getLocalVersion(change.entity_type, change.entity_id);

        if (localVersion && localVersion.timestamp > change.server_timestamp) {
          // Conflict: local change is newer
          conflicts.push({ local: localVersion, remote: change });
        } else {
          // No conflict: apply remote change
          await this.applyRemoteChange(change);
        }
      }

      // Update sync cursor
      this.lastSyncVersion = server_version;

      return { count: changes.length, conflicts, errors: [] };
    } catch (error: any) {
      return { count: 0, conflicts: [], errors: [error.message] };
    }
  }

  // ============================================================
  // Push: Local → Server
  // ============================================================

  private async push(): Promise<{ count: number; errors: string[] }> {
    const errors: string[] = [];
    let pushed = 0;

    // Process in batches
    const batches = this.chunk(this.pendingWrites, this.config.batchSize);

    for (const batch of batches) {
      try {
        await this.apiClient.post('/sync/push', { changes: batch });
        pushed += batch.length;

        // Remove successfully pushed writes
        const pushedIds = new Set(batch.map(w => w.id));
        this.pendingWrites = this.pendingWrites.filter(w => !pushedIds.has(w.id));
      } catch (error: any) {
        // Retry failed writes (increment retry count)
        for (const write of batch) {
          write.retryCount++;
          if (write.retryCount > this.config.maxRetries) {
            errors.push(`Failed to sync ${write.entityType}/${write.entityId} after ${this.config.maxRetries} retries`);
            this.pendingWrites = this.pendingWrites.filter(w => w.id !== write.id);
          }
        }
      }
    }

    return { count: pushed, errors };
  }

  // ============================================================
  // Conflict Resolution
  // ============================================================

  private async resolveConflicts(conflicts: any[]): Promise<any[]> {
    const resolved: any[] = [];

    for (const conflict of conflicts) {
      const strategy = this.config.conflictStrategies[conflict.local.entityType] || 'server_wins';

      switch (strategy) {
        case 'crdt_lww':
          // Last-Write-Wins: compare timestamps, keep newest
          if (conflict.local.timestamp > conflict.remote.server_timestamp) {
            // Local wins — keep local, push to server
            this.queueWrite(
              conflict.local.entityType,
              conflict.local.entityId,
              'update',
              conflict.local.data,
            );
          } else {
            // Remote wins — apply remote
            await this.applyRemoteChange(conflict.remote);
          }
          resolved.push({ ...conflict, resolution: 'crdt_lww' });
          break;

        case 'server_wins':
          // Server always wins — apply remote change
          await this.applyRemoteChange(conflict.remote);
          resolved.push({ ...conflict, resolution: 'server_wins' });
          break;

        case 'manual_merge':
          // Store both versions for user to resolve manually
          await this.storeConflictForManualResolution(conflict);
          resolved.push({ ...conflict, resolution: 'manual_pending' });
          break;

        case 'client_wins':
          // Client wins — push local to server
          this.queueWrite(
            conflict.local.entityType,
            conflict.local.entityId,
            'update',
            conflict.local.data,
          );
          resolved.push({ ...conflict, resolution: 'client_wins' });
          break;
      }
    }

    return resolved;
  }

  // ============================================================
  // Helpers
  // ============================================================

  private setStatus(status: SyncStatus, result?: SyncResult): void {
    this.status = status;
    this.listeners.forEach(l => l(status, result));
  }

  setOnlineStatus(isOnline: boolean): void {
    this.isOnline = isOnline;
    if (!isOnline) {
      this.setStatus('offline');
    } else if (this.status === 'offline') {
      this.setStatus('idle');
      this.sync(); // Sync immediately when coming back online
    }
  }

  private async getLocalVersion(entityType: string, entityId: string): Promise<any> {
    return null; // WatermelonDB query in production
  }

  private async applyRemoteChange(change: any): Promise<void> {
    // WatermelonDB write in production
  }

  private async storeConflictForManualResolution(conflict: any): Promise<void> {
    // Store in local DB with 'needs_resolution' flag
  }

  private chunk<T>(array: T[], size: number): T[][] {
    const chunks: T[][] = [];
    for (let i = 0; i < array.length; i += size) {
      chunks.push(array.slice(i, i + size));
    }
    return chunks;
  }
}
