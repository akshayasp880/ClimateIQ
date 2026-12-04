import { createFileRoute } from "@tanstack/react-router";
import { Chat } from "@/features/chat/chat";
import { pageHead } from "@/features/weather/data";
export const Route = createFileRoute("/climatebot")({
  head: () =>
    pageHead(
      "ClimateBot",
      "Ask ClimateIQ’s AI assistant about your selected location and live weather forecast.",
    ),
  component: Chat,
});
