"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, useState } from "react";
import {
  Activity,
  BookOpenText,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  Command,
  Database,
  GitBranch,
  GitCompareArrows,
  LayoutDashboard,
  MoreHorizontal,
  PanelLeft,
  Radio,
  Server,
  Shapes,
} from "lucide-react";
import { useHealth } from "@/hooks/use-api";

const navigation = [
  { href: "/", label: "Overview", short: "overview", icon: LayoutDashboard },
  { href: "/challenges", label: "Challenge Studio", short: "challenges", icon: Shapes },
  { href: "/evaluations", label: "Evaluations", short: "evaluations", icon: Activity },
  { href: "/results", label: "Last Run", short: "last-run", icon: Radio },
  { href: "/comparison", label: "Model Comparison", short: "comparison", icon: GitCompareArrows },
  { href: "/docs", label: "Documentation", short: "docs", icon: BookOpenText },
];

const routeTitles: Record<string, string> = {
  "/": "Overview",
  "/challenges": "Challenge Studio",
  "/evaluations": "Evaluations",
  "/results": "Last Run",
  "/comparison": "Model Comparison",
  "/docs": "Documentation",
};

function isActive(pathname: string, href: string) {
  return href === "/"
    ? pathname === "/"
    : pathname === href || pathname.startsWith(`${href}/`);
}

function pageTitle(pathname: string) {
  if (pathname.startsWith("/evaluations/batches/")) return "Batch Report";
  if (pathname.startsWith("/evaluations/")) return "Evaluation Report";
  return routeTitles[pathname] ?? "VisBench";
}

export function AppShell({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  const [sidebarOpen, setSidebarOpen] = useState(true);

  return (
    <div className={`app-shell${sidebarOpen ? "" : " sidebar-collapsed"}`}>
      <div className="activity-bar" aria-label="Activity bar">
        <Link
          className="activity-brand"
          href="/"
          aria-label="VisBench home"
          title="VisBench"
        >
          <Command size={20} strokeWidth={2} />
        </Link>
        <Suspense fallback={<ActivityFallback />}>
          <ActivityNav />
        </Suspense>
        <div className="activity-spacer" />
        <button
          type="button"
          className="activity-action"
          onClick={() => setSidebarOpen((open) => !open)}
          title={sidebarOpen ? "Hide explorer" : "Show explorer"}
          aria-label={sidebarOpen ? "Hide explorer" : "Show explorer"}
          aria-pressed={sidebarOpen}
        >
          <PanelLeft size={18} strokeWidth={1.6} />
        </button>
        <Link
          className="activity-action"
          href="/docs"
          title="Documentation"
          aria-label="Documentation"
        >
          <CircleHelp size={18} strokeWidth={1.6} />
        </Link>
        <div className="activity-bottom" title="Local workspace">
          <span className="activity-dot" />
        </div>
      </div>

      <aside className="sidebar" aria-label="Explorer">
        <div className="sidebar-title">
          <span>Explorer</span>
          <MoreHorizontal size={14} aria-hidden="true" />
        </div>
        <div className="sidebar-scroll">
          <section className="sidebar-section">
            <div className="sidebar-section-head">
              <ChevronDown size={12} aria-hidden="true" />
              <span>Workspace</span>
            </div>
            <Suspense fallback={<NavigationFallback />}>
              <Navigation />
            </Suspense>
          </section>

          <section className="sidebar-section">
            <div className="sidebar-section-head">
              <ChevronDown size={12} aria-hidden="true" />
              <span>Engines</span>
            </div>
            <div className="engine-list">
              <div className="engine-row">
                <span className="engine-index">01</span>
                <span className="engine-copy">
                  <strong>Generate</strong>
                  <small>Challenge authoring</small>
                </span>
                <span className="engine-led ready" aria-hidden="true" />
              </div>
              <div className="engine-row">
                <span className="engine-index">02</span>
                <span className="engine-copy">
                  <strong>Evaluate</strong>
                  <small>Vision model scoring</small>
                </span>
                <span className="engine-led ready" aria-hidden="true" />
              </div>
            </div>
          </section>

          <section className="sidebar-section">
            <div className="sidebar-section-head">
              <ChevronDown size={12} aria-hidden="true" />
              <span>Local runtime</span>
            </div>
            <div className="runtime-list">
              <div className="runtime-row">
                <Server size={13} aria-hidden="true" />
                <span>Ollama</span>
                <span className="runtime-key">127.0.0.1</span>
              </div>
              <div className="runtime-row">
                <Database size={13} aria-hidden="true" />
                <span>SQLite</span>
                <span className="runtime-key">evaluations</span>
              </div>
            </div>
          </section>
        </div>

        <div className="sidebar-footer">
          <div className="sidebar-footer-row">
            <span className="sidebar-footer-key">ENGINE 01</span>
            <span>Challenge generation</span>
          </div>
          <div className="sidebar-footer-row">
            <span className="sidebar-footer-key">ENGINE 02</span>
            <span>Model evaluation</span>
          </div>
        </div>
      </aside>

      <div className="main-column">
        <Suspense fallback={<TabsFallback />}>
          <EditorTabs />
        </Suspense>
        <Suspense fallback={<BreadcrumbFallback />}>
          <Breadcrumbs />
        </Suspense>
        <main className="content" id="main-content">
          {children}
        </main>
      </div>

      <Suspense fallback={<StatusBarFallback />}>
        <StatusBar />
      </Suspense>
    </div>
  );
}

function ActivityNav() {
  const pathname = usePathname();
  return (
    <nav className="activity-nav" aria-label="Primary navigation">
      {navigation.map(({ href, label, icon: Icon }) => {
        const active = isActive(pathname, href);
        return (
          <Link
            key={href}
            href={href}
            className={`activity-link${active ? " active" : ""}`}
            aria-current={active ? "page" : undefined}
            aria-label={label}
            title={label}
          >
            <Icon size={21} strokeWidth={1.4} aria-hidden="true" />
          </Link>
        );
      })}
    </nav>
  );
}

function Navigation() {
  const pathname = usePathname();
  return (
    <nav className="nav-list">
      {navigation.map(({ href, label, icon: Icon }) => {
        const active = isActive(pathname, href);
        return (
          <Link
            key={href}
            href={href}
            className={`nav-link${active ? " active" : ""}`}
            aria-current={active ? "page" : undefined}
            aria-label={label}
            title={label}
          >
            <Icon size={15} strokeWidth={1.7} aria-hidden="true" />
            <span>{label}</span>
          </Link>
        );
      })}
    </nav>
  );
}

function EditorTabs() {
  const pathname = usePathname();
  const reportTab = pathname.startsWith("/evaluations/")
    ? pathname
    : null;
  const reportLabel = pathname.startsWith("/evaluations/batches/")
    ? "batch-report"
    : "evaluation-report";

  return (
    <div className="editor-tabs" role="tablist" aria-label="Open views">
      {navigation.map(({ href, short, icon: Icon }) => {
        const active = !reportTab && isActive(pathname, href);
        return (
          <Link
            key={href}
            href={href}
            role="tab"
            aria-selected={active}
            className={`editor-tab${active ? " active" : ""}`}
            title={short}
          >
            <Icon size={13} strokeWidth={1.7} aria-hidden="true" />
            <span className="editor-tab-label">{short}</span>
            {active ? <span className="editor-tab-dot" aria-hidden="true" /> : null}
          </Link>
        );
      })}
      {reportTab ? (
        <Link
          href={reportTab}
          role="tab"
          aria-selected
          className="editor-tab active"
          title={reportLabel}
        >
          <Activity size={13} strokeWidth={1.7} aria-hidden="true" />
          <span className="editor-tab-label">{reportLabel}</span>
          <span className="editor-tab-dot" aria-hidden="true" />
        </Link>
      ) : null}
      <div className="tabs-spacer" />
      <div className="tabs-action" aria-hidden="true">
        <MoreHorizontal size={15} />
      </div>
    </div>
  );
}

function Breadcrumbs() {
  const pathname = usePathname();
  const segments = pathname.split("/").filter(Boolean);
  const title = pageTitle(pathname);

  return (
    <div className="topbar">
      <div className="breadcrumb">
        <span>visbench</span>
        <ChevronRight size={12} aria-hidden="true" />
        {segments.length ? (
          <>
            <span>{segments[0]}</span>
            <ChevronRight size={12} aria-hidden="true" />
          </>
        ) : null}
        <strong>{title}</strong>
      </div>
      <ConnectionChip />
    </div>
  );
}

function ConnectionChip() {
  const health = useHealth();
  const status = health.isLoading
    ? "checking"
    : (health.data?.status ?? "disconnected");

  return (
    <div
      className={`connection ${status}`}
      title={health.data?.detail ?? "Checking backend connection"}
    >
      <span className="connection-dot" aria-hidden="true" />
      <span>
        {status === "checking"
          ? "Checking"
          : status === "connected"
            ? "API connected"
            : "API offline"}
      </span>
      {health.data?.mock ? <small>MOCK</small> : null}
    </div>
  );
}

function StatusBar() {
  const health = useHealth();
  const status = health.isLoading
    ? "checking"
    : (health.data?.status ?? "disconnected");

  return (
    <footer className="status-bar">
      <div className="status-bar-group">
        <span className="status-item">
          <GitBranch size={12} aria-hidden="true" />
          <span>main</span>
        </span>
        <span className="status-item">
          <Server size={12} aria-hidden="true" />
          <span>Engine 02</span>
        </span>
        <span className={`status-item status-${status}`}>
          <span className="status-dot" aria-hidden="true" />
          <span>
            {status === "checking"
              ? "Checking API"
              : status === "connected"
                ? "API connected"
                : "API offline"}
          </span>
        </span>
      </div>
      <div className="status-bar-group status-bar-right">
        <span className="status-item">Ollama · local</span>
        <span className="status-item">SQLite</span>
        <span className="status-item">UTF-8</span>
        <span className="status-item">VisBench 0.1.0</span>
      </div>
    </footer>
  );
}

function ActivityFallback() {
  return (
    <nav className="activity-nav">
      {navigation.map(({ href, label, icon: Icon }) => (
        <span key={href} className="activity-link" title={label}>
          <Icon size={21} strokeWidth={1.4} />
        </span>
      ))}
    </nav>
  );
}

function NavigationFallback() {
  return (
    <nav className="nav-list">
      {navigation.map(({ href, label, icon: Icon }) => (
        <Link key={href} href={href} className="nav-link" title={label}>
          <Icon size={15} />
          <span>{label}</span>
        </Link>
      ))}
    </nav>
  );
}

function TabsFallback() {
  return (
    <div className="editor-tabs">
      {navigation.map(({ href, short }) => (
        <span key={href} className="editor-tab">
          <span className="editor-tab-label">{short}</span>
        </span>
      ))}
    </div>
  );
}

function BreadcrumbFallback() {
  return (
    <div className="topbar">
      <div className="breadcrumb">
        <span>visbench</span>
        <ChevronRight size={12} />
        <strong>Overview</strong>
      </div>
    </div>
  );
}

function StatusBarFallback() {
  return (
    <footer className="status-bar">
      <div className="status-bar-group">
        <span className="status-item">VisBench</span>
      </div>
    </footer>
  );
}
