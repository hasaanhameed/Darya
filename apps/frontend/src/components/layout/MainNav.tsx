"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

// Only pages that exist are listed.
const NAV_ITEMS = [
  { href: "/", label: "Map" },
  { href: "/results", label: "Model performance" },
  { href: "/sources", label: "Data and method" },
];

export function MainNav() {
  const pathname = usePathname();
  return (
    <nav aria-label="Main">
      <ul className="flex gap-6">
        {NAV_ITEMS.map(({ href, label }) => {
          const isCurrent = pathname === href;
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={isCurrent ? "page" : undefined}
                className={`font-medium hover:text-deep-ink ${isCurrent ? "text-deep-ink underline underline-offset-4" : "text-deep-ink-2"}`}
              >
                {label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
