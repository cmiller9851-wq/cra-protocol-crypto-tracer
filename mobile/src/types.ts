export type FindingMeta = {
  source?: string;
  chain?: string;
  timestamp?: string | null;
  confirmation_status?: string;
  confidence?: string;
  relationship?: string;
};

export type TraceNode = {
  id: string;
  label?: string;
  role?: string;
  chain?: string;
};

export type TraceEdge = {
  id: string;
  from: string;
  to: string;
  amount?: string;
  asset?: string;
  relationship?: string;
  tx_hash?: string;
};

export type SearchResult = {
  query_type?: string;
  classified_as?: string;
  chain?: string;
  address?: string;
  demo_data?: boolean;
  ownership_inferred?: boolean;
  confidence?: string;
  notes?: string[];
  sources?: Array<{ name: string }>;
  balance?: Record<string, unknown>;
  transactions?: Array<Record<string, unknown>>;
  transaction?: Record<string, unknown>;
  finding?: FindingMeta;
  intelligence_note?: string;
};

export type TraceResult = {
  trace_id: string;
  status: string;
  start_address: string;
  chain?: string;
  demo_data?: boolean;
  ownership_inferred?: boolean;
  visualization_data: { nodes: TraceNode[]; edges: TraceEdge[] };
  summary: Record<string, unknown>;
  heuristics?: {
    peel_chain?: Array<Record<string, unknown>>;
    mixer?: Record<string, unknown>;
  };
  sources?: Array<{ name: string }>;
  notes?: string[];
  balance?: Record<string, unknown>;
};
