import Link from "next/link";

import { MainNav } from "@/components/layout/MainNav";

export function SiteHeader() {
  return (
    <header className="flex h-12 shrink-0 items-center gap-8 bg-deep px-4 text-deep-ink">
      <Link href="/" className="text-title font-semibold">
        Darya
      </Link>
      <MainNav />
      <p className="ml-auto text-meta text-deep-ink-2">Indus river system, research prototype</p>
    </header>
  );
}
