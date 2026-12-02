export type Source = {
  company: string | null;
  filing: string | null;
  period: string | null;
  snippet: string;
};

export type QueryResponse = {
  answer: string;
  sources: Source[];
};

// Inlined at build time; must be referenced literally as process.env.NEXT_PUBLIC_API_URL.
const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new Error(`Cannot reach the API at ${API_URL}. Is the backend running?`);
  }
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
      else if (Array.isArray(body?.detail)) detail = body.detail.map((d: { msg?: string }) => d.msg).join("; ");
    } catch {
      // non-JSON error body; keep the status text
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export function getCompanies(): Promise<string[]> {
  return request<string[]>("/companies");
}

export function query(question: string, company: string | null): Promise<QueryResponse> {
  return request<QueryResponse>("/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, company }),
  });
}
