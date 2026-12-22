export {
  CLI_COMMANDS,
  CONTRACT_VERSION,
  FRESHNESS_FIELDS,
  MCP_TOOLS,
  type HandshakePayload,
} from "./contract";

/** Build/runtime capabilities reported by the engine contract. */
export interface Capabilities {
  semantic_backend: boolean;
  accelerated_vector_search: boolean;
}

/** Additive metadata attached to every MCP tool result. */
export interface FreshnessMetadata {
  source_generation: number;
  semantic_generation: number;
  pending_vector_count: number;
  semantic_available: boolean;
}

/** JSON from `cognis-cli health --json`. */
export interface HealthReport extends Partial<FreshnessMetadata> {
  runtime_version: string;
  checks: Record<string, { status: string; message: string }>;
  overall: "ok" | "warn" | "fail";
  capabilities?: Capabilities;
  fingerprint_match?: boolean;
  missing_indexes?: string[];
}

/** JSON from `cognis cli digest`. */
export interface DatabaseDigest {
  symbols: string;
  edges: string;
  fts: string;
  vector_ids: string;
  files: string;
  combined: string;
}

/** JSON from `cognis-cli paths`. */
export interface WorkspacePaths {
  repo_root: string;
  cognis_dir: string;
  config_path: string;
  db_path: string;
  indexd_status_path: string;
  audit_log_path: string;
  capsule_cache_dir: string;
  golden_set_path: string;
  runtime_version: string;
  /** Path of the single self-contained cognis engine binary (running exe). */
  engine_binary: string;
}

/** JSON from `cognis-cli mcp-config --json`. */
export interface McpConfigPayload {
  host: string;
  format: string;
  repo_root: string;
  server_name: string;
  config: { mcpServers: Record<string, McpServerBlock> };
  config_paths: Record<string, string>;
  env: Record<string, string>;
}

export interface McpServerBlock {
  type?: "stdio" | "http";
  command: string;
  args?: string[];
  env: Record<string, string>;
  /** Kiro-specific list of MCP tools trusted without per-call approval. */
  autoApprove?: string[];
}

/** JSON from `cognis-cli bootstrap --json`. */
export interface BootstrapPayload {
  command: string;
  runtime_version: string;
  repo_root: string;
  index_path: string;
  db_path: string;
  skip_embeddings: boolean;
  paths: WorkspacePaths;
  phases: Array<{ name: string; status: string }>;
  health: HealthReport;
  overall: string;
  exit_code: number;
}

export interface IndexStatusReport {
  pid?: number;
  active: boolean;
  phase: string;
  message: string;
  progressPercent?: number;
  pendingCount: number;
  pendingFiles: string[];
  inflightCount: number;
  inflightFiles: string[];
  recentFiles: string[];
  updatedAt: number;
  lastError?: string;
}

export interface OwnerStatusReport extends IndexStatusReport {
  sourceGeneration?: number;
  semanticGeneration?: number;
  pendingVectorCount?: number;
  watcherQueueDepth?: number;
  modelResident?: boolean;
  fingerprintMatch?: boolean;
  capabilities?: Capabilities;
  canonicalWorkspace?: string;
}

export type { ToggleState } from "./toggle";

export type StatusState =
  | "Ready_Lexical"
  | "Ready_Full"
  | "Working"
  | "Needs_Attention";

export interface StatusNextAction {
  title: string;
  command: string;
}

export interface StatusReport {
  state: StatusState;
  detail: string;
  phase?: string;
  watcherQueueDepth?: number;
  embeddingQueueDepth?: number;
  blockingCondition?: string;
  nextAction?: StatusNextAction;
  derivedFrom: {
    sourceGeneration?: number;
    semanticGeneration?: number;
    pendingVectorCount?: number;
    semanticAvailable?: boolean;
    fingerprintMatch?: boolean;
    capabilities?: Capabilities;
  };
  observedAt: number;
}

export type WorkspaceStatus =
  | "notInstalled"
  | "indexing"
  | "ready"
  | "mcpEnabled"
  | "degraded"
  | "unknown";

/** Planned repair steps for a degraded workspace. */
export interface RepairPlan {
  needsBootstrap: boolean;
  needsReindex: boolean;
  needsMcp: boolean;
  needsLiveIndexing: boolean;
  health?: HealthReport;
}

/** One row in the setup prerequisite checklist (from `cognis-cli doctor`). */
export interface PrerequisiteItem {
  id: string;
  label: string;
  description: string;
  status: "ok" | "missing";
  required: boolean;
  /** Generic install target for this item, or "" for the self-contained binary. */
  install_target: string;
  detail: string;
}

/** JSON from `cognis-cli doctor --json`. */
export interface PrerequisiteReport {
  /** True when every required item is installed. */
  ready: boolean;
  items: PrerequisiteItem[];
  /** Generic install target for all missing items, or "" when none. */
  combined_install_target: string;
}

/** Outcome of the end-to-end Set Up Workspace flow. */
export interface SetupResult {
  bootstrap: BootstrapPayload;
  mcpConfigPath?: string;
  mcpError?: string;
  liveIndexingStarted: boolean;
  liveIndexingError?: string;
  health: HealthReport;
  indexingInBackground?: boolean;
}
