"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import type { Envelope } from "./types";
export function useResource<T>(
  key: string | null,
  loader: () => Promise<Envelope<T>>,
) {
  const ref = useRef(loader);
  useEffect(() => {
    ref.current = loader;
  });
  const [revision, setRevision] = useState(0);
  const reload = useCallback(() => setRevision((n) => n + 1), []);
  const [state, setState] = useState<{
    key: string | null;
    revision: number;
    result: Envelope<T> | null;
    error: Error | null;
    loading: boolean;
  }>({ key: null, revision: -1, result: null, error: null, loading: false });
  useEffect(() => {
    if (!key) return;
    let active = true;
    ref
      .current()
      .then((result) => {
        if (active)
          setState({ key, revision, result, error: null, loading: false });
      })
      .catch((error) => {
        if (active)
          setState({ key, revision, result: null, error, loading: false });
      });
    return () => {
      active = false;
    };
  }, [key, revision]);
  const matches = state.key === key && state.revision === revision;
  return {
    result: matches ? state.result : null,
    error: matches ? state.error : null,
    loading: !!key && (!matches || state.loading),
    reload,
  };
}
