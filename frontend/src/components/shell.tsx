"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  Activity,
  ArrowUpRight,
  Bell,
  ChartNoAxesCombined,
  ChevronRight,
  Compass,
  FlaskConical,
  HeartPulse,
  LayoutDashboard,
  Menu,
  Moon,
  PanelLeftClose,
  Settings2,
  Shield,
  Sparkles,
  Sun,
  Waves,
  X,
} from "lucide-react";
import { useApp } from "./providers";
import { Logo } from "./ui";
const nav = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/explore", label: "Location Explorer", icon: Compass },
  { href: "/forecast", label: "Air Quality Forecast", icon: Waves },
  { href: "/models", label: "ML Models", icon: FlaskConical },
  {
    href: "/analytics",
    label: "Historical Analytics",
    icon: ChartNoAxesCombined,
  },
  { href: "/health", label: "Health Advisory", icon: HeartPulse },
  { href: "/insights", label: "AI Insights", icon: Sparkles },
  { href: "/alerts", label: "Alerts & Notifications", icon: Bell },
];
export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  return (
    <ShellFrame key={path} path={path}>
      {children}
    </ShellFrame>
  );
}
function ShellFrame({
  children,
  path,
}: {
  children: React.ReactNode;
  path: string;
}) {
  const [open, setOpen] = useState(false);
  const aside = useRef<HTMLElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const close = () => {
    setOpen(false);
    requestAnimationFrame(() => opener.current?.focus());
  };
  useEffect(() => {
    if (open)
      aside.current?.querySelector<HTMLButtonElement>("button")?.focus();
  }, [open]);
  const { theme, toggleTheme, user, publicMode } = useApp();
  if (path === "/") return <>{children}</>;
  const title =
    nav.find((x) => x.href === path)?.label ??
    (path === "/admin" ? "Administration" : "Your account");
  return (
    <div className="app-shell">
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>
      {open && (
        <button
          className="nav-backdrop"
          onClick={close}
          aria-label="Close navigation"
        />
      )}
      <aside
        ref={aside}
        className={`sidebar ${open ? "is-open" : ""}`}
        onKeyDown={(event) => {
          if (!open) return;
          if (event.key === "Escape") {
            event.preventDefault();
            close();
          }
          if (event.key === "Tab") {
            const items = aside.current?.querySelectorAll<HTMLElement>(
              "a[href],button:not([disabled])",
            );
            const first = items?.[0];
            const last = items?.[items.length - 1];
            if (event.shiftKey && document.activeElement === first) {
              event.preventDefault();
              last?.focus();
            } else if (!event.shiftKey && document.activeElement === last) {
              event.preventDefault();
              first?.focus();
            }
          }
        }}
      >
        <div className="sidebar-brand">
          <Logo />
          <button
            className="icon-button mobile-only"
            onClick={close}
            aria-label="Close navigation"
          >
            <X size={19} />
          </button>
        </div>
        <div className="workspace">
          <span className="workspace-icon">
            <Activity size={16} />
          </span>
          <div>
            <strong>Environmental intelligence</strong>
            <span>India & global cities</span>
          </div>
          <ChevronRight size={14} />
        </div>
        <div className="nav-label">WORKSPACE</div>
        <nav aria-label="Main navigation">
          {nav.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={path === href ? "page" : undefined}
              className={`nav-link ${path === href ? "active" : ""}`}
              onClick={() => setOpen(false)}
            >
              <Icon size={18} />
              <span>{label}</span>
              {href === "/insights" && <span className="nav-tag">AI</span>}
            </Link>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="operator-card">
            <span className="status-dot" />
            <div>
              <span className="small muted">
                {user ? "SIGNED IN" : "YOUR ATMOSPHERE"}
              </span>
              <strong>
                {user?.display_name ?? user?.email ?? "Explore with confidence"}
              </strong>
              <small>
                {user
                  ? `Role: ${user.role}`
                  : "Real sources · transparent predictions"}
              </small>
            </div>
          </div>
          <div className="research-card">
            <span className="small-orbit" />
            <strong>Better data. Clearer skies.</strong>
            <p>
              Transparent sources.
              <br />
              Responsible predictions.
            </p>
            <Link href="/insights">
              Explore the science <ArrowUpRight size={14} />
            </Link>
          </div>
          <Link
            href="/account"
            className={`nav-link ${path === "/account" ? "active" : ""}`}
            onClick={() => setOpen(false)}
          >
            <Settings2 size={18} />
            Profile & preferences
          </Link>
          <Link
            href="/admin"
            className={`nav-link ${path === "/admin" ? "active" : ""}`}
            onClick={() => setOpen(false)}
          >
            <Shield size={18} />
            {publicMode ? "Platform status" : "Administration"}
            {!publicMode && user?.role !== "admin" && (
              <span className="nav-tag">Restricted</span>
            )}
          </Link>
          <div className="sidebar-foot">
            <span>AEROSENSE AI</span>
            <span>v0.6</span>
          </div>
        </div>
      </aside>
      <div className="main-column" inert={open || undefined}>
        <header className="topbar">
          <div className="breadcrumb">
            <button
              className="icon-button mobile-only"
              ref={opener}
              onClick={() => setOpen(true)}
              aria-label="Open navigation"
              aria-expanded={open}
            >
              <Menu size={20} />
            </button>
            <PanelLeftClose size={17} className="desktop-only" />
            <span>Workspace</span>
            <ChevronRight size={13} />
            <strong>{title}</strong>
          </div>
          <div className="topbar-actions">
            <span className="research-label">
              <span className="status-dot" />
              {publicMode ? "Public provider access" : "Research workspace"}
            </span>
            <button
              className="icon-button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            >
              {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
            </button>
            <Link
              href="/alerts"
              className="icon-button"
              aria-label="Alerts and notifications"
            >
              <Bell size={18} />
            </Link>
            <Link
              href="/account"
              className="avatar"
              aria-label={`${(user?.display_name ?? user?.email ?? "AS").slice(0, 2).toUpperCase()} · Your account`}
            >
              {(user?.display_name ?? user?.email ?? "AS")
                .slice(0, 2)
                .toUpperCase()}
            </Link>
          </div>
        </header>
        <main id="main-content" className="main-content">
          {children}
        </main>
        <footer className="app-footer">
          <span>
            © {new Date().getFullYear()} AeroSense AI{" "}
            <span className="footer-separator">/</span> Built for clearer
            decisions.
          </span>
          <Link href="/insights">
            Data transparency <ArrowUpRight size={12} />
          </Link>
        </footer>
      </div>
    </div>
  );
}
