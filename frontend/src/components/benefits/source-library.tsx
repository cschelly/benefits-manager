"use client";
import { useState } from "react";

export type DocumentReview = {
  source_key: string;
  card_id: number;
  title: string;
  text: string;
  summary: string;
  warnings: string[];
  checked_on: string;
};

export function SourceLibrary({ documents, cards }: {
  documents: DocumentReview[];
  cards: { id: number; name: string; issuer: string }[];
}) {
  const [query, setQuery] = useState("");
  const [card, setCard] = useState("");
  const matches = documents.filter(d => (!card || String(d.card_id) === card) &&
    `${d.title} ${d.text} ${d.summary}`.toLowerCase().includes(query.toLowerCase()));
  if (!documents.length) return null;
  return <section id="source-library" className="space-y-4">
    <div className="rounded-2xl border bg-card p-5 shadow-sm">
      <p className="text-xs font-medium uppercase tracking-widest text-muted-foreground">Your imported documents</p>
      <h2 className="mt-2 text-2xl font-semibold">Rewards, benefits & promos</h2>
      <p className="mt-3 text-sm text-muted-foreground">{documents.length} documents loaded locally. Search for a merchant or benefit, or filter by card. These are source references awaiting verification, not active calculator rules or confirmed offers in your digest.</p>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <label className="text-sm">Search documents<input className="mt-2 w-full rounded-lg border bg-background px-3 py-2.5" value={query} onChange={e => setQuery(e.target.value)} placeholder="Merchant, dining, travel, warranty…" /></label>
        <label className="text-sm">Filter by card<select className="mt-2 w-full rounded-lg border bg-background px-3 py-2.5" value={card} onChange={e => setCard(e.target.value)}><option value="">All cards</option>{cards.filter(c => documents.some(d => d.card_id === c.id)).map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
      </div>
      <p className="mt-3 text-xs text-muted-foreground">Showing {matches.length} of {documents.length} documents. Import date records when the supplied copy was checked, not when an issuer offer became effective.</p>
    </div>
    <div className="grid items-start gap-4 lg:grid-cols-2">{matches.map(d => <article id={`source-${d.source_key}`} key={d.source_key} className="rounded-2xl border bg-card p-5 shadow-sm">
      <p className="text-xs text-muted-foreground">{cards.find(c => c.id === d.card_id)?.name}</p>
      <h3 className="mt-1 font-semibold">{d.title}</h3>
      <p className="mt-3 whitespace-pre-line text-sm leading-relaxed">{d.summary}</p>
      <p className="mt-3 text-xs text-muted-foreground">Source label: {d.source_key} · Copy checked {d.checked_on}</p>
      <details className="mt-4 rounded-lg border border-border bg-muted p-3 text-sm text-foreground"><summary className="cursor-pointer font-medium">Needs review · {d.warnings.length} notes</summary><ul className="mt-2 list-disc space-y-2 pl-5">{d.warnings.map((w,i) => <li key={i}>{w}</li>)}</ul></details>
      <details className="mt-4 text-sm"><summary className="cursor-pointer font-medium">Read imported source text</summary><p className="mt-2 text-xs text-muted-foreground">Personal account lines removed. PDF columns, repeated text and image-only logos may not extract correctly; verify the original before saving terms.</p><pre className="mt-3 max-h-96 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-muted p-4 font-sans text-xs leading-relaxed">{d.text}</pre></details>
    </article>)}</div>
    {!matches.length && <p className="p-5 text-sm text-muted-foreground">No matching documents. Try another merchant or clear the filters.</p>}
  </section>;
}
