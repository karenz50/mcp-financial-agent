"use client";

import { type FormEvent, useState } from "react";

import { ResultsView } from "@/components/ResultsView";
import { research } from "@/lib/api";
import type { ResearchReport } from "@/lib/types";

const EXAMPLES = [
  "Compare Microsoft, Google, and Amazon on revenue growth, profit margins, capital expenditures, and free cash flow over the past three years.",
  "What was NVIDIA's revenue growth in fiscal 2025?",
  "Which had a higher net margin in fiscal 2024: Apple or Microsoft?",
  "Show Meta's recent 10-K filings.",
];

export default function Home() {
  const [prompt, setPrompt] = useState("");
  const [report, setReport] = useState<ResearchReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(e?: FormEvent) {
    e?.preventDefault();
    if (!prompt.trim() || loading) return;
    setLoading(true);
    setError(null);
    try {
      setReport(await research(prompt));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <main>
      <h1>Financial Research Agent</h1>
      <p className="lede">Ask about public companies. Answers use SEC EDGAR filings only.</p>
      <form onSubmit={submit}>
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && (e.metaKey || e.ctrlKey) && submit()}
          placeholder="Compare Apple and Microsoft net income over the last three fiscal years"
          rows={3}
        />
        <div className="actions">
          <div className="chips">
            {EXAMPLES.map((ex) => (
              <button type="button" key={ex} className="chip" onClick={() => setPrompt(ex)}>
                {ex.length > 60 ? `${ex.slice(0, 57)}...` : ex}
              </button>
            ))}
          </div>
          <button type="submit" disabled={loading || !prompt.trim()}>
            {loading ? "Researching..." : "Ask"}
          </button>
        </div>
      </form>

      {loading && <p className="loading">Pulling filings and running the numbers. This usually takes 10 to 30 seconds.</p>}
      {error && <p className="error">{error}</p>}
      {report && !loading && <ResultsView report={report} />}
    </main>
  );
}
