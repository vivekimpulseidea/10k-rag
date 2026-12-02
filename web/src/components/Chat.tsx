"use client";

import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";
import { getCompanies, query, type Source } from "@/lib/api";

type Turn = {
  id: number;
  question: string;
  company: string | null;
  answer?: string;
  sources?: Source[];
  error?: string;
};

export default function Chat() {
  const [companies, setCompanies] = useState<string[]>([]);
  const [companiesError, setCompaniesError] = useState<string | null>(null);
  const [company, setCompany] = useState("");
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [loading, setLoading] = useState(false);
  const nextId = useRef(0);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    getCompanies()
      .then(setCompanies)
      .catch((e: Error) => setCompaniesError(e.message));
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns, loading]);

  async function ask(e?: FormEvent) {
    e?.preventDefault();
    const q = question.trim();
    if (!q || loading) return;
    const id = nextId.current++;
    const selected = company || null;
    setTurns((t) => [...t, { id, question: q, company: selected }]);
    setQuestion("");
    setLoading(true);
    try {
      const res = await query(q, selected);
      setTurns((t) => t.map((x) => (x.id === id ? { ...x, ...res } : x)));
    } catch (err) {
      setTurns((t) => t.map((x) => (x.id === id ? { ...x, error: (err as Error).message } : x)));
    } finally {
      setLoading(false);
    }
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      ask();
    }
  }

  return (
    <div className="mx-auto flex h-dvh w-full max-w-3xl flex-col px-4">
      <header className="flex items-center justify-between gap-4 border-b border-neutral-200 py-4 dark:border-neutral-800">
        <div>
          <h1 className="text-lg font-semibold">Filings Q&amp;A</h1>
          <p className="text-sm text-neutral-500">Answers grounded in indexed SEC filings</p>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <span className="text-neutral-500">Company</span>
          <select
            value={company}
            onChange={(e) => setCompany(e.target.value)}
            className="rounded-md border border-neutral-300 bg-transparent px-2 py-1.5 dark:border-neutral-700"
          >
            <option value="">All companies</option>
            {companies.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>
      </header>

      {companiesError && (
        <div role="alert" className="mt-3 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-200">
          Couldn&apos;t load companies: {companiesError}
        </div>
      )}

      <main className="flex-1 space-y-6 overflow-y-auto py-6">
        {turns.length === 0 && (
          <p className="pt-16 text-center text-neutral-500">
            Ask about a filing, e.g. &ldquo;How have total liabilities changed?&rdquo;
          </p>
        )}
        {turns.map((t) => (
          <TurnView key={t.id} turn={t} />
        ))}
        <div ref={bottomRef} />
      </main>

      <form onSubmit={ask} className="flex items-end gap-2 border-t border-neutral-200 py-4 dark:border-neutral-800">
        <textarea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={onKeyDown}
          rows={2}
          maxLength={2000}
          placeholder="Ask a question… (Enter to send, Shift+Enter for a new line)"
          aria-label="Question"
          className="flex-1 resize-none rounded-md border border-neutral-300 bg-transparent px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500 dark:border-neutral-700"
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="rounded-md bg-blue-600 px-4 py-2 font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? "Asking…" : "Ask"}
        </button>
      </form>
    </div>
  );
}

function TurnView({ turn }: { turn: Turn }) {
  const pending = turn.answer === undefined && !turn.error;
  return (
    <section className="space-y-3">
      <div className="ml-auto w-fit max-w-[85%] rounded-lg bg-blue-600 px-3 py-2 text-white">
        <p className="whitespace-pre-wrap">{turn.question}</p>
        <p className="mt-1 text-xs text-blue-100">{turn.company ?? "All companies"}</p>
      </div>

      {pending && (
        <div className="flex items-center gap-2 text-sm text-neutral-500" aria-live="polite">
          <span className="h-3 w-3 animate-spin rounded-full border-2 border-neutral-400 border-t-transparent" />
          Searching filings and drafting an answer…
        </div>
      )}

      {turn.error && (
        <div role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800 dark:bg-red-950 dark:text-red-200">
          {turn.error}
        </div>
      )}

      {turn.answer !== undefined && (
        <div className="rounded-lg border border-neutral-200 px-4 py-3 dark:border-neutral-800">
          <p className="whitespace-pre-wrap leading-relaxed">{turn.answer}</p>
          {turn.sources && turn.sources.length > 0 && (
            <div className="mt-4 space-y-2">
              <p className="text-xs font-medium uppercase tracking-wide text-neutral-500">
                Sources ({turn.sources.length})
              </p>
              {turn.sources.map((s, i) => (
                <details key={i} className="group rounded-md bg-neutral-50 text-sm dark:bg-neutral-900">
                  <summary className="cursor-pointer select-none px-3 py-2 font-medium">
                    [{i + 1}] {[s.company, s.filing, s.period].filter(Boolean).join(" · ") || "Unknown source"}
                    <span className="ml-2 font-normal text-neutral-500 group-open:hidden">
                      {s.snippet.slice(0, 80)}…
                    </span>
                  </summary>
                  <p className="whitespace-pre-wrap border-t border-neutral-200 px-3 py-2 font-mono text-xs leading-relaxed text-neutral-700 dark:border-neutral-800 dark:text-neutral-300">
                    {s.snippet}
                  </p>
                </details>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
