import { Banner } from "@/components/Banner";
import { EmptyState } from "@/components/EmptyState";
import { IdleState } from "@/components/IdleState";
import { LoadingState } from "@/components/LoadingState";
import { RestaurantCard } from "@/components/RestaurantCard";
import { SummaryBand } from "@/components/SummaryBand";
import type { RecommendResponse, ResultsViewState } from "@/lib/types";

export function ResultsPanel({
  state,
  result,
  error,
}: {
  state: ResultsViewState;
  result: RecommendResponse | null;
  error: string | null;
}) {
  if (state === "loading") return <LoadingState />;
  if (state === "error" && error) {
    return (
      <Banner tone="error" title="Neural Engine Alert">
        {error}
      </Banner>
    );
  }
  if (state === "idle" || !result) return <IdleState />;

  const hasResults = result.recommendations.length > 0;

  return (
    <div>
      {result.used_fallback ? (
        <Banner tone="warn">
          Neural Engine Alert — AI ranking was unavailable (
          {result.fallback_reason || "llm_unavailable"}). Showing rating-and-votes
          picks instead (Fallback Mode: Pure Critic Rating).
        </Banner>
      ) : null}

      {result.relaxations?.length ? (
        <Banner tone="info">
          Some filters were relaxed:{" "}
          {result.relaxations
            .map((item) => item.detail || item.code || "")
            .filter(Boolean)
            .join("; ")}
        </Banner>
      ) : null}

      {!result.relaxations?.length && result.message && hasResults ? (
        <Banner tone="ok">{result.message}</Banner>
      ) : null}

      {!hasResults ? <EmptyState result={result} /> : null}

      {hasResults && result.summary ? (
        <SummaryBand summary={result.summary} />
      ) : null}

      {hasResults ? (
        <>
          <div className="mb-3.5 flex flex-wrap items-baseline justify-between gap-2">
            <h3 className="font-display text-xl font-semibold text-ink">
              Recommendations
            </h3>
            <span className="text-xs text-muted sm:text-sm">
              {result.recommendations.length} of{" "}
              {result.matched_count ?? result.recommendations.length} matches
            </span>
          </div>

          <div className="space-y-4">
            {result.recommendations.map((item, index) => (
              <RestaurantCard
                key={`${item.name}-${item.rank ?? index}`}
                item={item}
              />
            ))}
          </div>

          {result.timings_ms?.total_ms != null ? (
            <p className="mt-4 text-xs text-muted">
              Matched {result.matched_count} · sent {result.candidates_sent} to
              ranker · {result.timings_ms.total_ms} ms total
            </p>
          ) : null}
        </>
      ) : null}
    </div>
  );
}
