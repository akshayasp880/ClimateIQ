import { createFileRoute } from "@tanstack/react-router";
import { ReportsPage } from "@/features/weather/pages";
import { pageHead } from "@/features/weather/data";
export const Route = createFileRoute("/reports")({
  head: () =>
    pageHead("Climate reports", "Export sourced weekly weather forecasts and risk summaries."),
  component: ReportsPage,
});
