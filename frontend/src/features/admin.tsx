"use client";
import { PublicOperations } from "./public-workspace";
import { Database, RefreshCw, Shield } from "lucide-react";
import { useApp } from "@/components/providers";
import { api } from "@/lib/api";
import { time } from "@/lib/data";
import { useResource } from "@/lib/use-resource";
import { AdminActions } from "./admin-actions";
import {
  Badge,
  Notice,
  PageTitle,
  Panel,
  SectionLink,
  State,
} from "@/components/ui";
function ConnectedAdmin() {
  const { user, authReady, preferences } = useApp();
  const allowed = user?.role === "admin";
  const health = useResource(allowed ? "admin-ready" : null, api.health);
  const ingestion = useResource(
    allowed ? "admin-ingestion" : null,
    api.ingestion,
  );
  const training = useResource(allowed ? "admin-training" : null, api.training);
  const system = useResource(allowed ? "admin-system" : null, api.system);
  const audit = useResource(allowed ? "admin-audit" : null, api.audit);
  return (
    <>
      <PageTitle
        title="System Operations & Admin Console"
        eyebrow="ADMINISTRATION"
        description="Inspect actual system readiness, ingestion records and registered training activity."
        action={
          allowed ? (
            <button
              className="button secondary"
              onClick={() => {
                health.reload();
                ingestion.reload();
                training.reload();
                system.reload();
                audit.reload();
              }}
            >
              <RefreshCw size={14} />
              Refresh status
            </button>
          ) : undefined
        }
      />
      {!authReady ? (
        <Panel>
          <State loading />
        </Panel>
      ) : !allowed ? (
        <Panel>
          <div className="state">
            <Shield size={29} />
            <h3>Administrator access required</h3>
            <p>
              Sign in with an existing administrator account to inspect
              operational records. Hiding this view does not replace server-side
              authorization.
            </p>
            <div className="mt">
              <SectionLink href="/account">Go to your account</SectionLink>
            </div>
          </div>
        </Panel>
      ) : (
        <>
          <Panel title="Queue overview" className="mb">
            {system.loading || system.error ? (
              <State
                loading={system.loading}
                error={system.error}
                retry={system.reload}
              />
            ) : (
              <div className="panel-body">
                <div className="summary-row">
                  <span>Queued / running / dead-letter jobs</span>
                  <strong>
                    {system.result?.data.queued_jobs ?? "-"} /{" "}
                    {system.result?.data.running_jobs ?? "-"} /{" "}
                    {system.result?.data.failed_jobs ?? "-"}
                  </strong>
                </div>
                <p className="small muted">
                  Checked{" "}
                  {time(system.result?.data.checked_at, preferences?.timezone)}
                </p>
              </div>
            )}
          </Panel>
          <div className="grid-equal mb">
            <Panel
              title="Backend readiness"
              action={<Database size={17} className="green" />}
            >
              {health.loading || health.error ? (
                <State
                  loading={health.loading}
                  error={health.error}
                  retry={health.reload}
                />
              ) : (
                <div className="panel-body">
                  <div className="summary-row">
                    <span>API</span>
                    <Badge tone="green">
                      {health.result?.data.status ?? "Unknown"}
                    </Badge>
                  </div>
                  <div className="summary-row">
                    <span>PostgreSQL</span>
                    <strong>{health.result?.data.database ?? "Unknown"}</strong>
                  </div>
                  <p className="small muted mt">
                    Checked{" "}
                    {time(
                      health.result?.meta.generated_at,
                      preferences?.timezone,
                    )}
                    . No queue or resource metrics are inferred.
                  </p>
                </div>
              )}
            </Panel>
            <article className="panel info-card">
              <h3>Scientific gates remain enforced.</h3>
              <p>
                Research models cannot be promoted to operational status. Queue
                actions are explicit and authenticated. Role grants and
                automatic promotion are not exposed.
              </p>
              <div className="mt">
                <SectionLink href="/models">
                  Inspect the model registry
                </SectionLink>
              </div>
            </article>
          </div>
          <Panel
            title="Ingestion activity"
            action={<Badge>Actual stored runs</Badge>}
          >
            {ingestion.loading || ingestion.error ? (
              <State
                loading={ingestion.loading}
                error={ingestion.error}
                retry={ingestion.reload}
              />
            ) : ingestion.result?.data.length ? (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>STARTED</th>
                      <th>STATUS</th>
                      <th>ACCEPTED</th>
                      <th>REJECTED</th>
                      <th>ERROR CODE</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ingestion.result.data.map((r) => (
                      <tr key={r.id}>
                        <td>{time(r.started_at, preferences?.timezone)}</td>
                        <td>
                          <Badge>{r.status}</Badge>
                        </td>
                        <td>{r.accepted_count}</td>
                        <td>{r.rejected_count}</td>
                        <td>{r.error_code ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <State title="No ingestion records" />
            )}
          </Panel>
          <Panel
            className="mt"
            title="Training activity"
            action={<Badge>Latest 100 runs</Badge>}
          >
            {training.loading || training.error ? (
              <State
                loading={training.loading}
                error={training.error}
                retry={training.reload}
              />
            ) : training.result?.data.length ? (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>RUN ID</th>
                      <th>ALGORITHM</th>
                      <th>STATUS</th>
                    </tr>
                  </thead>
                  <tbody>
                    {training.result.data.map((r) => (
                      <tr key={r.id}>
                        <td className="mono small">{r.id}</td>
                        <td>
                          {r.algorithm?.replaceAll("_", " ") ?? "Not supplied"}
                        </td>
                        <td>
                          <Badge>{r.status}</Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <State title="No training records" />
            )}
          </Panel>
        </>
      )}
      {allowed && (
        <>
          <AdminActions
            runs={training.result?.data ?? []}
            updated={() => {
              system.reload();
              ingestion.reload();
              training.reload();
              audit.reload();
            }}
          />
          <Panel className="mt" title="Audit history">
            {audit.loading || audit.error ? (
              <State
                loading={audit.loading}
                error={audit.error}
                retry={audit.reload}
              />
            ) : audit.result?.data.length ? (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>TIME · {preferences?.timezone ?? "Asia/Kolkata"}</th>
                      <th>ACTION</th>
                      <th>RESOURCE</th>
                    </tr>
                  </thead>
                  <tbody>
                    {audit.result.data.map((row) => (
                      <tr key={row.id}>
                        <td>{time(row.occurred_at, preferences?.timezone)}</td>
                        <td>{row.action}</td>
                        <td>{row.resource_type}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <State title="No audit records" />
            )}
          </Panel>
        </>
      )}
      <div className="mt">
        <Notice>
          Admin API routes enforce role checks. Queue counts, audit records and
          job creation are connected. User management and role grants remain
          outside this frontend.
        </Notice>
      </div>
    </>
  );
}

export function Admin() {
  const { publicMode } = useApp();
  return publicMode ? <PublicOperations /> : <ConnectedAdmin />;
}
