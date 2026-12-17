import type { ResearchReport } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function research(prompt: string): Promise<ResearchReport> {
  const resp = await fetch(`${API_URL}/research`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ prompt }),
  });
  if (!resp.ok) {
    const body = (await resp.json().catch(() => null)) as { detail?: unknown } | null;
    throw new Error(typeof body?.detail === "string" ? body.detail : `request failed with HTTP ${resp.status}`);
  }
  return (await resp.json()) as ResearchReport;
}
