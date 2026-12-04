import { createFileRoute } from "@tanstack/react-router";
import { RiskPage } from "@/features/weather/pages";
import { pageHead } from "@/features/weather/data";
export const Route = createFileRoute("/risks")({
  head: () =>
    pageHead("Risk monitoring", "Explore forecast-based heat, rainfall and wind risk estimates."),
  component: RiskPage,
});
