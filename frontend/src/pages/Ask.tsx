import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Button, Card, ErrorBox, Loading, PageHeader, fieldClass } from "../components/ui";
import { useRun } from "../lib/run";
import { interpretDelay, type DelayQuestion } from "../lib/delayQuestion";
import { DelayScenario } from "./WhatIf";

export function Ask({ embedded = false }: { embedded?: boolean }) {
  const { runId } = useRun();
  return <AskForRun key={runId} runId={runId} embedded={embedded} />;
}

function AskForRun({ runId, embedded }: { runId: string; embedded: boolean }) {
  const [question, setQuestion] = useState("");
  const [proposal, setProposal] = useState<DelayQuestion>();
  const [confirmed, setConfirmed] = useState<DelayQuestion>();
  const [message, setMessage] = useState("");
  const factories = useQuery({ queryKey: ["factories"], queryFn: api.factories, staleTime: Infinity });
  const plan = useQuery({ queryKey: ["plan", runId], queryFn: () => api.plan(runId) });
  const lots = plan.data?.lots.filter(l => l.auto_decision === "Buy") ?? [];

  function interpret() {
    const result = interpretDelay(question, factories.data ?? []);
    setConfirmed(undefined);
    setProposal(undefined);
    if (!result.proposal) {
      setMessage(result.message);
    } else if (!lots.some(l => l.assigned_factory === result.proposal.factory)) {
      setMessage("This factory has no automatic purchase lots in the selected run. Choose another factory or run.");
    } else {
      setProposal(result.proposal);
      setMessage("");
    }
  }

  return <>
    {!embedded && <PageHeader eyebrow="What-if simulator" title="Ask in plain English"
      subtitle="Describe a production delay for the selected run. Review the details, then run the delivery simulation." />}
    <Card className="mb-5 space-y-4 p-5">
      <form onSubmit={e => { e.preventDefault(); interpret(); }} className="space-y-3">
        <label className="flex flex-col gap-2 text-sm">
          Your question
          <input className={fieldClass} value={question} maxLength={300}
            placeholder="What if Vietnam is two weeks late?"
            onChange={e => { setQuestion(e.target.value); setProposal(undefined); setConfirmed(undefined); setMessage(""); }} />
        </label>
        <p className="text-sm text-muted">Supports one factory and a production delay of 1–60 days. Use a country or factory ID.</p>
        <Button type="submit" disabled={!question.trim() || !factories.data || !plan.data}>Review question</Button>
      </form>
      {factories.error && <ErrorBox error={factories.error} />}
      {plan.error && <ErrorBox error={plan.error} />}
      {(factories.isLoading || plan.isLoading) && <Loading />}
      {message && <p role="status" className="text-sm text-warn">{message}</p>}
      {proposal && !confirmed && <div className="space-y-3">
        <p>Simulate a {proposal.days}-day production delay at {proposal.factory} for {runId}.</p>
        <Button variant="primary" onClick={() => setConfirmed(proposal)}>Confirm and run simulation</Button>
      </div>}
    </Card>
    {confirmed && <DelayScenario key={JSON.stringify(confirmed)} runId={runId} lots={lots} initial={confirmed} />}
  </>;
}
