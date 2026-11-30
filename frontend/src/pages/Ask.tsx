import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Button, Card, ErrorBox, Loading, PageHeader, fieldClass } from "../components/ui";
import { useRun } from "../lib/run";
import { interpretDelay } from "../lib/delayQuestion";
import { assistantPages, type AssistantProposal } from "../lib/assistant";
import { DelayScenario, HoldScenario, SwapScenario } from "./WhatIf";
import { useDrill } from "./Drill";

export function Ask({ embedded = false }: { embedded?: boolean }) {
  const { runId } = useRun();
  return <AskForRun key={runId} runId={runId} embedded={embedded} />;
}

function AskForRun({ runId, embedded }: { runId: string; embedded: boolean }) {
  const [question, setQuestion] = useState("");
  const [proposal, setProposal] = useState<AssistantProposal>();
  const [confirmed, setConfirmed] = useState<AssistantProposal>();
  const [message, setMessage] = useState("");
  const [interpreting, setInterpreting] = useState(false);
  const navigate = useNavigate();
  const drill = useDrill();
  const factories = useQuery({ queryKey: ["factories"], queryFn: api.factories, staleTime: Infinity });
  const plan = useQuery({ queryKey: ["plan", runId], queryFn: () => api.plan(runId) });
  const lots = plan.data?.lots.filter(l => l.auto_decision === "Buy") ?? [];

  async function interpret() {
    setConfirmed(undefined); setProposal(undefined); setMessage(""); setInterpreting(true);
    try {
      const local = interpretDelay(question, factories.data ?? []);
      const result = local.proposal
        ? { proposal: { intent: "production_delay" as const, ...local.proposal } }
        : await api.interpretQuestion(runId, question);
      const p = result.proposal;
      if (!p) { setMessage("message" in result ? result.message ?? "Please add the missing details." : "Please add the missing details."); return; }
      if (p.intent === "production_delay" && !lots.some(l => l.assigned_factory === p.factory)) {
        setMessage("This factory has no automatic purchase lots in the selected run. Choose another factory or run."); return;
      }
      if (p.intent === "customer_hold") {
        const customers = await api.customers(runId);
        const term = p.customer.trim().toLowerCase();
        const exact = customers.filter(c => c.customer_id.toLowerCase() === term || c.name?.toLowerCase() === term);
        const matches = exact.length ? exact : customers.filter(c => `${c.customer_id} ${c.name ?? ""}`.toLowerCase().includes(term));
        if (matches.length !== 1) {
          setMessage(matches.length ? `Several accounts match. Please use one customer ID: ${matches.slice(0, 6).map(c => c.customer_id).join(", ")}.` : "No matching customer in this run. Copy the customer ID from Test a change → Hold a customer."); return;
        }
        p.customer_id = matches[0].customer_id;
        p.customer = `${matches[0].name ?? "Customer"} (${matches[0].customer_id})`;
      }
      if (p.intent === "factory_switch") {
        const lot = plan.data?.lots.find(l => l.lot_id === p.lot_id);
        if (!lot) { setMessage("That exact lot ID is not in the selected run. Copy the full lot ID from the buy plan."); return; }
        if (lot.assigned_factory === p.factory) { setMessage("This lot is already assigned to that factory."); return; }
        if (!lot.certified_factories?.includes(p.factory)) { setMessage("That factory is not certified for this lot. Choose a certified factory in Test a change."); return; }
      }
      if (p.intent === "open_page" && assistantPages[p.page]?.path !== p.path) {
        setMessage("That page is not available. Please choose an existing planning page."); return;
      }
      setProposal(p);
    } catch (error) {
      setMessage(`${error instanceof Error ? error.message : "Question interpretation failed."} Familiar delay questions still work locally; other tools remain available from the menu.`);
    } finally { setInterpreting(false); }
  }

  function confirm() {
    if (!proposal) return;
    if (proposal.intent === "open_page") {
      navigate(assistantPages[proposal.page].path);
      setMessage(`Opened ${assistantPages[proposal.page].title}. Close the assistant to view the page.`);
    } else if (proposal.intent === "factory_closure") {
      if (drill.run.isPending) { setMessage("A drill is already running. Wait for it to finish before preparing another."); return; }
      drill.setInputs({ ...drill.inputs, factory: proposal.factory, start: proposal.start, end: proposal.end });
      navigate("/drill");
      setMessage("Closure dates are ready on Disruption drill. Close the assistant and select Run drill to start the historical comparison. Existing results stay visible until a new run completes.");
    }
    setConfirmed(proposal);
  }

  const summary = proposal?.intent === "production_delay" ? `Preview a ${proposal.days}-day production delay at ${proposal.factory} for ${runId}.`
    : proposal?.intent === "customer_hold" ? `Preview a hold for ${proposal.customer} in ${runId}. No other customer account will be held.`
    : proposal?.intent === "factory_switch" ? `Preview moving ${proposal.lot_id} to ${proposal.factory} in ${runId}. The tool will check capacity and minimums.`
    : proposal?.intent === "factory_closure" ? `Prepare a closure of ${proposal.factory} from ${proposal.start} to ${proposal.end}. This compares historical plans and can take several minutes. It does not change your buy plan.`
    : proposal?.intent === "open_page" ? `Open ${assistantPages[proposal.page].title}. ${assistantPages[proposal.page].scope}. Results are shown on the page.` : "";

  return <>
    {!embedded && <PageHeader eyebrow="Planning assistant" title="Ask in plain English" subtitle="Describe a scenario or ask to open an analysis. Review the details before continuing." />}
    <Card className="mb-5 space-y-4 p-5">
      <form onSubmit={e => { e.preventDefault(); void interpret(); }} className="space-y-3">
        <label className="flex flex-col gap-2 text-sm">Your question
          <input className={fieldClass} value={question} maxLength={300} disabled={interpreting} placeholder="What if Vietnam is two weeks late?"
            onChange={e => { setQuestion(e.target.value); setProposal(undefined); setConfirmed(undefined); setMessage(""); }} />
        </label>
        <p className="text-sm text-muted">Try a production delay, customer hold, lot factory switch, or factory closure with exact dates. You can also ask to open forecast, capacity, coverage, risk, benchmark, or export.</p>
        <p className="text-xs text-muted">Familiar delay phrases work locally. Other questions are sent to OpenAI when configured. The assistant prepares one action at a time; it does not automatically save plan changes.</p>
        <Button type="submit" disabled={interpreting || !question.trim() || !factories.data || !plan.data}>{interpreting ? "Understanding question…" : "Review question"}</Button>
      </form>
      {factories.error && <ErrorBox error={factories.error} />}{plan.error && <ErrorBox error={plan.error} />}
      {(factories.isLoading || plan.isLoading) && <Loading />}
      {message && <p role="status" className="text-sm text-warn">{message}</p>}
      {proposal && !confirmed && <div className="space-y-3"><p>{summary}</p>
        <Button variant="primary" onClick={confirm}>{proposal.intent === "open_page" ? "Confirm and open page" : proposal.intent === "factory_closure" ? "Confirm and prepare drill" : "Confirm and preview"}</Button>
      </div>}
    </Card>
    {confirmed?.intent === "production_delay" && <DelayScenario key={JSON.stringify(confirmed)} runId={runId} lots={lots} initial={confirmed} />}
    {confirmed?.intent === "customer_hold" && <HoldScenario key={JSON.stringify(confirmed)} runId={runId} draft={!plan.data?.is_buying_run} initialCustomer={confirmed.customer_id} />}
    {confirmed?.intent === "factory_switch" && <SwapScenario key={JSON.stringify(confirmed)} runId={runId} lots={plan.data?.lots ?? []} draft={!plan.data?.is_buying_run} initial={confirmed} />}
  </>;
}
