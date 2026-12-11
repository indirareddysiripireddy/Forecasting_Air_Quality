"use client";
import { BrowserPreferences } from "./public-workspace";
import { browserStorage } from "@/lib/browser-storage";
import { useState } from "react";
import Link from "next/link";
import { PreferencesForm } from "./preferences-form";
import { Check, LogIn, LogOut, Monitor, UserRound } from "lucide-react";
import { useApp } from "@/components/providers";
import { request } from "@/lib/api";
import type { User } from "@/lib/types";
import { Badge, Notice, PageTitle, Panel, Scope, State } from "@/components/ui";
export function SignInPanel() {
  const { signIn, publicMode } = useApp();
  const [register, setRegister] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      if (register) {
        await request<User>("/auth/register", {
          method: "POST",
          body: JSON.stringify({ email, password, display_name: name || null }),
        });
        setSuccess("Account created. Signing in…");
      }
      await signIn(email, password);
      setPassword("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  if (publicMode)
    return (
      <Panel title="Account services">
        <div className="panel-body">
          <Notice>
            Live environmental exploration is available without an account.
            Sign-in, saved preferences and alerts need the hosted FastAPI
            backend, which is not connected to this public deployment yet.
          </Notice>
          <Link className="button mt" href="/explore">
            Explore cities and current conditions
          </Link>
        </div>
      </Panel>
    );
  return (
    <Panel
      title={register ? "Create your account" : "Sign in to your workspace"}
      action={<LogIn size={17} className="green" />}
    >
      <div className="panel-body">
        <div className="tabs auth-tabs">
          <button
            aria-pressed={!register}
            onClick={() => {
              setRegister(false);
              setError("");
            }}
          >
            Sign in
          </button>
          <button
            aria-pressed={register}
            onClick={() => {
              setRegister(true);
              setError("");
            }}
          >
            Create account
          </button>
        </div>
        <form onSubmit={submit} className="form-stack">
          {register && (
            <div>
              <label htmlFor="auth-name">Display name</label>
              <input
                id="auth-name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                maxLength={100}
                autoComplete="name"
              />
            </div>
          )}
          <div>
            <label htmlFor="auth-email">Email address</label>
            <input
              id="auth-email"
              type="email"
              required
              maxLength={254}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="email"
              placeholder="you@example.com"
            />
          </div>
          <div>
            <label htmlFor="auth-password">
              Password{register ? " · at least 12 characters" : ""}
            </label>
            <input
              id="auth-password"
              type="password"
              minLength={register ? 12 : 1}
              maxLength={128}
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete={register ? "new-password" : "current-password"}
            />
          </div>
          {error && (
            <p role="alert" className="form-error">
              {error}
            </p>
          )}
          {success && (
            <p role="status" className="form-success">
              {success}
            </p>
          )}
          <button className="button" type="submit" disabled={busy}>
            <LogIn size={14} />
            {busy
              ? "Connecting…"
              : register
                ? "Create account & sign in"
                : "Sign in securely"}
          </button>
          <p className="small muted">
            Access tokens stay in memory. Refresh sessions use the backend’s
            HttpOnly cookie. No demo credentials are provided.
          </p>
        </form>
      </div>
    </Panel>
  );
}
function ConnectedAccount() {
  const {
    user,
    authReady,
    theme,
    toggleTheme,
    kind,
    signOut,
    preferences,
    preferenceError,
  } = useApp();
  const [feedback, setFeedback] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const logout = async () => {
    setBusy(true);
    setError("");
    try {
      await signOut();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <PageTitle
        title="Your workspace, your way"
        eyebrow="PROFILE & PREFERENCES"
        description="Manage your session and tailor the way you explore environmental data."
      />
      <div className="account-layout">
        <div className="stack">
          {!authReady ? (
            <Panel>
              <State loading />
            </Panel>
          ) : user ? (
            <Panel
              title="Your profile"
              action={<UserRound size={17} className="green" />}
            >
              <div className="panel-body">
                <div className="summary-row">
                  <span>Name</span>
                  <strong>{user.display_name ?? "Not supplied"}</strong>
                </div>
                <div className="summary-row">
                  <span>Email</span>
                  <strong style={{ overflowWrap: "anywhere", maxWidth: "70%" }}>
                    {user.email}
                  </strong>
                </div>
                <div className="summary-row">
                  <span>Role</span>
                  <Badge tone="cyan">{user.role}</Badge>
                </div>
                <div className="summary-row">
                  <span>Account status</span>
                  <strong>{user.active ? "Active" : "Inactive"}</strong>
                </div>
                {error && (
                  <p className="form-error mt" role="alert">
                    {error}
                  </p>
                )}
                <button
                  className="button secondary mt"
                  onClick={() => void logout()}
                  disabled={busy}
                >
                  <LogOut size={14} />
                  {busy ? "Signing out…" : "Sign out"}
                </button>
              </div>
            </Panel>
          ) : (
            <SignInPanel />
          )}
          <Notice>
            Profile and preferences are saved through authenticated APIs.
            Password recovery and email delivery remain unavailable.
          </Notice>
        </div>
        <div className="stack">
          {user && (
            <PreferencesForm key={user.id + String(preferences !== null)} />
          )}
          {preferenceError && (
            <p className="form-error" role="alert">
              Preferences could not load: {preferenceError}
            </p>
          )}
          <Panel
            title="Display preferences"
            action={<Monitor size={17} className="cyan-text" />}
          >
            <div className="panel-body">
              <div className="summary-row">
                <span>Appearance</span>
                <button
                  className="button secondary"
                  onClick={() => {
                    toggleTheme();
                    setFeedback("Appearance saved in this browser.");
                  }}
                >
                  {theme === "dark" ? "Switch to light" : "Switch to dark"} mode
                </button>
              </div>
              <div className="summary-row">
                <span>Current source selection</span>
                <strong>{kind.replaceAll("_", " ")}</strong>
              </div>
              <div className="mt">
                <p className="small muted mb">
                  Choose your default location and source below. These
                  preferences persist in this browser only.
                </p>
                <Scope />
              </div>
              <button
                className="button secondary"
                onClick={() => {
                  browserStorage.removeItem("aerosense-location");
                  browserStorage.removeItem("aerosense-kind");
                  setFeedback(
                    "Saved location/source preferences cleared. They reset on the next visit.",
                  );
                }}
              >
                <Check size={13} />
                Clear saved location & source
              </button>
              {feedback && (
                <p className="form-success mt" role="status">
                  {feedback}
                </p>
              )}
              <div className="mt">
                <Notice>
                  Location timezone controls chart labels. Research mode always
                  requires explicit opt-in on the forecast page.
                </Notice>
              </div>
            </div>
          </Panel>
          <article className="panel info-card">
            <h3>A workspace built on trust.</h3>
            <p>
              Signing in does not create observations, activate models or enable
              email alerts. Data access, scientific eligibility and
              administrator permissions remain enforced by the backend.
            </p>
          </article>
        </div>
      </div>
    </>
  );
}

export function Account() {
  const { publicMode } = useApp();
  return publicMode ? <BrowserPreferences /> : <ConnectedAccount />;
}
