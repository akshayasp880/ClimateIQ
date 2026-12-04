import { createFileRoute } from "@tanstack/react-router";
import { Dashboard } from "@/features/weather/dashboard";
import { pageHead } from "@/features/weather/data";
export const Route = createFileRoute("/")({
  head: () =>
    pageHead("Weather overview", "Live weather, hourly forecasts and climate risk intelligence."),
  component: Dashboard,
});
