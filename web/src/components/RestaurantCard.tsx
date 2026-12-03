"use client";

import { useState } from "react";
import {
  clampExplanation,
  cuisineChips,
  formatCost,
  formatCuisine,
  formatRating,
  resultLocationLine,
} from "@/lib/format";
import type { RecommendationItem } from "@/lib/types";

export function RestaurantCard({ item }: { item: RecommendationItem }) {
  const [showFull, setShowFull] = useState(false);
  const location = resultLocationLine(item);
  const { visible, truncated } = clampExplanation(item.explanation || "");
  const chips = cuisineChips(item.cuisine);
  const rank = Number(item.rank) || 0;
  const rankLabel = rank === 1 ? `#${rank} Top Match` : `#${rank} Match`;
  const displayChips = chips.length ? chips : [formatCuisine(item.cuisine)];

  return (
    <article className="relative overflow-hidden rounded-xl border border-border/80 bg-gradient-to-b from-surface to-surface-lowest/90 p-5 shadow-panel animate-fadeUp">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-transparent via-primary to-transparent opacity-70" />
      <p className="text-xs font-semibold uppercase tracking-[0.12em] text-primary">
        {rankLabel}
      </p>
      <h3 className="mt-2 font-display text-xl font-semibold text-ink sm:text-2xl">
        {item.name}
      </h3>
      {location ? (
        <p className="mt-1 text-sm text-muted">{location}</p>
      ) : null}

      <div className="mt-3 flex flex-wrap gap-2">
        {displayChips.map((chip) => (
          <span
            key={chip}
            className="rounded-full border border-border bg-surface-high/80 px-2.5 py-0.5 text-xs text-secondary"
          >
            {chip}
          </span>
        ))}
        <span className="inline-flex items-center gap-1 rounded-full border border-border bg-surface-high/80 px-2.5 py-0.5 text-xs text-ink">
          <span className="text-primary" aria-hidden>
            ★
          </span>
          {formatRating(item.rating)}
        </span>
        <span className="inline-flex items-center gap-1 rounded-full border border-border bg-surface-high/80 px-2.5 py-0.5 text-xs text-ink">
          <span className="text-muted">Cost</span>
          {formatCost(item.estimated_cost)}
        </span>
      </div>

      <div className="mt-4 rounded-lg border border-border/60 bg-surface-lowest/80 px-3.5 py-3">
        <p className="section-label mb-2">Why this fits</p>
        <p className="text-sm leading-relaxed text-ink/90">
          {showFull ? item.explanation : visible}
        </p>
        {truncated ? (
          <button
            type="button"
            className="mt-2 text-xs font-semibold text-primary hover:text-primary-hover"
            onClick={() => setShowFull((v) => !v)}
          >
            {showFull ? "Show less" : "Full explanation"}
          </button>
        ) : null}
      </div>
    </article>
  );
}
