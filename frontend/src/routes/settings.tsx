import { createFileRoute } from "@tanstack/react-router";
import { SettingsPage } from "@/features/weather/pages";
import { pageHead } from "@/features/weather/data";
export const Route = createFileRoute("/settings")({
  head: () => pageHead("Settings", "Manage your ClimateIQ location and temperature preferences."),
  component: SettingsPage,
});
