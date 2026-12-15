import { useEffect, useRef, useState } from "react";
import { Bot, X } from "lucide-react";
import { Ask } from "../pages/Ask";

export function AskAssistant() {
  const [open, setOpen] = useState(false);
  const [visited, setVisited] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const close = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    close.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        trigger.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return <>
    {visited && <section id="ask-assistant" role="dialog" aria-labelledby="ask-assistant-title"
      hidden={!open}
      className="fixed bottom-24 right-4 z-50 flex h-[min(760px,calc(100dvh-8rem))] w-[min(560px,calc(100vw-2rem))] flex-col overflow-hidden rounded-2xl border border-line bg-canvas shadow-2xl sm:right-6"
      style={!open ? { display: "none" } : undefined}>
      <header className="flex items-center gap-3 border-b border-line px-5 py-4">
        <Bot size={24} className="shrink-0 text-accent" />
        <div className="min-w-0 flex-1">
          <h2 id="ask-assistant-title" className="font-semibold">Planning assistant</h2>
          <p className="text-xs text-muted">Nothing changes without your approval</p>
        </div>
        <button ref={close} aria-label="Close assistant"
          className="rounded-lg p-2 text-muted hover:bg-sidebar focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
          onClick={() => { setOpen(false); trigger.current?.focus(); }}>
          <X size={20} />
        </button>
      </header>
      <Ask />
    </section>}
    <button ref={trigger} aria-label="Planning assistant" aria-expanded={open}
      aria-controls={visited ? "ask-assistant" : undefined}
      title="Planning assistant"
      onClick={() => { setVisited(true); setOpen(value => !value); }}
      className="fixed bottom-5 right-4 z-50 flex h-14 w-14 items-center justify-center rounded-full bg-accent text-[#04110e] shadow-xl transition hover:brightness-110 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent sm:right-6">
      <Bot size={28} strokeWidth={1.8} />
    </button>
  </>;
}
