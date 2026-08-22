import { FormEvent, useEffect, useState } from "react";
import { askControlTower, COMMAND_EXAMPLES, type CommandAnswer } from "../lib/command";
import { Card, EmptyState, ErrorState, Skeleton } from "../ui/primitives";
import type { View } from "../types";

export function CommandPage({
  onOpen,
  onNavigate,
}: {
  onOpen: (id: string) => void;
  onNavigate: (view: View) => void;
}) {
  const [query, setQuery] = useState("");
  const [answer, setAnswer] = useState<CommandAnswer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const run = async (text: string) => {
    setBusy(true);
    setError("");
    try {
      const result = await askControlTower(text);
      setAnswer(result);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (query.trim()) run(query.trim());
  };

  useEffect(() => {
    const preset = sessionStorage.getItem("reroute.command");
    if (preset) {
      sessionStorage.removeItem("reroute.command");
      setQuery(preset);
      run(preset);
    }
  }, []);

  return (
    <>
      <div className="page-head">
        <div>
          <p className="eyebrow">AI command center</p>
          <h1>Ask the control tower</h1>
          <p className="sub">Answers are structured cards from live APIs. The LLM is not asked to invent numbers.</p>
        </div>
      </div>
      <Card>
        <form onSubmit={submit}>
          <input className="command-input" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="What is the biggest risk in my network?" aria-label="Ask the control tower" />
        </form>
        <div className="chips">
          {COMMAND_EXAMPLES.map((item) => (
            <button key={item} className="chip" type="button" onClick={() => { setQuery(item); run(item); }}>
              {item}
            </button>
          ))}
        </div>
      </Card>
          {busy && <Card title="Reading network state"><Skeleton rows={3} variant="lines" /></Card>}
      {error && <ErrorState title="Unable to answer" reason={error} onRetry={() => query && run(query)} />}
      {answer && !busy && (
        <>
          <p className="sub">{answer.summary}</p>
          {answer.cards.map((card) => (
            <Card key={card.title} eyebrow={card.kind.replaceAll("_", " ")} title={card.title}>
              <p>{card.body}</p>
              {card.facts.map((fact) => (
                <div className="metric-row" key={fact.label}><span>{fact.label}</span><strong>{fact.value}</strong></div>
              ))}
              <div className="actions">
                {card.incidentId && (
                  <button className="btn primary" type="button" onClick={() => onOpen(card.incidentId!)}>
                    Review incident
                  </button>
                )}
                {card.href && (
                  <button className="btn ghost" type="button" onClick={() => onNavigate(card.href as View)}>
                    Open {card.href}
                  </button>
                )}
              </div>
            </Card>
          ))}
          {!answer.cards.length && <EmptyState title="No structured result" items={["Try one of the example queries"]} />}
        </>
      )}
    </>
  );
}
