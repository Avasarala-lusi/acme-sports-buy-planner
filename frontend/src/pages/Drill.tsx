import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Factory, Play } from "lucide-react";
import { api } from "../api/client";
import { PlanCompare } from "../components/PlanCompare";
import { Button, Card, ErrorBox, Kpi, Loading, PageHeader, SectionTitle, Select, fieldClass } from "../components/ui";
import { int, pct } from "../lib/format";

const short = (f: string) => f.replace("ACME-", "");

export function Drill() {
  const factories = useQuery({ queryKey: ["factories"], queryFn: api.factories, staleTime: Infinity });
  const [factory, setFactory] = useState("ACME-VN01");
  const [start, setStart] = useState("2026-09-01");
  const [end, setEnd] = useState("2026-10-31");
  const [weight, setWeight] = useState(0.25);
  const run = useMutation({ mutationFn: () => api.drill(factory, start, end, weight) });
  const r = run.data;
  const change = (before: number, after: number) => `${after > before ? "+" : ""}${int(after - before)}`;

  return (
    <>
      <PageHeader eyebrow="Disruption drill" title="What if a factory closes?"
        subtitle="Compare how the rule engine and rolling optimizer handle a factory closure over the supplied planning history. Each closed weekday removes one fifth of that week’s factory capacity." />

      <Card className="mb-5 p-5">
        <div className="flex flex-wrap items-end gap-3">
          <Select label="Factory" value={factory} onChange={(e) => setFactory(e.target.value)}>
            {(factories.data ?? []).map((f) => <option key={f.factory_id} value={f.factory_id}>{short(f.factory_id)} · {f.country}</option>)}
          </Select>
          <label className="flex flex-col gap-1 text-xs text-muted">Closed from
            <input type="date" className={fieldClass} value={start} onChange={(e) => setStart(e.target.value)} /></label>
          <label className="flex flex-col gap-1 text-xs text-muted">to
            <input type="date" className={fieldClass} value={end} onChange={(e) => setEnd(e.target.value)} /></label>
          <Select label="Optimizer weight" value={weight} onChange={(e) => setWeight(Number(e.target.value))}>
            <option value={0}>0 · Cost focus</option>
            <option value={0.25}>0.25</option>
            <option value={0.5}>0.5</option>
            <option value={0.75}>0.75</option>
            <option value={1}>1 · On-time focus</option>
          </Select>
          <Button variant="primary" onClick={() => run.mutate()} disabled={run.isPending || !factories.data?.some((f) => f.factory_id === factory) || !start || !end || end < start}>
            <Play size={14} /> Run drill
          </Button>
          <span className="text-xs text-faint">A new scenario can take several minutes.</span>
        </div>
      </Card>

      {factories.error && <ErrorBox error={factories.error} />}
      {run.isPending && <Loading label="Replaying both plans with and without the closure…" />}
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
