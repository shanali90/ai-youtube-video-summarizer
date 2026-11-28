import { useState } from "react";
import { Link, NavLink } from "react-router-dom";
import { Menu, PlaySquare, X } from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Home", end: true },
  { to: "/ask", label: "Ask Questions", end: false },
  { to: "/history", label: "History", end: false },
  { to: "/about", label: "About / Help", end: true },
];

export default function Layout({ children }) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const linkClass = ({ isActive }) =>
    `px-3 py-1.5 text-sm font-medium transition-colors border ${
      isActive
        ? "bg-[#FFFFFF] text-[#000000] border-[#FFFFFF]"
        : "bg-[#000000] text-[#FFFFFF] border-transparent hover:border-[#D9D9D9]"
    }`;

  return (
    <div className="min-h-screen flex flex-col bg-[#FFFFFF] text-[#1A1A1A]">
      <header className="sticky top-0 z-30 bg-[#000000] text-[#FFFFFF] border-b border-[#1A1A1A]">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <Link
            to="/"
            onClick={() => setMobileOpen(false)}
            className="inline-flex items-center gap-2.5 text-[#FFFFFF] font-semibold tracking-tight hover:opacity-85 transition-opacity"
          >
            <PlaySquare className="w-5 h-5 shrink-0" />
            <span className="text-base sm:text-lg">
              AI YouTube Video Summarizer
            </span>
          </Link>

          <nav className="hidden md:flex items-center gap-2" aria-label="Main navigation">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={linkClass}
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            className="md:hidden p-2 border border-[#6B6B6B] text-[#FFFFFF] hover:bg-[#FFFFFF] hover:text-[#000000] transition-colors"
            aria-label={mobileOpen ? "Close menu" : "Open menu"}
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>

        {mobileOpen && (
          <nav
            className="md:hidden border-t border-[#1A1A1A] bg-[#000000] px-4 py-3 flex flex-col gap-2"
            aria-label="Mobile navigation"
          >
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileOpen(false)}
                className={linkClass}
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        )}
      </header>

      <main className="flex-1 w-full max-w-5xl mx-auto px-4 sm:px-6 py-8 sm:py-12">
        {children}
      </main>

      <footer className="border-t border-[#D9D9D9] bg-[#FFFFFF]">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 py-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-xs text-[#6B6B6B]">
          <span>AI YouTube Video Summarizer — Transcript-Grounded & Monochrome</span>
          <span>Powered by FastAPI, SQLite & Google Gemini</span>
        </div>
      </footer>
    </div>
  );
}
