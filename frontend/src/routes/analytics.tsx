import { createFileRoute } from "@tanstack/react-router";
import { AnalyticsPage } from "@/features/weather/pages";
import { pageHead } from "@/features/weather/data";
export const Route = createFileRoute("/analytics")({
  head: () =>
    pageHead(
      "Climate analytics",
      "Explore monthly historical temperature and rainfall with sourced reanalysis data.",
    ),
  component: AnalyticsPage,
});
