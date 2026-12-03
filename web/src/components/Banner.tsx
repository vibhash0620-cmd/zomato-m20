import type { ReactNode } from "react";

type BannerTone = "error" | "info" | "ok" | "warn";

const toneClass: Record<BannerTone, string> = {
  error: "border-error/40 bg-error/10 text-ink",
  info: "border-info/35 bg-info/10 text-ink",
  ok: "border-success/35 bg-success/10 text-ink",
  warn: "border-warn/40 bg-warn/10 text-ink",
};

export function Banner({
  tone = "info",
  title,
  children,
}: {
  tone?: BannerTone;
  title?: string;
  children: ReactNode;
}) {
  return (
    <div className={`banner-base ${toneClass[tone]}`} role="status">
      {title ? <strong className="mb-1 block font-semibold">{title}</strong> : null}
      <div>{children}</div>
    </div>
  );
}
