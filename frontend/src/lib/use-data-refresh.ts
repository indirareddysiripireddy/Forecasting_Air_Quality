"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "./api";

export function useDataRefresh(
  locationId: string | undefined,
  completed: () => void,
) {
  const complete = useRef(completed);
  useEffect(() => {
    complete.current = completed;
  });
  const [state, setState] = useState({
    locationId: "",
    busy: false,
    message: "",
    error: "",
  });
  const controller = useRef<AbortController | null>(null);
  useEffect(
    () => () => {
      controller.current?.abort();
    },
    [locationId],
  );
  const run = useCallback(async () => {
    if (!locationId) return;
    controller.current?.abort();
    const control = new AbortController();
    controller.current = control;
    setState({
      locationId,
      busy: true,
      message: "Requesting real modelled air quality and weather…",
      error: "",
    });
    try {
      const batch = await api.refreshLocation(locationId);
      let done = !batch.data.jobs.length;
      for (let n = 0; n < 60 && !done; n++) {
        if (control.signal.aborted) return;
        const jobs = await api.refreshStatus(locationId, batch.data.jobs);
        const failed = jobs.data.filter((j) => j.status === "dead_letter");
        if (failed.length)
          throw new ApiError(
            503,
            "PROVIDER_REFRESH_FAILED",
            failed
              .map((j) => j.last_error ?? "Provider unavailable")
              .join(" · "),
          );
        done = jobs.data.every((j) => j.status === "succeeded");
        if (!done) {
          setState({
            locationId,
            busy: true,
            message:
              "Ingestion queued or running. Waiting for the environmental worker…",
            error: "",
          });
          await new Promise((r) => setTimeout(r, 1500));
        }
      }
      if (!done)
        throw new ApiError(
          503,
          "REFRESH_PENDING",
          "Refresh has not completed. Check that the environmental worker is running, then retry. No new values are assumed.",
        );
      if (!control.signal.aborted) {
        setState({
          locationId,
          busy: false,
          message: batch.data.reused_recent_data
            ? "Recent provider retrieval reused."
            : "Real provider retrieval completed. Refreshing stored views.",
          error: "",
        });
        complete.current();
      }
    } catch (e) {
      if (!control.signal.aborted) {
        setState({
          locationId,
          busy: false,
          message: "",
          error: (e as Error).message,
        });
        complete.current();
      }
    }
  }, [locationId]);
  return {
    ...(state.locationId === locationId
      ? state
      : { busy: false, message: "", error: "" }),
    run,
  };
}
