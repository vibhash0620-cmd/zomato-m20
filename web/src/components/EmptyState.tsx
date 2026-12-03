import { emptyStateTips } from "@/lib/format";
import type { RecommendResponse } from "@/lib/types";

export function EmptyState({ result }: { result: RecommendResponse }) {
  const tips = emptyStateTips(result);
  const message =
    result.message || "No restaurants matched these filters.";

  return (
    <div className="rounded-xl border border-border/70 bg-surface/60 px-6 py-8 animate-fadeUp">
      <p className="section-label">No matches</p>
      <h3 className="mt-3 font-display text-2xl font-semibold text-ink">
        Nothing matched
      </h3>
      <p className="mt-3 text-sm leading-relaxed text-muted">{message}</p>
      <p className="section-label mt-6">Try adjusting</p>
      <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm text-muted">
        {tips.map((tip) => (
          <li key={tip}>{tip}</li>
        ))}
      </ul>
    </div>
  );
}
