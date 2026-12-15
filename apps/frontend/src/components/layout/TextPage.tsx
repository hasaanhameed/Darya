import type { ReactNode } from "react";

/** A scrolling page of text and tables, e.g. results and data sources. */
export function TextPage({ title, intro, children }: { title: string; intro: string; children: ReactNode }) {
  return (
    <div className="min-h-0 flex-1 overflow-y-auto">
      <div className="flex max-w-4xl flex-col gap-10 px-8 py-8">
        <header className="max-w-2xl">
          <h1 className="text-heading font-semibold">{title}</h1>
          <p className="mt-1 text-ink-2">{intro}</p>
        </header>
        {children}
      </div>
    </div>
  );
}

export function TextSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-page font-semibold">{title}</h2>
      {children}
    </section>
  );
}
