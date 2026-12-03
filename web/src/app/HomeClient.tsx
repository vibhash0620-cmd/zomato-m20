"use client";

import { useCallback, useEffect, useState } from "react";
import { Footer } from "@/components/Footer";
import { Header } from "@/components/Header";
import {
  PreferenceForm,
  type PreferenceFormValues,
} from "@/components/PreferenceForm";
import { ResultsPanel } from "@/components/ResultsPanel";
import { Banner } from "@/components/Banner";
import { ApiError, fetchCatalog, postRecommend } from "@/lib/api";
import { buildRecommendBody, DEFAULT_MIN_RATING } from "@/lib/format";
import type { RecommendResponse, ResultsViewState } from "@/lib/types";

const initialForm: PreferenceFormValues = {
  location: "",
  cuisine: "",
  budget: "low",
  minRating: DEFAULT_MIN_RATING,
  additionalPreferences: "",
};

export default function HomeClient() {
  const [locations, setLocations] = useState<string[]>([""]);
  const [cuisines, setCuisines] = useState<string[]>([""]);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const [catalogReady, setCatalogReady] = useState(false);

  const [form, setForm] = useState<PreferenceFormValues>(initialForm);
  const [viewState, setViewState] = useState<ResultsViewState>("idle");
  const [result, setResult] = useState<RecommendResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const catalog = await fetchCatalog();
        if (cancelled) return;
        const locs = catalog.locations?.length ? catalog.locations : [""];
        const cuis = catalog.cuisines?.length ? catalog.cuisines : [""];
        setLocations(locs);
        setCuisines(cuis);
        setForm((prev) => ({
          ...prev,
          location: locs.includes(prev.location) ? prev.location : locs[0] ?? "",
          cuisine: cuis.includes(prev.cuisine) ? prev.cuisine : cuis[0] ?? "",
        }));
        setCatalogError(null);
      } catch (err) {
        if (cancelled) return;
        const message =
          err instanceof ApiError
            ? err.detail
            : "Could not load location and cuisine lists from the API.";
        setCatalogError(message);
      } finally {
        if (!cancelled) setCatalogReady(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const onSubmit = useCallback(async () => {
    setViewState("loading");
    setError(null);
    try {
      const body = buildRecommendBody({
        location: form.location,
        budget: form.budget,
        cuisine: form.cuisine,
        minRating: form.minRating,
        additionalPreferences: form.additionalPreferences,
      });
      const data = await postRecommend(body);
      setResult(data);
      setViewState(data.recommendations.length ? "results" : "empty");
    } catch (err) {
      setResult(null);
      const message =
        err instanceof ApiError
          ? err.detail
          : "Recommendation engine temporarily unavailable. Check your Groq API key and try again.";
      setError(message);
      setViewState("error");
    }
  }, [form]);

  return (
    <div className="mx-auto min-h-screen max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <Header />

      {catalogError ? (
        <Banner tone="error" title="Catalog unavailable">
          {catalogError}
        </Banner>
      ) : null}

      <div className="grid grid-cols-1 items-start gap-8 lg:grid-cols-12 lg:gap-10">
        <section className="lg:col-span-5">
          <PreferenceForm
            locations={locations}
            cuisines={cuisines}
            values={form}
            disabled={!catalogReady || Boolean(catalogError)}
            submitting={viewState === "loading"}
            onChange={setForm}
            onSubmit={onSubmit}
          />
        </section>

        <section className="lg:col-span-7 lg:sticky lg:top-6 lg:self-start">
          <ResultsPanel state={viewState} result={result} error={error} />
        </section>
      </div>

      <Footer />
    </div>
  );
}
