"use client";

import { XIcon } from "@phosphor-icons/react";
import type { ReactNode } from "react";

interface DetailPanelProps {
  title: string;
  subtitle: string;
  onClose: () => void;
  children: ReactNode;
}

/** The panel over the right side of the map, for a reach or a station. */
export function DetailPanel({ title, subtitle, onClose, children }: DetailPanelProps) {
  return (
    <aside
      aria-label={`${title} details`}
      className="absolute inset-y-0 right-0 z-10 flex w-90 flex-col overflow-y-auto border-l border-rule bg-sheet"
    >
      <header className="sticky top-0 z-10 flex items-start justify-between gap-4 border-b border-rule bg-shallows px-4 py-3">
        <div>
          <h2 className="text-title font-semibold">{title}</h2>
          <p className="text-ink-2">{subtitle}</p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close details"
          className="-m-2 rounded-control p-2 text-ink-2 hover:bg-shallows-2 hover:text-ink"
        >
          <XIcon size={18} />
        </button>
      </header>
      <div className="flex flex-col gap-6 px-4 pt-4 pb-6">{children}</div>
    </aside>
  );
}
