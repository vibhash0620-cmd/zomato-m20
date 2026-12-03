export function LoadingState() {
  return (
    <div className="rounded-xl border border-border/70 bg-surface/60 px-6 py-12 text-center animate-fadeUp lg:sticky lg:top-6">
      <div
        className="mx-auto mb-5 h-10 w-10 rounded-full border-2 border-primary/25 border-t-primary animate-spin"
        aria-hidden
      />
      <p className="section-label">Working</p>
      <h3 className="mt-3 font-display text-2xl font-semibold text-ink">
        Finding recommendations
      </h3>
      <p className="mx-auto mt-3 max-w-sm text-sm text-muted">
        Filtering the catalog and ranking matches…
      </p>
    </div>
  );
}
