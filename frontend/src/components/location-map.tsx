"use client";
import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import { LocateFixed } from "lucide-react";
import type { Location, MapConfig, Station } from "@/lib/types";
export default function LocationMap({
  location,
  stations,
  config,
}: {
  location: Location | null;
  stations: Station[];
  config: MapConfig;
}) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const [tileError, setTileError] = useState(false);
  useEffect(() => {
    if (!container.current) return;
    const m = L.map(container.current, { scrollWheelZoom: false }).setView(
      location ? [location.latitude, location.longitude] : [22.5, 79],
      location ? 10 : 5,
    );
    map.current = m;
    const tile = L.tileLayer(config.tile_url, {
      attribution:
        '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
      maxZoom: 18,
    });
    tile.on("tileerror", () => setTileError(true));
    tile.addTo(m);
    if (location) {
      const popup = document.createElement("div");
      const title = document.createElement("strong");
      title.textContent = location.name;
      popup.append(
        title,
        document.createElement("br"),
        document.createTextNode(
          "Geographic selection · not a monitoring station. AQI unavailable.",
        ),
      );
      const selectedMarker = L.marker([location.latitude, location.longitude], {
        title: `${location.name}: selected geography, not a monitoring station`,
        icon: L.divIcon({
          className: "",
          html: '<div class="map-location-dot"></div>',
          iconSize: [15, 15],
        }),
      })
        .addTo(m)
        .bindPopup(popup);
      selectedMarker
        .getElement()
        ?.setAttribute(
          "aria-label",
          `${location.name}: selected geography, AQI unavailable`,
        );
    }
    for (const s of stations) {
      const popup = document.createElement("div");
      const title = document.createElement("strong");
      title.textContent = s.name;
      popup.append(
        title,
        document.createElement("br"),
        document.createTextNode(
          `Verified station metadata · ${s.active ? "active" : "inactive"}. Operator: ${s.operator ?? "not supplied"}. No eligible AQI.`,
        ),
      );
      const marker = L.circleMarker([s.latitude, s.longitude], {
        radius: 7,
        fillColor: "#48cbe8",
        color: "#fff",
        weight: 2,
        fillOpacity: 1,
      })
        .addTo(m)
        .bindPopup(popup);
      const element = marker.getElement();
      element?.setAttribute("role", "button");
      element?.setAttribute("tabindex", "0");
      element?.setAttribute(
        "aria-label",
        `${s.name}: verified station metadata, AQI unavailable`,
      );
      element?.addEventListener("keydown", (event) => {
        if (
          (event as KeyboardEvent).key === "Enter" ||
          (event as KeyboardEvent).key === " "
        ) {
          event.preventDefault();
          marker.openPopup();
        }
      });
    }
    return () => {
      m.remove();
      map.current = null;
    };
  }, [location, stations, config]);
  return (
    <div className="map-box">
      <div
        ref={container}
        aria-label="Interactive OpenStreetMap of selected location and verified monitoring stations"
      />
      <button
        className="button secondary"
        style={{ position: "absolute", right: 14, top: 14, zIndex: 5 }}
        onClick={() => {
          map.current?.setView(
            location ? [location.latitude, location.longitude] : [22.5, 79],
            location ? 10 : 5,
          );
        }}
      >
        <LocateFixed size={14} />
        Recenter
      </button>
      <div className="map-legend">
        <p>
          <span className="status-dot" />
          Selected geography · no AQI implied
        </p>
        <p>
          <span className="status-dot" style={{ background: "#48cbe8" }} />
          Verified station metadata: {stations.length}
        </p>
        {tileError && (
          <p role="status">
            Some map tiles could not load. Check connectivity.
          </p>
        )}
      </div>
    </div>
  );
}
