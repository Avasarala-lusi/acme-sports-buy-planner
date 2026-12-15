import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, ChevronLeft, ChevronRight, Monitor, Moon, RotateCcw, Search, ShoppingCart, Sun } from "lucide-react";
import { api } from "../api/client";
import { sections, type Section } from "../lib/pages";
import { useRun } from "../lib/run";
import { useTheme, type ThemeChoice } from "../lib/theme";
import { date, shortDate } from "../lib/format";
import { AskAssistant } from "./AskAssistant";
import { CommandPalette } from "./CommandPalette";
import { cx } from "./ui";

function NavItem({ section, active }: { section: Section; active: boolean }) {
  const Icon = section.icon;
  return (
    <Link to={section.tabs[0].to} aria-current={active ? "page" : undefined}
      className={cx("flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] transition",
        active ? "bg-sidebar font-medium text-ink" : "text-muted hover:bg-sidebar/60 hover:text-ink")}>
      <Icon size={15} className={active ? "text-accent" : "text-faint"} /> {section.label}
    </Link>
  );
}

function SectionTabs({ section }: { section: Section }) {
  if (section.tabs.length < 2) return null;
  return (
    <nav aria-label={`${section.label} pages`} className="scroll-thin relative z-10 flex shrink-0 gap-5 overflow-x-auto border-b border-line px-6 md:px-8">
      {section.tabs.map((t) => (
        <NavLink key={t.to} to={t.to} end={t.to === "/"}
          className={({ isActive }) => cx("-mb-px shrink-0 border-b-2 py-2.5 text-[13px] transition",
            isActive ? "border-accent font-medium text-ink" : "border-transparent text-muted hover:text-ink")}>
          {t.label}
        </NavLink>
      ))}
    </nav>
  );
}

function ThemeToggle() {
  const { choice, setChoice } = useTheme();
  const opts: { v: ThemeChoice; icon: typeof Sun; label: string }[] = [
    { v: "light", icon: Sun, label: "Light" }, { v: "system", icon: Monitor, label: "System" }, { v: "dark", icon: Moon, label: "Dark" },
  ];
  return (
    <div className="flex rounded-lg border border-line bg-panel p-0.5" role="radiogroup" aria-label="Theme">
      {opts.map(({ v, icon: Icon, label }) => (
        <button key={v} role="radio" aria-checked={choice === v} title={label} onClick={() => setChoice(v)}
          className={cx("grid h-6 w-6 place-items-center rounded-md transition", choice === v ? "bg-sidebar text-ink" : "text-faint hover:text-ink")}>
          <Icon size={14} />
        </button>
      ))}
    </div>
  );
}

export function Layout() {
  const { runs, run, runId, setRunId } = useRun();
  const qc = useQueryClient();
  const { data: featureFlags } = useQuery({ queryKey: ["features"], queryFn: api.features, staleTime: Infinity });
  const visible = sections
    .map((section) => ({ ...section, tabs: section.tabs.filter((t) => !t.feature || !!featureFlags?.[t.feature]) }))
    .filter((section) => section.tabs.length > 0);
  const location = useLocation();
  const [palette, setPalette] = useState(false);
  const { data: plan } = useQuery({ queryKey: ["plan", runId], queryFn: () => api.plan(runId) });
  const revert = useMutation({
    mutationFn: () => api.revertWeek(runId),
    onSuccess: () => qc.invalidateQueries(),
  });

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette((v) => !v); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const idx = runs.findIndex((r) => r.run_id === runId);
  const step = (d: number) => { const r = runs[idx + d]; if (r) setRunId(r.run_id); };
  const nextBuying = runs.slice(idx + 1).find((r) => r.is_buying_run);
  const purchaseRun = runs.find(r => r.run_id === plan?.buying_run_id) ?? run;
  const section = visible.find((x) => x.tabs.some((t) => t.to === location.pathname));
  const tab = section?.tabs.find((t) => t.to === location.pathname);
  const PageIcon = section?.icon;
  const palettePages = visible.flatMap((x) => x.tabs.map((t) => ({ to: t.to, label: x.tabs.length > 1 ? `${x.label} · ${t.label}` : t.label })));

  return (
    <div className="flex h-full">
      {/* ---------------- sidebar */}
      <aside className="hidden w-60 shrink-0 flex-col border-r border-line bg-canvas md:flex">
        <div className="flex items-center gap-2 px-4 pb-4 pt-4">
          <div className="grid h-7 w-7 place-items-center rounded-lg bg-accent text-[#04110e]"><ShoppingCart size={14} strokeWidth={2.5} /></div>
          <span className="text-[15px] font-semibold tracking-[-0.02em]">ACME<span className="text-faint">/</span>buy</span>
        </div>

        <div className="px-3">
          <div className="flex items-center gap-2 rounded-lg border border-line px-2.5 py-1.5 text-[13px]">
            <span className="grid h-5 w-5 place-items-center rounded bg-sidebar font-mono text-[10px] text-muted">AS</span>
            <span className="flex-1 truncate">Acme Sports</span>
            {run?.season && <span className="rounded border border-line px-1 font-mono text-[10px] text-faint">{run.season}</span>}
          </div>
          <button onClick={() => setPalette(true)}
            className="mt-2 flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-[13px] text-muted hover:bg-sidebar hover:text-ink">
            <Search size={15} className="text-faint" /> Search
            <kbd className="ml-auto rounded border border-line px-1 font-mono text-[10px] text-faint">⌘K</kbd>
          </button>
        </div>

        <nav aria-label="Main" className="mt-4 flex flex-1 flex-col gap-0.5 px-3 pb-3">
          {visible.filter((x) => !x.footer).map((x) => <NavItem key={x.label} section={x} active={x === section} />)}
          <div className="mt-auto">
            {visible.filter((x) => x.footer).map((x) => <NavItem key={x.label} section={x} active={x === section} />)}
          </div>
        </nav>

        {plan && plan.manual_changes > 0 && (
          <div className="mx-3 mb-2 rounded-xl border border-manual/25 bg-manual-soft p-3 text-xs">
            <div className="font-medium text-manual">{plan.manual_changes} manual change{plan.manual_changes > 1 ? "s" : ""} this week</div>
            <button className="mt-1.5 inline-flex items-center gap-1.5 text-muted hover:text-ink" onClick={() => revert.mutate()} disabled={revert.isPending}>
              <RotateCcw size={12} /> Revert to automatic plan
            </button>
          </div>
        )}
        {run && (
          <div className="mx-3 mb-3 rounded-xl border border-line p-3">
            <div className="mb-2 flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.12em] text-faint">
              <span className="flex items-center gap-1.5"><CalendarClock size={12} /> {run.is_buying_run ? "Buying run" : "Draft week"}</span>
              {plan && <span>{plan.buying_window.replace("WIN-", "")}</span>}
            </div>
            <dl className="space-y-1 text-xs">
              {[
                ["Freeze", run.mrp_freeze_datetime_utc],
                ["Go / No-Go", purchaseRun?.go_nogo_date ?? run.go_nogo_date],
                ["Formal PO", plan?.buy_date ?? run.po_execution_date],
                ["Factory confirms", purchaseRun?.factory_confirm_deadline ?? run.factory_confirm_deadline],
              ].map(([k, v]) => (
                <div key={k} className="flex justify-between gap-2">
                  <dt className="text-muted">{k}</dt>
                  <dd className="font-mono text-[11px] text-ink">{shortDate(v)}</dd>
                </div>
              ))}
            </dl>
            {!run.is_buying_run && plan && <p className="mt-2 text-[10px] text-faint">Freeze is this planning run; other dates refer to its next formal buying window.</p>}
            {nextBuying && (
              <button onClick={() => setRunId(nextBuying.run_id)}
                className="mt-2.5 w-full rounded-lg border border-line py-1 text-xs text-muted hover:border-accent/40 hover:text-accent">
                Next buying run · {nextBuying.run_id.replace("MRP-", "")} →
              </button>
            )}
          </div>
        )}
      </aside>

      {/* ---------------- main */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center gap-3 border-b border-line bg-canvas/85 px-6 backdrop-blur-xl">
          <div className="flex min-w-0 items-center gap-2 text-[13px]">
            {PageIcon && <PageIcon size={15} className="text-faint" />}
            <span className="truncate font-medium">{section?.label}</span>
            <span className="hidden truncate text-faint lg:inline">· {tab?.hint}</span>
          </div>

          <div className="ml-auto flex items-center gap-2">
            <div className="flex items-center rounded-lg border border-line bg-panel">
              <button aria-label="Previous week" disabled={idx <= 0} onClick={() => step(-1)}
                className="grid h-8 w-7 place-items-center text-muted hover:text-ink disabled:opacity-30"><ChevronLeft size={15} /></button>
              <label className="sr-only" htmlFor="run">MRP run</label>
              <select id="run" value={runId} onChange={(e) => setRunId(e.target.value)}
                className="h-8 max-w-[240px] cursor-pointer border-x border-line bg-transparent px-2 font-mono text-xs outline-none">
                {runs.map((r) => (
                  <option key={r.run_id} value={r.run_id}>
                    {r.is_buying_run ? "● " : "○ "}{r.run_id} · {date(r.mrp_freeze_datetime_utc)}
                  </option>
                ))}
              </select>
              <button aria-label="Next week" disabled={idx >= runs.length - 1} onClick={() => step(1)}
                className="grid h-8 w-7 place-items-center text-muted hover:text-ink disabled:opacity-30"><ChevronRight size={15} /></button>
            </div>
            {plan && (
              plan.is_buying_run
                ? <span className="hidden items-center gap-1.5 rounded-lg border border-good/25 bg-good-soft px-2.5 py-1.5 font-mono text-[11px] text-good sm:inline-flex">
                    <i className="h-1.5 w-1.5 animate-pulse rounded-full bg-good shadow-[0_0_8px_var(--color-good)]" /> BUYING · {plan.buying_window.replace("WIN-", "")}</span>
                : <button onClick={() => plan.buying_run_id && setRunId(plan.buying_run_id)} title="Open the buying run for this window"
                    className="hidden items-center gap-1.5 rounded-lg border border-info/25 bg-info-soft px-2.5 py-1.5 font-mono text-[11px] text-info hover:brightness-110 sm:inline-flex">
                    <i className="h-1.5 w-1.5 rounded-full bg-info" /> DRAFT · {plan.buying_window.replace("WIN-", "")}</button>
            )}
            <ThemeToggle />
          </div>
        </header>

        {featureFlags?.demo && (
          <p className="shrink-0 border-b border-line bg-info-soft px-6 py-2 text-xs text-info md:px-8">
            Live demo with synthetic data. Your changes are private to this browser and are cleared regularly.{" "}
            <a className="underline" href="https://github.com/Avasarala-lusi/acme-sports-buy-planner" target="_blank" rel="noreferrer">View the code</a>
          </p>
        )}
        <nav aria-label="Sections" className="scroll-thin flex shrink-0 items-center gap-1 overflow-x-auto border-b border-line px-4 py-1.5 md:hidden">
          {visible.map((x) => (
            <Link key={x.label} to={x.tabs[0].to} aria-current={x === section ? "page" : undefined}
              className={cx("shrink-0 rounded-lg px-2.5 py-1.5 text-[13px]", x === section ? "bg-sidebar font-medium text-ink" : "text-muted")}>{x.label}</Link>
          ))}
          {plan && plan.manual_changes > 0 && (
            <button onClick={() => revert.mutate()} disabled={revert.isPending}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-[13px] text-manual"><RotateCcw size={12} /> Revert changes</button>
          )}
        </nav>
        {section && <SectionTabs section={section} />}
        <main className="scroll-thin relative flex-1 overflow-y-auto">
          <div className="page-glow pointer-events-none absolute inset-x-0 top-0 h-72" />
          <div key={location.pathname + runId} className="relative mx-auto max-w-[1440px] px-6 py-7 animate-fade-up md:px-8">
            <Outlet />
          </div>
        </main>
      </div>
      <AskAssistant />
      <CommandPalette open={palette} onClose={() => setPalette(false)} pages={palettePages} />
    </div>
  );
}
