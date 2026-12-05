import { EvaluationReportPage } from "@/components/pages/evaluation-report-page";

export default async function EvaluationReportRoute({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <EvaluationReportPage id={id} />;
}
