import { BatchReportPage } from "@/components/pages/batch-report-page";

export default async function BatchReportRoute({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <BatchReportPage id={id} />;
}
