import { createContext, useContext, useState, type ReactNode } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Factory, Play } from "lucide-react";
import { api } from "../api/client";
import { PlanCompare } from "../components/PlanCompare";
import { Button, Card, ErrorBox, Kpi, Loading, PageHeader, SectionTitle, Select, fieldClass } from "../components/ui";
import { int, pct } from "../lib/format";

const short = (f: string) => f.replace("ACME-", "");

function useDrillSession() {
  const [inputs, setInputs] = useState({
    factory: "ACME-VN01", start: "2026-09-01", end: "2026-10-31", weight: 0.25,
  });
  const run = useMutation({
    mutationFn: ({ factory, start, end, weight }: typeof inputs) => api.drill(factory, start, end, weight),
  });
  return { inputs, setInputs, run };
}

const DrillSession = createContext<ReturnType<typeof useDrillSession> | null>(null);

// Keep the form and request alive while the router changes pages.
export function DrillProvider({ children }: { children: ReactNode }) {
  const session = useDrillSession();
  return <DrillSession.Provider value={session}>{children}</DrillSession.Provider>;
}

export function useDrill() {
  const session = useContext(DrillSession);
  if (!session) throw new Error("DrillProvider is required");
  return session;
}

export function Drill() {
  const factories = useQuery({ queryKey: ["factories"], queryFn: api.factories, staleTime: Infinity });
  const { inputs, setInputs, run } = useDrill();
  const { factory, start, end, weight } = inputs;
  const r = run.data;
  const change = (before: number, after: number) => `${after > before ? "+" : ""}${int(after - before)}`;

  return (
    <>
      <PageHeader eyebrow="Disruption drill" title="What if a factory closes?"
        subtitle="Compare how the rule engine and rolling optimizer handle a factory closure over the supplied planning history. Each closed weekday removes one fifth of that week’s factory capacity." />

      <Card className="mb-5 p-5">
        <div className="flex flex-wrap items-end gap-3">
          <Select label="Factory" value={factory} onChange={(e) => setInputs({ ...inputs, factory: e.target.value })}>
            {(factories.data ?? []).map((f) => <option key={f.factory_id} value={f.factory_id}>{short(f.factory_id)} · {f.country}</option>)}
          </Select>
          <label className="flex flex-col gap-1 text-xs text-muted">Closed from
            <input type="date" className={fieldClass} value={start} onChange={(e) => setInputs({ ...inputs, start: e.target.value })} /></label>
          <label className="flex flex-col gap-1 text-xs text-muted">to
            <input type="date" className={fieldClass} value={end} onChange={(e) => setInputs({ ...inputs, end: e.target.value })} /></label>
          <Select label="Optimizer weight" value={weight} onChange={(e) => setInputs({ ...inputs, weight: Number(e.target.value) })}>
            <option value={0}>0 · Cost focus</option>
            <option value={0.25}>0.25</option>
            <option value={0.5}>0.5</option>
            <option value={0.75}>0.75</option>
            <option value={1}>1 · On-time focus</option>
          </Select>
          <Button variant="primary" onClick={() => run.mutate(inputs)} disabled={run.isPending || !factories.data?.some((f) => f.factory_id === factory) || !start || !end || end < start}>
            <Play size={14} /> Run drill
          </Button>
          <span className="text-xs text-faint">A new scenario can take several minutes. You can visit other pages while it runs.</span>
        </div>
      </Card>

      {factories.error && <ErrorBox error={factories.error} />}
      {run.isPending && <Loading label={`Running ${short(run.variables.factory)} closure from ${run.variables.start} to ${run.variables.end}…`} />}
      {run.error && <ErrorBox error={run.error} />}
      {r && !run.isPending && (
        <>
          <div className="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Kpi icon={Factory} label="Closure" value={`${short(r.factory)} · ${r.business_days_closed} weekdays`} sub={`${r.start} to ${r.end} · ${r.weeks_affected} affected weeks`} />
            <Kpi label="Normal rule-plan lots in affected weeks" value={int(r.affected_lots)} sub={`${int(r.affected_units)} units across those lots`} />
            <Kpi label="Change in units bought · rule engine" value={change(r.plans.rules.units_bought, r.plans.rules_disrupted.units_bought)}
              sub={`on time ${pct(r.plans.rules.on_time_pct_of_firm, 1)} → ${pct(r.plans.rules_disrupted.on_time_pct_of_firm, 1)}`} />
            <Kpi label="Change in units bought · optimizer" value={change(r.plans.optimiser.units_bought, r.plans.optimiser_disrupted.units_bought)}
              sub={`on time ${pct(r.plans.optimiser.on_time_pct_of_firm, 1)} → ${pct(r.plans.optimiser_disrupted.on_time_pct_of_firm, 1)}`} />
          </div>
          <Card className="mb-5 p-5">
            <SectionTitle hint={`Same eligible demand · optimizer weight ${r.weight}`}>Response</SectionTitle>
            {Object.entries(r.validation).some(([, v]) => !v.passed) && (
              <p className="mb-3 text-sm text-warn">
                Checks require review for {Object.entries(r.validation).filter(([, v]) => !v.passed)
                  .map(([key, v]) => `${key.replaceAll("_", " ")} (${v.rule_violations} rule violations, ${v.solver_fallbacks} solver fallbacks)`).join(", ")}.
              </p>
            )}
            <PlanCompare rows={r.plans} highlight="optimiser_disrupted" columns={[
              { key: "rules", label: "Rules", sub: "normal" }, { key: "rules_disrupted", label: "Rules", sub: "closure" },
              { key: "optimiser", label: "Optimiser", sub: "normal" }, { key: "optimiser_disrupted", label: "Optimiser", sub: "closure" }]} />
          </Card>
          <Card className="p-5">
            <SectionTitle hint="units by factory with the closure">Where the work goes</SectionTitle>
            <div className="grid gap-4 md:grid-cols-2">
              {(["rules_disrupted", "optimiser_disrupted"] as const).map((k) => {
                const base = k === "rules_disrupted" ? r.by_factory.rules : r.by_factory.optimiser;
                return (
                  <div key={k}>
                    <div className="mb-2 text-sm font-medium">{k === "rules_disrupted" ? "Rule engine" : "Optimiser"}</div>
                    {[...new Set([...base, ...r.by_factory[k]].map((f) => f.factory_id))].sort().map((id) => {
                      const before = base.find((b) => b.factory_id === id)?.units ?? 0;
                      const units = r.by_factory[k].find((f) => f.factory_id === id)?.units ?? 0;
                      const delta = units - before;
                      return (
                        <div key={id} className="flex justify-between border-b border-line/60 py-1.5 text-sm last:border-0">
                          <span>{short(id)}</span>
                          <span className="font-num">{int(units)} <span className="text-muted">({delta >= 0 ? "+" : ""}{int(delta)})</span></span>
                        </div>
                      );
                    })}
                  </div>
                );
              })}
            </div>
          </Card>
        </>
      )}
      {!r && !run.isPending && !run.error && (
        <Card className="p-5 text-sm text-muted">Pick a factory and a date range. The replay treats the closure as known from the start and measures capacity by production week.</Card>
      )}
    </>
  );
}
