import type { ReactNode } from "react";
import { CircleHelp, LoaderCircle } from "lucide-react";
import type { EvaluationStatus } from "@/lib/api/types";

export function PageHeading({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow: string;
  title: string;
  description: string;
  actions?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        <p className="page-description">{description}</p>
      </div>
      {actions ? <div className="heading-actions">{actions}</div> : null}
    </div>
  );
}

export function Panel({
  title,
  subtitle,
  action,
  children,
  className = "",
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel ${className}`}>
      <div className="panel-header">
        <div>
          <h2>{title}</h2>
          {subtitle ? <p>{subtitle}</p> : null}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

export function EmptyState({
  title,
  detail,
  compact = false,
}: {
  title: string;
  detail: string;
  compact?: boolean;
}) {
  return (
    <div className={`empty-state${compact ? " compact" : ""}`}>
      <CircleHelp size={17} strokeWidth={1.5} aria-hidden="true" />
      <strong>{title}</strong>
      <p>{detail}</p>
    </div>
  );
}

export function StatusBadge({
  status,
}: {
  status: EvaluationStatus | "connected" | "disconnected";
}) {
  return <span className={`status-badge ${status}`}>{status}</span>;
}

export function LoadingState({ label = "Loading" }: { label?: string }) {
  return (
    <div className="empty-state" role="status">
      <LoaderCircle size={18} className="spin" aria-hidden="true" />
      <strong>{label}</strong>
      <p>Waiting for the API response.</p>
    </div>
  );
}

export function ErrorState({ message }: { message: string }) {
  return (
    <div className="warning-callout" role="alert">
      {message}
    </div>
  );
}
