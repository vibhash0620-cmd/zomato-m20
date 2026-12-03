export type BudgetKey = "" | "low" | "medium" | "high";

export interface CatalogResponse {
  locations: string[];
  cuisines: string[];
}

export interface HealthResponse {
  status: string;
  service: string;
}

export interface RecommendRequest {
  location?: string | null;
  budget?: string | null;
  cuisine?: string | null;
  min_rating?: number | null;
  additional_preferences?: string | null;
  top_n?: number | null;
  top_k?: number | null;
}

export interface RecommendationItem {
  rank: number;
  name: string;
  cuisine?: string | null;
  rating?: number | string | null;
  estimated_cost?: number | string | null;
  explanation: string;
  source_fields?: Record<string, unknown> | null;
  [key: string]: unknown;
}

export interface Relaxation {
  code?: string;
  detail?: string;
  [key: string]: string | undefined;
}

export interface RecommendResponse {
  summary: string | null;
  recommendations: RecommendationItem[];
  used_fallback: boolean;
  fallback_reason: string | null;
  message: string | null;
  relaxations: Relaxation[];
  location_suggestions: string[];
  matched_count: number;
  candidates_sent: number;
  rows_in: number;
  timings_ms: Record<string, number>;
}

export type ResultsViewState = "idle" | "loading" | "results" | "empty" | "error";
