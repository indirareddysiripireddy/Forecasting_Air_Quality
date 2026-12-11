"use client";
import { EnvironmentalBrief } from "./public-workspace";
import { useState } from "react";
import { BrainCircuit, Layers3, ShieldCheck, Sparkles } from "lucide-react";
import { useApp } from "@/components/providers";
import {
  Badge,
  Notice,
  PageTitle,
  Panel,
  ResearchNotice,
  Scope,
  SectionLink,
  State,
} from "@/components/ui";
import { api, request } from "@/lib/api";
import { number, time } from "@/lib/data";
import { useResource } from "@/lib/use-resource";
interface Explanation {
  status: string;
  method?: string;
  feature_names?: string[];
  contributions?: number[][];
  limitations?: string[];
  reason?: string;
}
export function Insights() {
  const { location, publicMode } = useApp();
  const models = useResource(
    location ? `insight-models:${location.id}` : null,
    () => api.models("pm25", 24),
  );
  const reportMode =
    publicMode ||
    !!models.result?.meta.warnings.includes(
      "PUBLISHED_HISTORICAL_RESEARCH_SNAPSHOT",
    );
  const sources = useResource("insight-sources", api.sources);
  const candidates =
    models.result?.data.filter(
      (m) => reportMode || m.location_id === location?.id,
    ) ?? [];
  const [version, setVersion] = useState("");
  const selected =
    candidates.find((m) => m.version === version) ??
    candidates.find((m) => m.selected_on_validation) ??
    candidates[0];
  const explanation = useResource(
    selected ? `explanation:${selected.version}` : null,
    () =>
      request<Explanation>(
        `/models/${encodeURIComponent(selected!.version)}/explanations`,
      ),
  );
  const details = explanation.result?.data;
  const contributions = details?.contributions ?? [];
  const bars = (details?.feature_names ?? [])
    .map((name, i) => ({
      name,
      value: contributions.length
        ? contributions.reduce((sum, row) => sum + Math.abs(row[i] ?? 0), 0) /
          contributions.length
        : 0,
    }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 10);
  const max = Math.max(...bars.map((b) => b.value), 1e-9);
  return (
    <>
      <PageTitle
        title="Explainable AI Pollution Insights (SHAP)"
        eyebrow="AI POLLUTION INSIGHTS"
        description="Inspect what influences the research model, and understand what the evidence can actually say."
      />
      <Scope source={false} />
      <div className="mb">
        <EnvironmentalBrief />
      </div>
      <div className="grid-equal mb">
        <article className="panel info-card">
          <span className="feature-icon">
            <BrainCircuit size={22} />
          </span>
          <h3>Explainable, with boundaries.</h3>
          <p>
            SHAP describes how features influence the trained regressor. It does
            not identify physical pollution causes, establish causality or
            provide medical advice.
          </p>
        </article>
        <article className="panel info-card">
          <span className="feature-icon cyan-icon">
            <ShieldCheck size={22} />
          </span>
          <h3>Evidence before narrative.</h3>
          <p>
            No generative pollution story is invented here. Insights below come
            from stored model explanations and provider metadata, with their
            limitations retained.
          </p>
        </article>
      </div>
      <ResearchNotice />
      {reportMode && (
        <Notice>
          Published New Delhi research explanations · 10 December 2026. SHAP
          values describe historical model behaviour, independently of your
          currently selected city.
        </Notice>
      )}
      <div className="grid-2 mt">
        <Panel
          title="What shapes the PM2.5 +24h model?"
          eyebrow="MEAN ABSOLUTE SHAP · HELD-OUT EXPLANATIONS"
          action={<Sparkles size={16} className="green" />}
        >
          {candidates.length > 0 && (
            <div className="panel-body">
              <label htmlFor="insight-model">Research model</label>
              <select
                id="insight-model"
                value={selected?.version ?? ""}
                onChange={(e) => setVersion(e.target.value)}
                style={{ width: "100%" }}
              >
                {candidates.map((m) => (
                  <option key={m.id} value={m.version}>
                    {m.algorithm.replaceAll("_", " ")} · {m.version}
                  </option>
                ))}
              </select>
            </div>
          )}
          {models.loading ||
          models.error ||
          explanation.loading ||
          explanation.error ? (
            <State
              loading={models.loading || explanation.loading}
              error={models.error ?? explanation.error}
              retry={() => {
                models.reload();
                explanation.reload();
              }}
            />
          ) : bars.length ? (
            <>
              <div className="shap-bars">
                {bars.map((b) => (
                  <div className="shap-row" key={b.name}>
                    <div className="shap-label">
                      <span>{b.name.replaceAll("_", " ")}</span>
                      <span>{number(b.value, 3)} µg/m³</span>
                    </div>
                    <div className="shap-track">
                      <span style={{ width: `${(b.value / max) * 100}%` }} />
                    </div>
                  </div>
                ))}
              </div>
              <div className="panel-body small muted">
                Method: {details?.method} · {contributions.length} held-out
                explanations. Magnitude shows model influence, not whether a
                feature physically increases pollution.
                {details?.limitations?.map((l) => (
                  <p key={l} className="mt">
                    {l}
                  </p>
                ))}
              </div>
            </>
          ) : (
            <State
              title="No explanation available"
              description={
                details?.reason ??
                "No trained PM2.5 +24h model exists for this location."
              }
            />
          )}
        </Panel>
        <Panel
          title="Know your data layers"
          action={<Layers3 size={16} className="cyan-text" />}
        >
          <div className="panel-body">
            {[
              {
                title: "Observed measurements",
                description:
                  "Physical station readings, only when a verified provider supplies them.",
                tone: "green",
              },
              {
                title: "Modelled estimates",
                description:
                  "Atmospheric grid data. Spatial and historical availability limits apply.",
                tone: "cyan",
              },
              {
                title: "External forecasts",
                description:
                  "A third-party atmospheric outlook, identified by source and retrieval time.",
                tone: "cyan",
              },
              {
                title: "Research ML predictions",
                description:
                  "Locally trained regressors; retrospective modelled-target performance is experimental.",
                tone: "amber",
              },
            ].map((x) => (
              <div key={x.title} className="mb">
                <Badge tone={x.tone as "green" | "cyan" | "amber"}>
                  {x.title}
                </Badge>
                <p className="small muted mt">{x.description}</p>
              </div>
            ))}
            <SectionLink href="/models">
              Inspect actual model performance
            </SectionLink>
          </div>
        </Panel>
      </div>
      <Panel
        className="mt"
        title="Source transparency"
        action={<Badge>Provider-reported availability</Badge>}
      >
        {sources.loading || sources.error ? (
          <State
            loading={sources.loading}
            error={sources.error}
            retry={sources.reload}
          />
        ) : (
          <div className="source-list">
            {sources.result?.data.map((s) => (
              <div className="source-item" key={s.code}>
                <span className="source-symbol">
                  {s.name.slice(0, 2).toUpperCase()}
                </span>
                <div>
                  <a href={s.source_url} target="_blank" rel="noreferrer">
                    <strong>{s.name} ↗</strong>
                  </a>
                  <p>{s.attribution}</p>
                  <p>
                    {publicMode
                      ? "Direct provider queries · no persisted ingestion"
                      : s.latest_ingestion_at
                        ? `Latest ingestion: ${time(s.latest_ingestion_at)}`
                        : "No verified ingestion recorded"}
                    {s.error_code ? ` · ${s.error_code}` : ""}
                  </p>
                </div>
                <Badge tone={s.configured ? "cyan" : "amber"}>
                  {publicMode ? "Direct API" : s.status.replaceAll("_", " ")}
                </Badge>
              </div>
            ))}
          </div>
        )}
      </Panel>
      <div className="mt">
        <Notice>
          No language-model-generated causal claims or invented insights are
          used. Available feature explanations are historical research evidence.
        </Notice>
      </div>
    </>
  );
}
