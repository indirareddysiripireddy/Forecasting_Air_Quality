"use client";
import { EvidenceBars } from "@/components/stitch-panels";
import { useApp } from "@/components/providers";
import { useState } from "react";
import { FlaskConical } from "lucide-react";
import { api } from "@/lib/api";
import { comparison, number, pollutants } from "@/lib/data";
import type { Model, Pollutant } from "@/lib/types";
import { useResource } from "@/lib/use-resource";
import {
  Badge,
  Notice,
  PageTitle,
  Panel,
  ResearchNotice,
  State,
} from "@/components/ui";
import { TrendChart } from "@/components/charts";
const algorithms: Record<string, string> = {
  linear_regression: "Linear Regression",
  random_forest: "Random Forest",
  xgboost: "XGBoost",
};
export function Backtest({ model }: { model: Model }) {
  const backtest = useResource(`backtest:${model.version}`, () =>
    api.backtest(model.version),
  );
  return (
    <Panel
      title="Actual versus predicted"
      eyebrow="HELD-OUT BACKTEST · NOT LIVE OBSERVATIONS"
      action={
        <Badge tone="cyan">
          {algorithms[model.algorithm] ?? model.algorithm}
        </Badge>
      }
    >
      {backtest.loading || backtest.error ? (
        <State
          loading={backtest.loading}
          error={backtest.error}
          retry={backtest.reload}
        />
      ) : (
        <>
          <TrendChart
            comparison
            unit={model.target === "co" ? "mg/m³" : "µg/m³"}
            points={
              backtest.result?.data.points.map((p) => ({
                at: String(p.target_at),
                value: null,
                actual: typeof p.actual === "number" ? p.actual : null,
                predicted:
                  typeof p[model.algorithm] === "number"
                    ? (p[model.algorithm] as number)
                    : null,
              })) ?? []
            }
          />
          <div className="panel-body small muted">
            First {backtest.result?.data.points.length ?? 0} held-out pairs ·
            target: {model.training_target_kind?.replaceAll("_", " ")} ·{" "}
            {model.evaluation_mode?.replaceAll("_", " ")}. Forecast outcomes are
            not station-ground-truth validation.
          </div>
        </>
      )}
    </Panel>
  );
}
export function Models() {
  const { publicMode } = useApp();
  const [target, setTarget] = useState<Pollutant>("pm25");
  const [horizon, setHorizon] = useState(24);
  const [dataset, setDataset] = useState("");
  const [version, setVersion] = useState("");
  const models = useResource(`models:${target}:${horizon}`, () =>
    api.models(target, horizon),
  );
  const reportMode =
    publicMode ||
    !!models.result?.meta.warnings.includes(
      "PUBLISHED_HISTORICAL_RESEARCH_SNAPSHOT",
    );
  const datasets = [
    ...new Set(models.result?.data.map((m) => m.dataset_version_id) ?? []),
  ];
  const selectedDataset = datasets.includes(dataset) ? dataset : datasets[0];
  const metrics = useResource(
    selectedDataset ? `metrics:${target}:${horizon}:${selectedDataset}` : null,
    () => api.metrics(target, horizon, selectedDataset),
  );
  const all = comparison(
    models.result?.data ?? [],
    metrics.result?.data ?? [],
    selectedDataset ?? "",
  );
  // Keep cohorts separate: dataset, location, target-kind and evaluation mode must match.
  const cohorts = [
    ...new Set(
      all.map(
        (r) =>
          `${r.model.location_id}|${r.model.training_target_kind}|${r.model.evaluation_mode}`,
      ),
    ),
  ];
  const [cohort, setCohort] = useState("");
  const chosenCohort = cohorts.includes(cohort) ? cohort : cohorts[0];
  const rows = all
    .filter(
      (r) =>
        `${r.model.location_id}|${r.model.training_target_kind}|${r.model.evaluation_mode}` ===
        chosenCohort,
    )
    .sort((a, b) =>
      (b.model.training_finished_at ?? "").localeCompare(
        a.model.training_finished_at ?? "",
      ),
    );
  const distinct = rows.filter(
    (r, i) =>
      rows.findIndex((x) => x.model.algorithm === r.model.algorithm) === i,
  );
  const chosen =
    distinct.find((x) => x.model.version === version)?.model ??
    distinct.find((x) => x.model.selected_on_validation)?.model ??
    distinct[0]?.model;
  return (
    <>
      <PageTitle
        title="Machine Learning Model Comparison"
        eyebrow="MEASURED PERFORMANCE, OPENLY SHARED"
        description="Compare real experiments. See what each model learned, and where it falls short."
      />
      <ResearchNotice />
      {reportMode && (
        <Notice>
          Published research report · New Delhi · PM2.5 and PM10 · +24 hours ·
          exported 10 December 2026. These are actual held-out experiment scores
          against modelled historical targets, not live inference or station
          validation.
        </Notice>
      )}
      <div className="filters mt">
        <div>
          <label htmlFor="model-target">Target pollutant</label>
          <select
            id="model-target"
            value={target}
            onChange={(e) => setTarget(e.target.value as Pollutant)}
          >
            {pollutants
              .filter(
                (p) => !reportMode || p.code === "pm25" || p.code === "pm10",
              )
              .map((p) => (
                <option key={p.code} value={p.code}>
                  {p.label}
                </option>
              ))}
          </select>
        </div>
        <div>
          <label htmlFor="model-horizon">Forecast lead</label>
          <select
            id="model-horizon"
            value={horizon}
            onChange={(e) => setHorizon(Number(e.target.value))}
          >
            {(reportMode ? [24] : [1, 6, 12, 24, 48, 72]).map((h) => (
              <option key={h} value={h}>
                +{h} hours
              </option>
            ))}
          </select>
        </div>
        {datasets.length > 0 && (
          <div>
            <label htmlFor="model-dataset">Comparable dataset</label>
            <select
              id="model-dataset"
              value={selectedDataset}
              onChange={(e) => setDataset(e.target.value)}
            >
              {datasets.map((d) => (
                <option key={d} value={d}>
                  {reportMode ? "New Delhi · historical research dataset" : d}
                </option>
              ))}
            </select>
          </div>
        )}
        {cohorts.length > 1 && (
          <div>
            <label htmlFor="model-cohort">
              Location / target kind / evaluation mode
            </label>
            <select
              id="model-cohort"
              value={chosenCohort}
              onChange={(e) => setCohort(e.target.value)}
            >
              {cohorts.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>
      {models.loading || models.error || metrics.loading || metrics.error ? (
        <Panel>
          <State
            loading={models.loading || metrics.loading}
            error={models.error ?? metrics.error}
            retry={() => {
              models.reload();
              metrics.reload();
            }}
          />
        </Panel>
      ) : !distinct.length ? (
        <Panel>
          <State
            title="No comparable experiments"
            description="No trained models are registered for the selected target and lead."
          />
        </Panel>
      ) : (
        <>
          <Panel
            title="Held-Out Test Set Evaluation"
            action={<Badge tone="cyan">Held-out test split</Badge>}
          >
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>ALGORITHM</th>
                    <th>MAE · {target === "co" ? "mg/m³" : "µg/m³"} ↓</th>
                    <th>RMSE · {target === "co" ? "mg/m³" : "µg/m³"} ↓</th>
                    <th>R² ↑</th>
                    <th>TEST SAMPLES</th>
                    <th>VALIDATION SELECTION</th>
                  </tr>
                </thead>
                <tbody>
                  {distinct.map(({ model, metrics: m }) => (
                    <tr
                      key={model.version}
                      className={
                        chosen?.version === model.version ? "row-selected" : ""
                      }
                    >
                      <td>
                        <button
                          className="text-button"
                          onClick={() => setVersion(model.version)}
                        >
                          <FlaskConical size={13} className="inline mr-2" />
                          {algorithms[model.algorithm] ?? model.algorithm}
                        </button>
                      </td>
                      {["mae", "rmse", "r2"].map((key) => (
                        <td
                          key={key}
                          title={m[key]?.undefined_reason ?? undefined}
                        >
                          {number(m[key]?.value, 3)}
                        </td>
                      ))}
                      <td>{m.mae?.n_samples ?? "—"}</td>
                      <td>
                        <Badge
                          tone={
                            model.selected_on_validation ? "green" : "neutral"
                          }
                        >
                          {model.selected_on_validation
                            ? "Selected on validation"
                            : "Candidate"}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="panel-body mt">
              <Notice>
                Same dataset, target, lead, location, evaluation mode and test
                split. Latest registered trial per algorithm. Negative R² and
                poor longer-lead results remain visible. Selection uses
                validation MAE, not these test scores. This comparison does not
                establish production readiness.
              </Notice>
            </div>
          </Panel>
          {chosen && (
            <>
              <div className="mt">
                <div className="model-results-grid">
                  <Backtest key={chosen.version} model={chosen} />
                  <Panel
                    title="RMSE Comparison"
                    eyebrow="LOWER IS BETTER · SAME TEST COHORT"
                  >
                    <EvidenceBars
                      unit={target === "co" ? "mg/m³" : "µg/m³"}
                      items={distinct.map((r) => ({
                        label:
                          algorithms[r.model.algorithm] ?? r.model.algorithm,
                        value: r.metrics.rmse?.value ?? null,
                      }))}
                    />
                    <div className="panel-body small muted">
                      Actual recorded held-out scores. Model selection uses
                      validation error, not test ranking.
                    </div>
                  </Panel>
                </div>
              </div>
              <div className="grid-equal mt">
                <Panel title="Experiment identity">
                  <div className="panel-body">
                    <div className="summary-row">
                      <span>Model version</span>
                      <strong
                        className="mono small"
                        style={{ overflowWrap: "anywhere", maxWidth: "65%" }}
                      >
                        {chosen.version}
                      </strong>
                    </div>
                    <div className="summary-row">
                      <span>Target kind</span>
                      <strong>
                        {chosen.training_target_kind?.replaceAll("_", " ") ??
                          "Not supplied"}
                      </strong>
                    </div>
                    <div className="summary-row">
                      <span>Evaluation mode</span>
                      <strong>
                        {chosen.evaluation_mode?.replaceAll("_", " ") ??
                          "Not supplied"}
                      </strong>
                    </div>
                    <div className="summary-row">
                      <span>Operational eligibility</span>
                      <Badge tone="amber">
                        {chosen.production_eligible
                          ? "Eligible · review required"
                          : "Not eligible"}
                      </Badge>
                    </div>
                  </div>
                </Panel>
                <article className="panel info-card">
                  <h3>Read the metrics in context.</h3>
                  <p>
                    MAE describes average absolute error. RMSE weighs large
                    errors more heavily. R² can be negative when predictions are
                    worse than a constant test-mean reference. Low test errors
                    against modelled targets do not establish accuracy against
                    real stations.
                  </p>
                  <div className="mt">
                    <Badge>Chronological splits · purged boundaries</Badge>
                  </div>
                </article>
              </div>
            </>
          )}
        </>
      )}
    </>
  );
}
