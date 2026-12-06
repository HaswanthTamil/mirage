"use client";

import { Download, FileText, Printer } from "lucide-react";
import { API_BASE_URL, USE_MOCK_API } from "@/lib/api/client";

/**
 * Download and print controls shared by the run and batch report pages.
 *
 * Downloads link straight at the backend export routes. The server sets
 * `Content-Disposition: attachment`, so the browser saves the file without the
 * frontend having to fetch or marshal the payload.
 */
export function ReportActions({
  runId,
  batchId,
  onPrint,
}: {
  runId?: string;
  batchId?: string;
  onPrint?: () => void;
}) {
  const base = runId
    ? `${API_BASE_URL}/evaluations/${encodeURIComponent(runId)}`
    : batchId
      ? `${API_BASE_URL}/evaluations/batches/${encodeURIComponent(batchId)}`
      : null;

  return (
    <>
      {base && !USE_MOCK_API ? (
        <>
          <a
            className="button no-print"
            href={`${base}/report.json`}
            download
            title="Download the full report as JSON"
          >
            <Download size={13} /> JSON
          </a>
          <a
            className="button no-print"
            href={`${base}/report.md`}
            download
            title="Download the full report as Markdown"
          >
            <FileText size={13} /> Markdown
          </a>
        </>
      ) : null}
      <button
        className="button no-print"
        type="button"
        onClick={onPrint ?? (() => window.print())}
        title="Print the report or save it as a PDF"
      >
        <Printer size={13} /> Print / PDF
      </button>
    </>
  );
}
