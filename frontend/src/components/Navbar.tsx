"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV_LINKS = [
  { href: "/", label: "Home" },
  { href: "/dashboard", label: "Dashboard" },
  { href: "/upload", label: "Upload Video" },
];

export function Navbar() {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-30 border-b border-[#E8D9C5] bg-[#FDF8F2]/90 backdrop-blur-md">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2.5 group">
          <span className="w-9 h-9 rounded-xl bg-[#D96B27] text-white flex items-center justify-center font-serif font-bold text-lg shadow-sm group-hover:bg-[#B85316] transition-colors">
            अ
          </span>
          <div>
            <span className="font-serif font-bold text-lg tracking-tight text-[#3B2314]">
              Andaaz Se
            </span>
            <span className="hidden sm:inline-block ml-2 text-xs px-2 py-0.5 rounded-full bg-[#F6EDE1] text-[#6E4E37] border border-[#E8D9C5]">
              Beta
            </span>
          </div>
        </Link>

        <nav className="flex items-center gap-1 sm:gap-2">
          {NAV_LINKS.map((link) => {
            const isActive = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`px-3.5 py-2 rounded-xl text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-[#D96B27] text-white shadow-sm"
                    : "text-[#6E4E37] hover:bg-[#F6EDE1] hover:text-[#3B2314]"
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>
      </div>
    </header>
  );
}

