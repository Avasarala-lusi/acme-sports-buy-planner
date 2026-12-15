import { BarChart3, ClipboardCheck, FlaskConical, ListChecks, SlidersHorizontal, TrendingUp, type LucideIcon } from "lucide-react";
import type { api } from "../api/client";

type Feature = keyof Awaited<ReturnType<typeof api.features>>;
export interface PageTab { to: string; label: string; hint: string; feature?: Feature }
export interface Section { label: string; icon: LucideIcon; footer?: boolean; tabs: PageTab[] }

/** The app's sections. Each tab keeps its own address, so links to a single tool still work. */
export const sections: Section[] = [
  { label: "Plan", icon: ListChecks, tabs: [
    { to: "/", label: "Buy plan", hint: "what to buy, from which factory, and why" },
    { to: "/export", label: "Export", hint: "download the plan in the required format" },
  ] },
  { label: "Scenarios", icon: FlaskConical, tabs: [
    { to: "/what-if", label: "Test a change", hint: "test a hold, delay or factory switch on a copy" },
    { to: "/risk", label: "Delay simulation", hint: "compare delivery estimates under adjustable delay assumptions", feature: "risk" },
    { to: "/drill", label: "Disruption drill", hint: "close a factory and compare how the plans respond", feature: "drill" },
  ] },
  { label: "Capacity", icon: BarChart3, tabs: [
    { to: "/capacity", label: "Factory load", hint: "weekly factory load from our assignments" },
    { to: "/pull-forward", label: "Pull-forward", hint: "move demand out of overloaded windows" },
    { to: "/network", label: "Network", hint: "which factory ships where this week" },
  ] },
  { label: "Forecast", icon: TrendingUp, tabs: [
    { to: "/forecast", label: "Forecast", hint: "demand that has not arrived yet, and the load it will bring" },
  ] },
  { label: "Optimizer", icon: SlidersHorizontal, tabs: [
    { to: "/optimizer", label: "Cost vs service", hint: "compare cost-focused and service-focused rolling plans", feature: "optimizer" },
    { to: "/benchmark", label: "Benchmark", hint: "rules, optimizer and today's assignments, season by season", feature: "benchmark" },
    { to: "/impact", label: "Plan coverage", hint: "planned on-time, late and unbought demand" },
  ] },
  { label: "Data & checks", icon: ClipboardCheck, footer: true, tabs: [
    { to: "/checks", label: "Data & checks", hint: "validation, settings and data findings" },
  ] },
];
