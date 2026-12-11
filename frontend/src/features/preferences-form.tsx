"use client";
import { useState } from "react";
import { useApp } from "@/components/providers";
import { Notice, Panel } from "@/components/ui";
import type { PreferenceWrite } from "@/lib/types";

export function PreferencesForm() {
  const {
    preferences,
    locations,
    location,
    theme,
    savePreferences,
    saveProfile,
    user,
  } = useApp();
  const [appearance, setAppearance] = useState<PreferenceWrite["theme"]>(
    (preferences?.theme as PreferenceWrite["theme"]) ?? theme,
  );
  const [timezone, setTimezone] = useState(
    preferences?.timezone ?? "Asia/Kolkata",
  );
  const [defaultLocation, setDefaultLocation] = useState(
    preferences?.default_location_id ??
      (location?.id.startsWith("point:") ? "" : location?.id) ??
      "",
  );
  const [name, setName] = useState(user?.display_name ?? "");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      new Intl.DateTimeFormat("en", { timeZone: timezone }).format();
    } catch {
      setError("Enter a valid IANA timezone, for example Asia/Kolkata.");
      return;
    }
    setBusy(true);
    try {
      await savePreferences({
        theme: appearance,
        timezone,
        default_location_id: defaultLocation || null,
      });
      setMessage("Preferences saved to your account.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const profile = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setMessage("");
    setError("");
    try {
      await saveProfile(name.trim() || null);
      setMessage("Profile saved to your account.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="stack">
      <Panel title="Account preferences">
        <div className="panel-body">
          <form className="form-stack" onSubmit={submit}>
            <div>
              <label htmlFor="preference-theme">Saved appearance</label>
              <select
                id="preference-theme"
                value={appearance}
                onChange={(e) =>
                  setAppearance(e.target.value as PreferenceWrite["theme"])
                }
              >
                <option value="dark">Dark</option>
                <option value="light">Light</option>
                <option value="system">Follow system</option>
              </select>
            </div>
            <div>
              <label htmlFor="preference-timezone">
                Event display timezone · IANA
              </label>
              <input
                id="preference-timezone"
                required
                maxLength={64}
                value={timezone}
                onChange={(e) => setTimezone(e.target.value)}
                list="timezone-suggestions"
              />
              <datalist id="timezone-suggestions">
                <option value="Asia/Kolkata" />
                <option value="UTC" />
                <option value="Europe/London" />
              </datalist>
            </div>
            <div>
              <label htmlFor="preference-location">Default location</label>
              <select
                id="preference-location"
                value={defaultLocation}
                onChange={(e) => setDefaultLocation(e.target.value)}
              >
                <option value="">No default location</option>
                {locations
                  .filter((l) => !l.id.startsWith("point:"))
                  .map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.name}
                    </option>
                  ))}
              </select>
            </div>
            <button type="submit" className="button" disabled={busy}>
              Save account preferences
            </button>
          </form>
          <div className="mt">
            <Notice>
              Saved settings restore after sign-in. Alert and admin event
              timestamps use your display timezone; environmental charts and
              daily summaries keep the selected location’s timezone. Source
              selection stays browser-local.
            </Notice>
          </div>
        </div>
      </Panel>
      <Panel title="Edit profile">
        <form className="panel-body form-stack" onSubmit={profile}>
          <div>
            <label htmlFor="profile-name">Display name</label>
            <input
              id="profile-name"
              maxLength={100}
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
          <button type="submit" className="button secondary" disabled={busy}>
            Save profile
          </button>
        </form>
      </Panel>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      {message && (
        <p className="form-success" role="status">
          {message}
        </p>
      )}
    </div>
  );
}
