export function IdleState() {
  return (
    <div className="rounded-xl border border-border/70 bg-surface/60 px-6 py-10 animate-fadeUp lg:sticky lg:top-6">
      <p className="section-label">Ready</p>
      <h3 className="mt-3 font-display text-2xl font-semibold text-ink">
        Your picks will appear here
      </h3>
      <p className="mt-3 max-w-md text-sm leading-relaxed text-muted">
        Choose preferences on the left and submit to get ranked restaurants with
        short explanations.
      </p>
    </div>
  );
}
