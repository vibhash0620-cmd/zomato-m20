"use client";

import {
  BUDGET_LABELS,
  BUDGET_OPTIONS,
  cuisineLabel,
  locationLabel,
} from "@/lib/format";
import type { BudgetKey } from "@/lib/types";

export interface PreferenceFormValues {
  location: string;
  cuisine: string;
  budget: BudgetKey;
  minRating: number;
  additionalPreferences: string;
}

export function PreferenceForm({
  locations,
  cuisines,
  values,
  disabled,
  submitting,
  onChange,
  onSubmit,
}: {
  locations: string[];
  cuisines: string[];
  values: PreferenceFormValues;
  disabled?: boolean;
  submitting?: boolean;
  onChange: (next: PreferenceFormValues) => void;
  onSubmit: () => void;
}) {
  const set = <K extends keyof PreferenceFormValues>(
    key: K,
    value: PreferenceFormValues[K],
  ) => onChange({ ...values, [key]: value });

  return (
    <div className="animate-fadeUp">
      <div className="mb-4">
        <h2 className="font-display text-2xl font-semibold text-ink">
          Taste Directives
        </h2>
        <p className="mt-1 text-sm text-muted">
          Set location, budget, and taste — then get AI-ranked picks
        </p>
      </div>

      <form
        className="relative overflow-hidden rounded-xl border border-border/80 bg-gradient-to-b from-surface to-[#101319]/98 p-4 shadow-panel sm:p-5"
        onSubmit={(event) => {
          event.preventDefault();
          if (!disabled && !submitting) onSubmit();
        }}
      >
        <div className="pointer-events-none absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-transparent via-primary to-transparent opacity-65" />

        <div className="space-y-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="field-label" htmlFor="location">
                Location
              </label>
              <select
                id="location"
                className="field-input"
                value={values.location}
                disabled={disabled}
                onChange={(e) => set("location", e.target.value)}
              >
                {(locations.length ? locations : [""]).map((loc) => (
                  <option key={loc || "any"} value={loc}>
                    {locationLabel(loc)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="field-label" htmlFor="cuisine">
                Cuisine
              </label>
              <select
                id="cuisine"
                className="field-input"
                value={values.cuisine}
                disabled={disabled}
                onChange={(e) => set("cuisine", e.target.value)}
              >
                {(cuisines.length ? cuisines : [""]).map((cuisine) => (
                  <option key={cuisine || "any"} value={cuisine}>
                    {cuisineLabel(cuisine)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="field-label" htmlFor="budget">
                Budget
              </label>
              <select
                id="budget"
                className="field-input"
                value={values.budget}
                disabled={disabled}
                onChange={(e) => set("budget", e.target.value as BudgetKey)}
              >
                {BUDGET_OPTIONS.map((key) => (
                  <option key={key || "any"} value={key}>
                    {BUDGET_LABELS[key]}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between gap-3">
              <label className="text-sm font-semibold text-ink" htmlFor="minRating">
                Minimum rating
              </label>
              <span className="text-sm font-semibold tabular-nums text-primary">
                {values.minRating.toFixed(1)}
              </span>
            </div>
            <input
              id="minRating"
              type="range"
              min={0}
              max={5}
              step={0.1}
              className="w-full cursor-pointer disabled:cursor-not-allowed disabled:opacity-50"
              value={values.minRating}
              disabled={disabled}
              onChange={(e) => set("minRating", Number(e.target.value))}
              aria-valuemin={0}
              aria-valuemax={5}
              aria-valuenow={values.minRating}
            />
          </div>

          <div>
            <label className="field-label" htmlFor="prompt">
              Soft preferences
            </label>
            <textarea
              id="prompt"
              className="field-input min-h-[64px] resize-y"
              maxLength={500}
              rows={3}
              placeholder="e.g. quiet ambience, craft cocktails, great desserts"
              value={values.additionalPreferences}
              disabled={disabled}
              onChange={(e) => set("additionalPreferences", e.target.value)}
            />
          </div>

          <button
            type="submit"
            disabled={disabled || submitting}
            className="w-full rounded-[10px] border border-white/10 bg-gradient-to-r from-[#f97316] via-[#d97722] to-[#ea580c] px-4 py-3 text-sm font-bold text-[#1c0a00] shadow-glow transition duration-150 hover:brightness-105 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? "Finding restaurants…" : "Get recommendations"}
          </button>
        </div>
      </form>
    </div>
  );
}
