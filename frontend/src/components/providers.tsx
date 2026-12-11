"use client";
import { browserStorage } from "@/lib/browser-storage";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import { api, setAccessToken } from "@/lib/api";
import type {
  Kind,
  Location,
  User,
  Preferences,
  PreferenceWrite,
} from "@/lib/types";

interface AppState {
  publicMode: boolean;
  askForLocation: () => void;
  locating: boolean;
  locationMessage: string;
  locations: Location[];
  location: Location | null;
  locationError: string | null;
  loadingLocations: boolean;
  selectLocation: (id: string) => void;
  reloadLocations: () => Promise<void>;
  addLocation: (location: Location) => void;
  kind: Kind;
  setKind: (kind: Kind) => void;
  theme: "dark" | "light";
  toggleTheme: () => void;
  user: User | null;
  authReady: boolean;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  preferences: Preferences | null;
  preferenceError: string;
  savePreferences: (payload: PreferenceWrite) => Promise<void>;
  saveProfile: (name: string | null) => Promise<void>;
}
const Context = createContext<AppState | null>(null);
export const useApp = () => {
  const value = useContext(Context);
  if (!value) throw new Error("App provider is missing");
  return value;
};
export function Providers({ children }: { children: React.ReactNode }) {
  const [locations, setLocations] = useState<Location[]>([]);
  const [selected, setSelected] = useState("");
  const [locationError, setLocationError] = useState<string | null>(null);
  const [loadingLocations, setLoadingLocations] = useState(true);
  const [kind, setKindState] = useState<Kind>("modelled_estimate");
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [user, setUser] = useState<User | null>(null);
  const [authReady, setAuthReady] = useState(false);
  const [preferences, setPreferences] = useState<Preferences | null>(null);
  const [preferenceError, setPreferenceError] = useState("");
  const explicitLocation = useRef(false);
  const signingIn = useRef(false);
  const [publicMode, setPublicMode] = useState(false);
  const [locationPrompt, setLocationPrompt] = useState(false);
  const [locating, setLocating] = useState(false);
  const [locationMessage, setLocationMessage] = useState("");
  const locationDialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (locationPrompt && !locationDialog.current?.open)
      locationDialog.current?.showModal();
  }, [locationPrompt]);
  const closeLocationPrompt = () => {
    setLocationPrompt(false);
    locationDialog.current?.close();
    if (user)
      browserStorage.setItem(`aerosense-location-prompt:${user.id}`, "done");
  };
  const requestDeviceLocation = async () => {
    if (!navigator.geolocation) {
      setLocationMessage(
        "This browser does not support location access. Choose a city instead.",
      );
      return;
    }
    setLocating(true);
    setLocationMessage("");
    try {
      const p = await new Promise<GeolocationPosition>((resolve, reject) =>
        navigator.geolocation.getCurrentPosition(resolve, reject, {
          enableHighAccuracy: false,
          timeout: 12000,
          maximumAge: 60000,
        }),
      );
      const r = await api.currentLocation(
        p.coords.latitude,
        p.coords.longitude,
        Intl.DateTimeFormat().resolvedOptions().timeZone,
      );
      setLocations((ls) => [
        ...ls.filter((l) => !l.id.startsWith("point:")),
        r.data,
      ]);
      setSelected(r.data.id);
      explicitLocation.current = true;
      setKindState("modelled_estimate");
      setLocationMessage(
        "Showing real grid estimates for your current location. Coordinates are rounded to about 1 km.",
      );
      closeLocationPrompt();
    } catch (e) {
      const code =
        typeof e === "object" && e !== null && "code" in e ? e.code : null;
      setLocationMessage(
        code === 1
          ? "Location access was declined. You can choose any city instead."
          : code === 3
            ? "Location lookup timed out. Please retry or choose a city."
            : e instanceof Error
              ? e.message
              : "Your location could not be determined. Choose a city or try again.",
      );
    } finally {
      setLocating(false);
    }
  };
  useEffect(() => {
    void api
      .health()
      .then((r) => setPublicMode(r.data.status === "public_provider_mode"))
      .catch(() => undefined);
  }, []);
  useEffect(() => {
    if (
      user &&
      authReady &&
      !signingIn.current &&
      !browserStorage.getItem(`aerosense-location-prompt:${user.id}`)
    )
      setLocationPrompt(true);
  }, [user, authReady]);
  const applyPreferences = useCallback((p: Preferences) => {
    setPreferences(p);
    setPreferenceError("");
    const t =
      p.theme === "system"
        ? matchMedia("(prefers-color-scheme: light)").matches
          ? "light"
          : "dark"
        : p.theme === "light"
          ? "light"
          : "dark";
    setTheme(t);
    document.documentElement.dataset.theme = t;
    browserStorage.setItem("aerosense-theme", t);
    if (p.default_location_id && !explicitLocation.current) {
      setSelected(p.default_location_id);
      browserStorage.setItem("aerosense-location", p.default_location_id);
    }
  }, []);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const setKind = (v: Kind) => {
    setKindState(v);
    browserStorage.setItem("aerosense-kind", v);
  };
  const selectLocation = (id: string) => {
    explicitLocation.current = true;
    setSelected(id);
    setLocationMessage("");
    if (!id.startsWith("point:"))
      browserStorage.setItem("aerosense-location", id);
  };
  const reloadLocations = useCallback(async () => {
    setLoadingLocations(true);
    setLocationError(null);
    try {
      const r = await api.locations();
      setLocations((previous) =>
        [
          ...previous.filter((l) => l.id.startsWith("point:")),
          [...r.data].sort(
            (a, b) =>
              Number(b.country_code === "IN") -
                Number(a.country_code === "IN") || a.name.localeCompare(b.name),
          ),
        ].flat(),
      );
      setSelected((id) =>
        id.startsWith("point:") || r.data.some((l) => l.id === id)
          ? id
          : (r.data.find((l) => l.name === "New Delhi")?.id ??
            r.data.find((l) => l.country_code === "IN")?.id ??
            r.data[0]?.id ??
            ""),
      );
    } catch (e) {
      setLocationError((e as Error).message);
    } finally {
      setLoadingLocations(false);
    }
  }, []);
  const schedule = useCallback(function refreshSchedule(seconds: number) {
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(
      async () => {
        try {
          const r = await api.refresh();
          setAccessToken(r.data.access_token, true);
          refreshSchedule(r.data.expires_in);
        } catch {
          setAccessToken(null);
          setUser(null);
        }
      },
      Math.max(5, seconds - 60) * 1000,
    );
  }, []);
  useEffect(() => {
    const saved = browserStorage.getItem("aerosense-theme");
    const t = saved === "light" ? "light" : "dark";
    setTheme(t);
    document.documentElement.dataset.theme = t;
    setSelected(
      browserStorage.getItem("aerosense-home-city") ??
        browserStorage.getItem("aerosense-location") ??
        "",
    );
    const k = browserStorage.getItem("aerosense-kind");
    if (k === "station_observation" || k === "modelled_estimate")
      setKindState(k);
    void reloadLocations();
    let live = true;
    api
      .refresh()
      .then(async (r) => {
        if (!live) return;
        setAccessToken(r.data.access_token);
        const me = await api.me();
        if (live) {
          setUser(me.data);
          schedule(r.data.expires_in);
          try {
            const prefs = await api.preferences();
            if (live) applyPreferences(prefs.data);
          } catch (e) {
            if (live) setPreferenceError((e as Error).message);
          }
        }
      })
      .catch(() => {
        if (live) setAccessToken(null);
      })
      .finally(() => {
        if (live) setAuthReady(true);
      });
    const expired = () => {
      setUser(null);
      setPreferences(null);
      if (timer.current) clearTimeout(timer.current);
    };
    window.addEventListener("aerosense:session-expired", expired);
    return () => {
      live = false;
      if (timer.current) clearTimeout(timer.current);
      window.removeEventListener("aerosense:session-expired", expired);
    };
  }, [reloadLocations, schedule, applyPreferences]);
  const toggleTheme = () => {
    const t = theme === "dark" ? "light" : "dark";
    setTheme(t);
    document.documentElement.dataset.theme = t;
    browserStorage.setItem("aerosense-theme", t);
  };
  const signIn = async (email: string, password: string) => {
    signingIn.current = true;
    try {
      const r = await api.login(email, password);
      setAccessToken(r.data.access_token);
      const me = await api.me();
      setUser(me.data);
      schedule(r.data.expires_in);
      try {
        const prefs = await api.preferences();
        applyPreferences(prefs.data);
      } catch (e) {
        setPreferenceError((e as Error).message);
      }
      setLocationPrompt(true);
    } finally {
      signingIn.current = false;
    }
  };
  const signOut = async () => {
    await api.logout();
    setAccessToken(null);
    setUser(null);
    setPreferences(null);
    if (timer.current) clearTimeout(timer.current);
  };
  return (
    <Context.Provider
      value={{
        publicMode,
        askForLocation: () => {
          setLocationMessage("");
          setLocationPrompt(true);
        },
        locating,
        locationMessage,
        locations,
        location: locations.find((l) => l.id === selected) ?? null,
        locationError,
        loadingLocations,
        selectLocation,
        reloadLocations,
        addLocation: (l) => {
          setLocations((ls) =>
            ls.some((x) => x.id === l.id) ? ls : [...ls, l],
          );
          selectLocation(l.id);
        },
        kind,
        setKind,
        theme,
        toggleTheme,
        user,
        authReady,
        signIn,
        signOut,
        preferences,
        preferenceError,
        savePreferences: async (payload) => {
          const r = await api.savePreferences(payload);
          applyPreferences(r.data);
        },
        saveProfile: async (name) => {
          const r = await api.saveProfile(name);
          setUser(r.data);
        },
      }}
    >
      {children}
      {locationPrompt && (
        <dialog
          ref={locationDialog}
          className="location-dialog"
          aria-labelledby="location-dialog-title"
          onCancel={(e) => {
            e.preventDefault();
            closeLocationPrompt();
          }}
        >
          <div className="location-dialog-icon" aria-hidden="true">
            ◎
          </div>
          <span className="eyebrow">YOUR LOCAL ATMOSPHERE</span>
          <h2 id="location-dialog-title">What’s the air like around you?</h2>
          <p>
            Allow location access to see real air quality and weather estimates
            for where you are. You can also explore any city.
          </p>
          <p className="small muted">
            Coordinates are rounded to about 1 km before being sent, used only
            for this session, and never published as a monitoring station. Your
            browser controls permission.
          </p>
          {locationMessage && (
            <p role="status" className="form-error">
              {locationMessage}
            </p>
          )}
          <div className="location-dialog-actions">
            <button
              className="button"
              disabled={locating}
              onClick={() => void requestDeviceLocation()}
            >
              {locating ? "Finding your location…" : "Use current location"}
            </button>
            <button
              className="button secondary"
              disabled={locating}
              onClick={closeLocationPrompt}
            >
              Choose a city instead
            </button>
          </div>
        </dialog>
      )}
    </Context.Provider>
  );
}
