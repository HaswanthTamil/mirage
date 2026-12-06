"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense } from "react";
import {
  Activity,
  BookOpenText,
  ChevronRight,
  Command,
  GitCompareArrows,
  LayoutDashboard,
  Radio,
  Shapes,
} from "lucide-react";
import { useHealth } from "@/hooks/use-api";

const navigation = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/challenges", label: "Challenge Studio", icon: Shapes },
  { href: "/evaluations", label: "Evaluations", icon: Activity },
  { href: "/results", label: "Last Run", icon: Radio },
  { href: "/comparison", label: "Model Comparison", icon: GitCompareArrows },
  { href: "/docs", label: "Documentation", icon: BookOpenText },
];

const routeTitles: Record<string, string> = {
  "/": "Overview",
  "/challenges": "Challenge Studio",
  "/evaluations": "Evaluations",
  "/results": "Last Run",
  "/comparison": "Model Comparison",
  "/docs": "Documentation",
};

export function AppShell({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Primary navigation">
        <Link className="brand" href="/" aria-label="VisBench overview">
          <span className="brand-mark">
            <Command size={17} strokeWidth={2.2} />
          </span>
          <span className="brand-copy">
            <span className="brand-name">VisBench</span>
            <span className="brand-tag">local model lab</span>
          </span>
        </Link>
        <div className="nav-section">Workspace</div>
        <Suspense fallback={<NavigationFallback />}>
          <Navigation />
        </Suspense>
        <div className="sidebar-footer">
          <strong>Engine 01</strong> · Challenge generation
          <br />
          <strong>Engine 02</strong> · Model evaluation
        </div>
      </aside>
      <div className="main-column">
        <Suspense fallback={<HeaderFallback />}>
          <AppHeader />
        </Suspense>
        <main className="content">{children}</main>
      </div>
    </div>
  );
}

function Navigation() {
  const pathname = usePathname();
  return (
    <nav className="nav-list">
      {navigation.map(({ href, label, icon: Icon }) => {
        const active =
          href === "/"
            ? pathname === "/"
            : pathname === href || pathname.startsWith(`${href}/`);
        return (
          <Link
            key={href}
            href={href}
            className={`nav-link${active ? " active" : ""}`}
            aria-current={active ? "page" : undefined}
            aria-label={label}
            title={label}
          >
            <Icon size={16} strokeWidth={1.8} aria-hidden="true" />
            <span>{label}</span>
          </Link>
        );
      })}
    </nav>
  );
}

function AppHeader() {
  const pathname = usePathname();
  const health = useHealth();
  const status = health.isLoading
    ? "checking"
    : (health.data?.status ?? "disconnected");
  const title = pathname.startsWith("/evaluations/")
    ? "Evaluation Report"
    : (routeTitles[pathname] ?? "VisBench");

  return (
    <header className="topbar">
      <div className="breadcrumb">
        <span>VisBench</span>
        <ChevronRight size={13} />
        <strong>{title}</strong>
      </div>
      <div
        className={`connection ${status}`}
        title={health.data?.detail ?? "Checking backend connection"}
      >
        <span className="connection-dot" />
        <span>
          {status === "checking"
            ? "Checking"
            : status === "connected"
              ? "Connected"
              : "Disconnected"}
        </span>
        {health.data?.mock ? <small>MOCK</small> : null}
      </div>
    </header>
  );
}

function NavigationFallback() {
  return (
    <nav className="nav-list">
      {navigation.map(({ href, label, icon: Icon }) => (
        <Link key={href} href={href} className="nav-link" title={label}>
          <Icon size={16} />
          <span>{label}</span>
        </Link>
      ))}
    </nav>
  );
}

function HeaderFallback() {
  return (
    <header className="topbar">
      <div className="breadcrumb">
        <span>VisBench</span>
        <ChevronRight size={13} />
        <strong>Overview</strong>
      </div>
      <div className="connection checking">
        <span className="connection-dot" />
        <span>Checking</span>
      </div>
    </header>
  );
}
