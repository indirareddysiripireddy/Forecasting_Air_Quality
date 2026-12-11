"use client";
import { LandingScience, LandingTelemetry } from "@/components/stitch-panels";
import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  ChartNoAxesCombined,
  Globe2,
  Moon,
  ShieldCheck,
  Sparkles,
  Sun,
  Wind,
} from "lucide-react";
import { useApp } from "@/components/providers";
import { Badge, Logo } from "@/components/ui";
export default function Landing() {
  const { theme, toggleTheme } = useApp();
  return (
    <div className="landing">
      <a className="skip-link" href="#landing-main">
        Skip to content
      </a>
      <header className="landing-nav">
        <Logo />
        <nav className="landing-links" aria-label="Public navigation">
          <a href="#platform">Platform</a>
          <Link href="/explore">Explore air quality</Link>
          <Link href="/models">Our science</Link>
        </nav>
        <div className="landing-nav-actions">
          <button
            className="icon-button"
            onClick={toggleTheme}
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
          >
            {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
          </button>
          <Link href="/dashboard" className="button secondary">
            Open workspace <ArrowUpRight size={14} />
          </Link>
        </div>
      </header>
      <main id="landing-main">
        <section className="hero">
          <div>
            <Badge tone="green">
              <span className="status-dot" />
              ENVIRONMENTAL INTELLIGENCE, REIMAGINED
            </Badge>
            <h1>
              Understand the Air.
              <br />
              Predict the <em>Future.</em>
            </h1>
            <p>
              A clearer picture of the air around you. Explore environmental
              data, discover patterns and investigate what tomorrow could bring.
            </p>
            <div className="hero-actions">
              <Link href="/dashboard" className="button large">
                Explore your dashboard <ArrowRight size={17} />
              </Link>
              <Link href="/explore" className="button large ghost">
                <Globe2 size={16} />
                Explore the map
              </Link>
            </div>
            <div className="hero-telemetry-strip">
              <div>
                <strong>72h</strong>
                <span>External atmospheric outlook</span>
              </div>
              <div>
                <strong>3 Models</strong>
                <span>LR · Random Forest · XGBoost</span>
              </div>
              <div>
                <strong>SHAP</strong>
                <span>Recorded research explanations</span>
              </div>
            </div>
            <div className="hero-note">
              <ShieldCheck size={13} />
              India-first. Source-transparent. Built on real data.
            </div>
          </div>
          <LandingTelemetry />
        </section>
        <div className="landing-strip">
          <span>BUILT WITH OPEN ENVIRONMENTAL SOURCES</span>
          <strong>Open-Meteo</strong>
          <strong>OpenStreetMap</strong>
          <span>OpenAQ · access dependent</span>
          <span>CPCB · verified datasets only</span>
        </div>
        <section id="platform" className="landing-section">
          <div className="section-heading">
            <div>
              <span className="eyebrow green">CLARITY AT EVERY LAYER</span>
              <h2>Platform Capabilities</h2>
            </div>
            <p>
              One workspace for exploring air quality, comparing research models
              and understanding the evidence behind every number.
            </p>
          </div>
          <div className="landing-features">
            {[
              {
                icon: Globe2,
                title: "Interactive Location Explorer",
                description:
                  "Explore locations across India with pollutant concentrations, weather context and clear observation timestamps.",
                href: "/explore",
                cta: "Explore locations",
              },
              {
                icon: ChartNoAxesCombined,
                title: "72-Hour Atmospheric Forecasting",
                description:
                  "Investigate external atmospheric forecasts and explicitly labelled ML research predictions. Understand their limits.",
                href: "/forecast",
                cta: "Explore forecasting",
              },
              {
                icon: Sparkles,
                title: "Chronological Model Benchmarking",
                description:
                  "Compare actual model metrics, held-out results and SHAP explanations. No invented accuracy or hidden assumptions.",
                href: "/models",
                cta: "Enter the model lab",
              },
              {
                icon: ShieldCheck,
                title: "CPCB AQI Methodology",
                description:
                  "Inspect pollutant windows and eligibility requirements. An official index is withheld until the required evidence is available.",
                href: "/health",
                cta: "Understand the methodology",
              },
              {
                icon: Sparkles,
                title: "Explainable AI (SHAP)",
                description:
                  "Explore genuine feature contributions from recorded research experiments, without treating correlation as physical causation.",
                href: "/insights",
                cta: "Inspect model explanations",
              },
              {
                icon: Wind,
                title: "Threshold Alerts & Guidance",
                description:
                  "Set browser concentration rules, compare them with real estimates, and find official public-health information.",
                href: "/alerts",
                cta: "Create your watchlist",
              },
            ].map(({ icon: Icon, title, description, href, cta }) => (
              <article className="panel info-card" key={title}>
                <span className="feature-icon">
                  <Icon size={21} />
                </span>
                <h3>{title}</h3>
                <p>{description}</p>
                <Link className="text-link" href={href}>
                  {cta}
                  <ArrowUpRight size={14} />
                </Link>
              </article>
            ))}
          </div>
        </section>
        <LandingScience />
        <section className="landing-cta">
          <span className="eyebrow green">AEROSENSE AI</span>
          <h2 className="mt">Make room for a clearer perspective.</h2>
          <p>
            Real environmental data. Honest research. A workspace built for
            exploration.
          </p>
          <Link href="/dashboard" className="button large">
            Open your workspace <ArrowRight size={16} />
          </Link>
        </section>
      </main>
      <footer className="landing-footer">
        <Logo />
        <span>
          Forecasting Air Quality: A Data Science Approach for Air Pollution
          Prediction.
        </span>
        <Link className="text-link" href="/insights">
          Sources & methodology <ArrowUpRight size={13} />
        </Link>
      </footer>
    </div>
  );
}
