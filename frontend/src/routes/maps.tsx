import { createFileRoute } from "@tanstack/react-router";
import { MapsPage } from "@/features/weather/pages";
import { pageHead } from "@/features/weather/data";
export const Route = createFileRoute("/maps")({
  head: () =>
    pageHead("Interactive maps", "Select map locations to explore live point weather forecasts."),
  component: MapsPage,
});
