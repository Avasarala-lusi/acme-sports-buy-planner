export type AssistantProposal =
  | { intent: "production_delay"; factory: string; days: number }
  | { intent: "customer_hold"; customer: string; customer_id?: string }
  | { intent: "factory_switch"; factory: string; lot_id: string }
  | { intent: "factory_closure"; factory: string; start: string; end: string }
  | { intent: "open_page"; page: string; path: string };

// Only known app routes may be opened, even if an API response is malformed.
export const assistantPages: Record<string, { path: string; title: string; scope: string }> = {
  buy_plan: { path: "/", title: "Buy plan", scope: "Selected run" },
  pull_forward: { path: "/pull-forward", title: "Pull-forward", scope: "Selected run" },
  capacity: { path: "/capacity", title: "Capacity", scope: "Selected run" },
  forecast: { path: "/forecast", title: "Forecast", scope: "Selected run" },
  network: { path: "/network", title: "Network", scope: "Selected run" },
  plan_coverage: { path: "/impact", title: "Plan coverage", scope: "Historical automatic plan, not manual scenarios" },
  cost_service: { path: "/optimizer", title: "Cost vs service", scope: "Historical comparison; a fresh calculation may take several minutes" },
  delay_simulation: { path: "/risk", title: "Delay simulation", scope: "Check the scope and delay assumptions on this page" },
  benchmark: { path: "/benchmark", title: "Benchmark", scope: "Historical comparison; a fresh calculation may take several minutes" },
  export: { path: "/export", title: "Export", scope: "Selected run; opening the page does not download a file" },
  data_checks: { path: "/checks", title: "Data & checks", scope: "Dataset checks" },
};
