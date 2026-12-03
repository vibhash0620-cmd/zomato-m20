"use client";

import { useEffect, useState } from "react";
import HomeClient from "./HomeClient";

export default function Page() {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) {
    return (
      <div className="mx-auto flex min-h-screen max-w-6xl items-start px-4 py-8 sm:px-6 lg:px-8">
        <div className="w-full animate-pulse space-y-4">
          <div className="h-12 w-48 rounded bg-surface-high/80" />
          <div className="h-4 w-64 rounded bg-surface-high/50" />
          <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-12">
            <div className="h-80 rounded-xl border border-border/60 bg-surface/50 lg:col-span-5" />
            <div className="h-48 rounded-xl border border-border/60 bg-surface/40 lg:col-span-7" />
          </div>
        </div>
      </div>
    );
  }

  return <HomeClient />;
}
