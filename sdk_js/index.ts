import axios, { AxiosInstance } from 'axios';

export type MemoryType = 'preference' | 'project_fact' | 'decision' | 'constraint' | 'deadline' | 'task' | 'contact' | 'sensitive_warning' | 'tool_event' | 'unknown';
export type MemoryStatus = 'candidate' | 'approved' | 'rejected' | 'pinned' | 'stale' | 'expired' | 'forgotten';
export type SensitivityLevel = 'none' | 'low' | 'medium' | 'high';

export interface MemoryRecord {
  memory_id: string;
  org_id: string;
  workspace_id: string;
  text: string;
  subject: string;
  project: string;
  memory_type: MemoryType;
  status: MemoryStatus;
  importance: number;
  confidence: number;
  sensitivity: SensitivityLevel;
  sensitivity_reasons: string[];
  source: string;
  pinned: boolean;
  version: number;
  created_at: string;
  updated_at: string;
  expires_at: string | null;
  notes: string;
  embedding: number[] | null;
}

export interface MemoryCandidate {
  candidate_id: string;
  org_id: string;
  workspace_id: string;
  text: string;
  source: string;
  subject: string;
  project: string;
  memory_type: MemoryType;
  importance: number;
  confidence: number;
  sensitivity: SensitivityLevel;
  sensitivity_reasons: string[];
  duplicate_score: number;
  conflict_score: number;
  recommended_action: string;
  extraction_reason: string;
  created_at: string;
}

export interface RetrievalResult {
  memory_id: string;
  text: string;
  subject: string;
  project: string;
  memory_type: MemoryType;
  status: MemoryStatus;
  importance: number;
  confidence: number;
  sensitivity: SensitivityLevel;
  score: number;
  reason: string;
}

export class MemoryOpsClient {
  private client: AxiosInstance;

  constructor(baseUrl: string = "http://127.0.0.1:8000", apiKey?: string) {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };
    if (apiKey) {
      headers['X-API-Key'] = apiKey;
    }
    this.client = axios.create({
      baseURL: baseUrl,
      headers,
    });
  }

  /**
   * Health check to check connection to the API server.
   */
  async checkHealth(): Promise<{ name: string; version: string; status: string }> {
    const res = await this.client.get('/');
    return res.data;
  }

  /**
   * Submits a raw conversation log or transcript text to extract candidates.
   */
  async extractMemories(text: string, workspaceId: string = "default_workspace", source: string = "sdk_js"): Promise<{ candidates: MemoryCandidate[]; conflicts: any[] }> {
    const res = await this.client.post('/api/v1/extract', {
      text,
      source,
      workspace_id: workspaceId
    });
    return res.data;
  }

  /**
   * Lists all candidates currently pending human review.
   */
  async listCandidates(workspaceId: string = "all"): Promise<MemoryCandidate[]> {
    const res = await this.client.get('/api/v1/candidates', {
      params: { workspace_id: workspaceId }
    });
    return res.data;
  }

  /**
   * Approves a candidate memory, storing it permanently for retrieval.
   */
  async approveCandidate(candidateId: string, notes: string = ""): Promise<MemoryRecord> {
    const res = await this.client.post(`/api/v1/candidates/${candidateId}/approve`, null, {
      params: { notes }
    });
    return res.data;
  }

  /**
   * Rejects and deletes a candidate memory.
   */
  async rejectCandidate(candidateId: string): Promise<{ status: string; candidate_id: string }> {
    const res = await this.client.post(`/api/v1/candidates/${candidateId}/reject`);
    return res.data;
  }

  /**
   * Directly writes an approved memory bypassing the candidates review stage.
   */
  async writeMemory(params: {
    text: string;
    workspaceId?: string;
    memoryType?: MemoryType;
    subject?: string;
    importance?: number;
    confidence?: number;
    sensitivity?: SensitivityLevel;
    notes?: string;
  }): Promise<MemoryRecord> {
    const res = await this.client.post('/api/v1/memories/write', {
      text: params.text,
      workspace_id: params.workspaceId || "default_workspace",
      memory_type: params.memoryType || "unknown",
      subject: params.subject || "general",
      importance: params.importance ?? 0.5,
      confidence: params.confidence ?? 0.5,
      sensitivity: params.sensitivity || "none",
      notes: params.notes || ""
    });
    return res.data;
  }

  /**
   * Queries relevant memory records using semantic search + metadata weights.
   */
  async retrieveMemories(query: string, workspaceId: string = "all", topK: number = 8, memoryType: string = "All"): Promise<RetrievalResult[]> {
    const res = await this.client.post('/api/v1/memories/retrieve', {
      query,
      workspace_id: workspaceId,
      top_k: topK,
      memory_type: memoryType
    });
    return res.data;
  }

  /**
   * Trigger a memory compaction / consolidation run in a specific workspace.
   */
  async consolidateMemories(workspaceId: string): Promise<{ status: string; consolidated_count: number; expired_records_count: number }> {
    const res = await this.client.post('/api/v1/memories/consolidate', {
      workspace_id: workspaceId
    });
    return res.data;
  }

  /**
   * Update an existing memory record text, pinned state, or classifications.
   */
  async updateMemory(memoryId: string, updates: {
    text?: string;
    pinned?: boolean;
    status?: MemoryStatus;
    notes?: string;
  }): Promise<MemoryRecord> {
    const res = await this.client.patch(`/api/v1/memories/${memoryId}`, updates);
    return res.data;
  }

  /**
   * Delete or soft-delete (forget) a memory record.
   */
  async forgetMemory(memoryId: string, softDelete: boolean = true): Promise<{ status: string; memory_id: string }> {
    const res = await this.client.delete(`/api/v1/memories/${memoryId}`, {
      params: { soft_delete: softDelete }
    });
    return res.data;
  }

  /**
   * Fetch memory governance audit events log.
   */
  async getAuditTrail(workspaceId: string = "all"): Promise<any[]> {
    const res = await this.client.get('/api/v1/audit', {
      params: { workspace_id: workspaceId }
    });
    return res.data;
  }
}
