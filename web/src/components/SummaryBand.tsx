export function SummaryBand({ summary }: { summary: string }) {
  return (
    <div className="mb-5 rounded-xl border border-primary/25 bg-gradient-to-br from-primary/10 via-surface to-surface-lowest px-5 py-4 animate-fadeUp">
      <div className="section-label text-secondary">Summary</div>
      <p className="mt-2 text-sm leading-relaxed text-ink sm:text-base">{summary}</p>
    </div>
  );
}
