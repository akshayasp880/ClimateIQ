import { createFileRoute } from "@tanstack/react-router";
import { ForecastPage } from "@/features/weather/pages";
import { pageHead } from "@/features/weather/data";
export const Route = createFileRoute("/forecast")({
  head: () =>
    pageHead(
      "Weather forecast",
      "Explore live hourly and seven-day weather forecasts and compare locations.",
    ),
  component: ForecastPage,
});
