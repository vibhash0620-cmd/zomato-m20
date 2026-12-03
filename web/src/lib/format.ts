import type { BudgetKey, RecommendationItem, RecommendResponse } from "./types";

export const DEFAULT_MIN_RATING = 3.5;

export const BUDGET_OPTIONS: BudgetKey[] = ["", "low", "medium", "high"];

export const BUDGET_LABELS: Record<BudgetKey, string> = {
  "": "Any",
  low: "₹ Low · ≤ ₹400 for two",
  medium: "₹₹ Med · ₹401–₹800 for two",
  high: "₹₹₹ High · > ₹800 for two",
};

export function locationLabel(value: string): string {
  return value ? value : "Any location";
}

export function cuisineLabel(value: string): string {
  return value ? value : "Any cuisine (optional)";
}

export function cuisineChips(value: unknown, limit = 4): string[] {
  const raw = String(value ?? "").trim();
  if (!raw) return [];
  return raw
    .replace(/\|/g, ",")
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean)
    .slice(0, limit);
}

export function formatRating(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  const number = Number(value);
  if (Number.isNaN(number)) return String(value);
  if (number === Math.trunc(number)) return String(Math.trunc(number));
  return number.toFixed(1);
}

export function formatCost(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  const amount = Number(value);
  if (Number.isNaN(amount)) return String(value);
  return `₹${Math.round(amount).toLocaleString("en-IN")} for two`;
}

export function formatCuisine(value: unknown): string {
  const text = String(value ?? "").trim();
  return text || "—";
}

export function clampExplanation(
  text: string,
  limit = 420,
): { visible: string; truncated: boolean } {
  const cleaned = (text || "").replace(/\s+/g, " ").trim();
  if (cleaned.length <= limit) return { visible: cleaned, truncated: false };
  return { visible: `${cleaned.slice(0, limit - 1).trimEnd()}…`, truncated: true };
}

export function resultLocationLine(item: RecommendationItem): string {
  const fields = item.source_fields ?? {};
  const location = String(fields.location ?? "").trim();
  const city = String(fields.city ?? "").trim();
  if (location && city && location.toLowerCase() !== city.toLowerCase()) {
    return `${location} · ${city}`;
  }
  return location || city;
}

export function emptyStateTips(result: RecommendResponse): string[] {
  const tips = [
    "Try a broader location such as Bangalore.",
    "Lower the minimum rating (default is 3.5).",
    "Leave cuisine blank, or try a more common cuisine.",
    "Widen or clear the budget band.",
  ];
  if (result.location_suggestions?.length) {
    tips.unshift(
      `Did you mean: ${result.location_suggestions.slice(0, 5).join(", ")}?`,
    );
  }
  return tips;
}

export function buildRecommendBody(form: {
  location: string;
  budget: string;
  cuisine: string;
  minRating: number;
  additionalPreferences: string;
}): RecommendRequestBody {
  return {
    location: form.location.trim() || null,
    budget: form.budget.trim() || null,
    cuisine: form.cuisine.trim() || null,
    min_rating: form.minRating,
    additional_preferences: form.additionalPreferences.trim() || null,
  };
}

export type RecommendRequestBody = {
  location: string | null;
  budget: string | null;
  cuisine: string | null;
  min_rating: number;
  additional_preferences: string | null;
};
