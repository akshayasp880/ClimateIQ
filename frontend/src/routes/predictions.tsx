import { createFileRoute } from "@tanstack/react-router";
import { PredictionPage } from "@/features/weather/pages";
import { pageHead } from "@/features/weather/data";
export const Route = createFileRoute("/predictions")({
  head: () =>
    pageHead(
      "Prediction lab",
      "Inspect weather API baselines and transparent machine learning evaluation status.",
    ),
  component: PredictionPage,
});
