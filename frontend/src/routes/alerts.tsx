import { createFileRoute } from "@tanstack/react-router";
import { AlertsPage } from "@/features/weather/pages";
import { pageHead } from "@/features/weather/data";
export const Route = createFileRoute("/alerts")({
  head: () =>
    pageHead(
      "Weather advisories",
      "Monitor forecast threshold advisories with clear source attribution.",
    ),
  component: AlertsPage,
});
