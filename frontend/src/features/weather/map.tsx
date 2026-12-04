import { useEffect, useRef } from "react";
import type { ReactElement } from "react";
import type { Map as LeafletMap } from "leaflet";

import type { CitySnapshot, Place } from "./data";

export type WeatherMapLayer = "location" | "temperature" | "rainfall" | "wind" | "risk";

function markerColorForSnapshot(snapshot: CitySnapshot, layer: WeatherMapLayer): string {
  if (layer === "temperature") {
    if (snapshot.temperature_c >= 35) {
      return "#ef4444";
    }
    if (snapshot.temperature_c >= 26) {
      return "#f59e0b";
    }
    return "#38bdf8";
  }
  if (layer === "rainfall") {
    if (snapshot.rain_probability >= 60 || snapshot.precipitation_mm >= 5) {
      return "#38bdf8";
    }
    if (snapshot.rain_probability >= 30) {
      return "#60a5fa";
    }
    return "#64748b";
  }
  if (layer === "wind") {
    if (snapshot.wind_speed_kmh >= 35) {
      return "#f59e0b";
    }
    return "#2dd4bf";
  }
  if (layer === "risk") {
    if (snapshot.highest_risk_level === "High") {
      return "#ef4444";
    }
    if (snapshot.highest_risk_level === "Moderate") {
      return "#f59e0b";
    }
    return "#22c55e";
  }
  return "#38bdf8";
}

function markerLabelForSnapshot(snapshot: CitySnapshot, layer: WeatherMapLayer): string {
  if (layer === "temperature") {
    return `${snapshot.name}: ${Math.round(snapshot.temperature_c)}°C`;
  }
  if (layer === "rainfall") {
    return `${snapshot.name}: ${Math.round(snapshot.rain_probability)}% rain`;
  }
  if (layer === "wind") {
    return `${snapshot.name}: ${Math.round(snapshot.wind_speed_kmh)} km/h`;
  }
  if (layer === "risk") {
    return `${snapshot.name}: ${snapshot.highest_risk_level}`;
  }
  return snapshot.name;
}

export function WeatherMap({
  place,
  onSelect,
  compact = false,
  snapshots = [],
  layer = "location",
}: Readonly<{
  place: Place;
  onSelect?: (place: Place) => void;
  compact?: boolean;
  snapshots?: ReadonlyArray<CitySnapshot>;
  layer?: WeatherMapLayer;
}>): ReactElement {
  const element = useRef<HTMLDivElement>(null);
  const map = useRef<LeafletMap | null>(null);

  useEffect(() => {
    let disposed = false;
    const container = element.current;
    async function setup(): Promise<void> {
      const { map: makeMap, tileLayer, circleMarker } = await import("leaflet");
      if (disposed || container === null) {
        return;
      }
      const instance = makeMap(container, {
        zoomControl: true,
        scrollWheelZoom: !compact,
      }).setView([place.latitude, place.longitude], compact ? 7 : 5);
      map.current = instance;
      tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "© OpenStreetMap contributors",
        maxZoom: 19,
      }).addTo(instance);

      for (const snap of snapshots) {
        const color = markerColorForSnapshot(snap, layer);
        const cityMarker = circleMarker([snap.latitude, snap.longitude], {
          radius: snap.name === place.name ? 10 : 8,
          color,
          fillColor: color,
          fillOpacity: 0.55,
          weight: 2,
        }).addTo(instance);
        cityMarker.bindTooltip(markerLabelForSnapshot(snap, layer), {
          permanent: !compact,
          direction: "top",
          className: "map-place-label",
        });
        if (onSelect !== undefined) {
          cityMarker.on("click", () => {
            onSelect({
              id: snap.location_id,
              name: snap.name,
              country: snap.country,
              latitude: snap.latitude,
              longitude: snap.longitude,
            });
          });
        }
      }

      const selectedAlreadyInSnapshots = snapshots.some((s) => s.name === place.name);
      if (!selectedAlreadyInSnapshots) {
        const marker = circleMarker([place.latitude, place.longitude], {
          radius: 8,
          className: "location-marker",
        }).addTo(instance);
        marker.bindTooltip(place.name, {
          permanent: true,
          direction: "top",
          className: "map-place-label",
        });
      }

      if (onSelect !== undefined) {
        instance.on("click", (event) => {
          onSelect({
            name: "Selected point",
            country: `${event.latlng.lat.toFixed(2)}°, ${event.latlng.lng.toFixed(2)}°`,
            latitude: event.latlng.lat,
            longitude: event.latlng.lng,
          });
        });
      }
    }
    void setup();
    return () => {
      disposed = true;
      map.current?.remove();
      map.current = null;
    };
  }, [place, onSelect, compact, snapshots, layer]);

  return (
    <div
      ref={element}
      className={compact ? "weather-map compact-map" : "weather-map full-map"}
      aria-label={`Weather map centered on ${place.name}`}
    />
  );
}
