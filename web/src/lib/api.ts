import type {
  CatalogResponse,
  HealthResponse,
  RecommendRequest,
  RecommendResponse,
} from "./types";

const LOCAL_BASE = "http://127.0.0.1:8000";
/** Public Railway FastAPI used by Vercel when NEXT_PUBLIC_API_BASE_URL is unset. */
const PRODUCTION_BASE =
  "https://zomato-m1-production-b1e603e2.up.railway.app";

export function apiBaseUrl(): string {
  const raw = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  if (raw) return raw.replace(/\/$/, "");
  if (process.env.VERCEL || process.env.NODE_ENV === "production") {
    return PRODUCTION_BASE;
  }
  return LOCAL_BASE;
}

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function parseDetail(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: unknown };
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) {
      return data.detail
        .map((item) =>
          typeof item === "object" && item && "msg" in item
            ? String((item as { msg: unknown }).msg)
            : JSON.stringify(item),
        )
        .join("; ");
    }
  } catch {
    /* ignore non-JSON bodies */
  }
  return response.statusText || "Request failed";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${apiBaseUrl()}${path}`;
  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      headers: {
        Accept: "application/json",
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...init?.headers,
      },
    });
  } catch {
    const base = apiBaseUrl();
    const hint = /127\.0\.0\.1|localhost/.test(base)
      ? "Is FastAPI running on port 8000?"
      : "Check NEXT_PUBLIC_API_BASE_URL and that the API is online.";
    throw new ApiError(0, `Could not reach BiteMind API at ${base}. ${hint}`);
  }

  if (!response.ok) {
    throw new ApiError(response.status, await parseDetail(response));
  }

  return (await response.json()) as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/health");
}

export function fetchCatalog(): Promise<CatalogResponse> {
  return request<CatalogResponse>("/catalog");
}

export function postRecommend(
  body: RecommendRequest,
): Promise<RecommendResponse> {
  return request<RecommendResponse>("/recommend", {
    method: "POST",
    body: JSON.stringify(body),
  });
}
