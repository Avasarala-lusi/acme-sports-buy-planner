import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowUp, Check, ChevronRight, X } from "lucide-react";
import { api } from "../api/client";
import type { AgentProposal, AgentReply } from "../api/types";
import { Button, cx } from "../components/ui";
import { useRun } from "../lib/run";

type ProposalState = "waiting" | "saving" | "saved" | "dismissed";
interface Turn { question: string; runId: string; reply?: AgentReply; error?: string; proposal?: ProposalState; note?: string }

// What each tool looked at, and where a person can see the same thing in the app.
const TOOLS: Record<string, { label: string; page: string }> = {
  get_plan_summary: { label: "Read the plan totals", page: "/" },
  compare_runs: { label: "Compared two weeks", page: "/" },
  find_lots: { label: "Searched the lots", page: "/" },
  explain_lot: { label: "Read why a lot was planned this way", page: "/" },
  get_customers: { label: "Looked up customers", page: "/" },
  get_factory_load: { label: "Checked factory load", page: "/capacity" },
  simulate_production_delay: { label: "Simulated a production delay", page: "/what-if" },
  simulate_customer_hold: { label: "Simulated a customer hold", page: "/what-if" },
  simulate_factory_switch: { label: "Simulated a factory switch", page: "/what-if" },
  simulate_factory_closure: { label: "Estimated a factory closure", page: "/drill" },
  get_demand_coverage: { label: "Checked demand coverage", page: "/impact" },
  get_load_forecast: { label: "Read the load forecast", page: "/forecast" },
  get_delivery_risk: { label: "Read the delivery risk", page: "/risk" },
  propose_change: { label: "Prepared a change", page: "/" },
};
const EXAMPLES = [
  "Which late lot costs the most, and why is it late?",
  "What happens if Indonesia closes?",
  "Which factories are close to full?",
];

async function save(p: AgentProposal): Promise<string> {
  if (p.action === "hold_customer") {
    await api.hold(p.run_id, p.customer_id!);
    return `Saved. ${p.customer_id} is on hold in ${p.run_id}.`;
  }
  const decision = p.action === "cancel_lot" ? "No-Go" : p.action === "delay_lot" ? "Delay" : "Buy";
  await api.setLot(p.run_id, p.lot_id!, decision, p.factory, "Suggested by the assistant, approved by the planner");
  // The engine re-checks capacity and minimums, and may send the lot to review instead of buying it.
  const lot = (await api.plan(p.run_id)).lots.find((l) => l.lot_id === p.lot_id);
  return decision === "Buy" && lot?.decision === "Review"
    ? `Saved, but the lot failed a planning check and now needs review: ${lot.warnings?.split(" | ").pop()}`
    : "Saved to the plan. You can undo it with Revert to automatic plan in the sidebar.";
}

/** Plain text with evidence markers like [E1] turned into buttons that open that evidence. */
function Answer({ text, onCite }: { text: string; onCite: (id: string) => void }) {
  return <div className="whitespace-pre-wrap leading-relaxed">
    {text.replace(/\*\*/g, "").split(/(\[E\d+(?:,\s*E\d+)*\])/).map((part, i) => /^\[E\d/.test(part)
      ? part.match(/E\d+/g)!.map((id) => (
        <button key={`${i}${id}`} onClick={() => onCite(id)} aria-label={`Show evidence ${id}`}
          className="mx-0.5 rounded bg-accent-soft px-1 font-mono text-[10px] text-accent hover:brightness-110">{id}</button>))
      : part)}
  </div>;
}

function Evidence({ item, open, onToggle }: { item: AgentReply["evidence"][number]; open: boolean; onToggle: () => void }) {
  const tool = TOOLS[item.tool] ?? { label: item.tool, page: "/" };
  const inputs = Object.entries(item.arguments).filter(([, v]) => v !== null && v !== false).map(([, v]) => String(v)).join(" · ");
  return <div className="rounded-lg border border-line">
    <button onClick={onToggle} aria-expanded={open} className="flex w-full items-center gap-2 px-2.5 py-1.5 text-left text-xs">
      <ChevronRight size={13} className={cx("shrink-0 text-faint transition", open && "rotate-90")} />
      <span className="font-mono text-[10px] text-accent">{item.id}</span>
      <span className="shrink-0">{tool.label}</span>
      <span className="truncate text-faint">{inputs}</span>
    </button>
    {open && <div className="border-t border-line p-2.5">
      <pre className="scroll-thin max-h-64 overflow-auto whitespace-pre-wrap break-words font-mono text-[11px] text-muted">{JSON.stringify(item.result, null, 2)}</pre>
      <Link to={tool.page} className="mt-2 inline-block text-xs text-accent hover:underline">Open this part of the app</Link>
    </div>}
  </div>;
}

export function Ask() {
  const { runId } = useRun();
  const qc = useQueryClient();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [question, setQuestion] = useState("");
  const [open, setOpen] = useState<string>();
  const end = useRef<HTMLDivElement>(null);
  const busy = turns.length > 0 && !turns[turns.length - 1].reply && !turns[turns.length - 1].error;
  const update = (i: number, patch: Partial<Turn>) => setTurns((all) => all.map((t, n) => (n === i ? { ...t, ...patch } : t)));

  useEffect(() => { end.current?.scrollIntoView({ block: "end", behavior: "smooth" }); }, [turns.length, busy]);

  async function ask(text: string) {
    const q = text.trim();
    if (!q || busy) return;
    const i = turns.length;
    const history = turns.filter((t) => t.reply).slice(-3).flatMap((t) => [
      { role: "user" as const, content: t.question }, { role: "assistant" as const, content: t.reply!.answer.slice(0, 4000) }]);
    setTurns((all) => [...all, { question: q, runId }]);
    setQuestion("");
    try {
      const reply = await api.askAgent(runId, q, history);
      update(i, { reply, proposal: reply.proposal ? "waiting" : undefined });
    } catch (error) {
      update(i, { error: error instanceof Error ? error.message : "Something went wrong. Try again." });
    }
  }

  async function approve(i: number, proposal: AgentProposal) {
    update(i, { proposal: "saving", note: undefined });
    try {
      const note = await save(proposal);
      await qc.invalidateQueries();
      update(i, { proposal: "saved", note });
    } catch (error) {
      update(i, { proposal: "waiting", note: `Not saved. ${error instanceof Error ? error.message : "Try again."}` });
    }
  }

  return <div className="flex min-h-0 flex-1 flex-col">
    <div className="scroll-thin min-h-0 flex-1 space-y-5 overflow-y-auto p-5 text-sm">
      {turns.length === 0 && <div>
        <p className="text-muted">Ask about the plan for {runId}. Answers come from the planning engine, with the evidence attached.</p>
        <div className="mt-4 flex flex-col items-start gap-2">
          {EXAMPLES.map((x) => <button key={x} onClick={() => void ask(x)}
            className="rounded-lg border border-line bg-panel px-3 py-2 text-left hover:border-accent/50">{x}</button>)}
        </div>
      </div>}
      {turns.map((t, i) => <div key={i} className="space-y-3">
        <div className="ml-auto w-fit max-w-[85%] rounded-2xl bg-sidebar px-3.5 py-2">{t.question}</div>
        {t.error && <p role="alert" className="text-warn">{t.error}</p>}
        {!t.reply && !t.error && <p role="status" className="animate-pulse text-muted">Checking the plan…</p>}
        {t.reply && <>
          <Answer text={t.reply.answer} onCite={(id) => setOpen(`${i}${id}`)} />
          {t.reply.unverified_numbers.length > 0 && <p className="flex gap-2 rounded-lg border border-warn/30 bg-warn-soft p-2.5 text-xs text-warn">
            <AlertTriangle size={14} className="shrink-0" /> Check before using: {t.reply.unverified_numbers.join(", ")} could not be matched to the evidence.</p>}
          {t.reply.proposal && t.proposal !== "dismissed" && <div className="rounded-xl border border-accent/40 p-3.5">
            <div className="text-xs text-muted">{t.proposal === "saved" ? "Approved change" : "Change waiting for your approval"}</div>
            <div className="mt-1 break-words font-medium">{t.reply.proposal.summary}</div>
            {t.reply.proposal.warnings.map((w) => <p key={w} className="mt-2 flex gap-2 text-xs text-warn"><AlertTriangle size={14} className="shrink-0" /> {w}</p>)}
            {t.note && <p role="status" className="mt-2 text-xs text-muted">{t.note}</p>}
            {t.proposal !== "saved" && <div className="mt-3 flex gap-2">
              <Button variant="primary" disabled={t.proposal === "saving"} onClick={() => void approve(i, t.reply!.proposal!)}>
                <Check size={14} /> {t.proposal === "saving" ? "Saving…" : "Approve and save"}</Button>
              <Button disabled={t.proposal === "saving"} onClick={() => update(i, { proposal: "dismissed" })}><X size={14} /> Dismiss</Button>
            </div>}
          </div>}
          {t.reply.evidence.length > 0 && <div className="space-y-1.5">
            {t.reply.evidence.map((e) => <Evidence key={e.id} item={e} open={open === `${i}${e.id}`}
              onToggle={() => setOpen((v) => (v === `${i}${e.id}` ? undefined : `${i}${e.id}`))} />)}
          </div>}
          <p className="text-[11px] text-faint">{t.runId} · {t.reply.seconds.toFixed(1)} s{t.reply.usage.cost_usd != null && ` · $${t.reply.usage.cost_usd.toFixed(4)}`}</p>
        </>}
      </div>)}
      <div ref={end} />
    </div>
    <form onSubmit={(e) => { e.preventDefault(); void ask(question); }} className="flex items-center gap-2 border-t border-line p-3">
      <input aria-label="Your question" value={question} maxLength={500} placeholder="Ask about this plan" onChange={(e) => setQuestion(e.target.value)}
        className="h-10 min-w-0 flex-1 rounded-lg border border-line bg-panel px-3 text-sm outline-none focus:border-accent" />
      <button type="submit" aria-label="Send" disabled={busy || !question.trim()}
        className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-accent text-[#04110e] disabled:opacity-40"><ArrowUp size={18} /></button>
    </form>
  </div>;
}
