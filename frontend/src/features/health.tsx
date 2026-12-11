"use client";
import { Activity, Home, ShieldCheck, Users, Wind } from "lucide-react";
import { PageTitle, Scope } from "@/components/ui";
import { EnvironmentalBrief } from "./public-workspace";
export function Health() {
  return (
    <>
      <PageTitle
        title="Public Health Advisory System"
        eyebrow="HEALTH ADVISORY"
        description="Understand the limits of environmental readings before making personal health decisions."
      />
      <Scope source={false} />
      <EnvironmentalBrief health />
      <div className="health-guidance-grid mt">
        {[
          {
            icon: ShieldCheck,
            title: "General Recommendations",
            text: "Check official local air-quality and public-health bulletins. Grid estimates describe an area and do not establish your personal exposure or a verified CPCB category.",
          },
          {
            icon: Activity,
            title: "Outdoor Activity Guidance",
            text: "Compare forecast hours to understand the atmospheric outlook. This platform does not issue a safe-exercise window; follow current local advice when planning activities.",
          },
          {
            icon: Users,
            title: "Sensitive-Group Precautions",
            text: "Children, older adults and people with existing health conditions can be more vulnerable to air pollution. Individual advice should come from a qualified healthcare professional.",
          },
          {
            icon: Wind,
            title: "Mask Recommendations",
            text: "Respirator suitability, fit and limitations depend on the situation. Consult official guidance rather than assuming that a generic mask or an app reading guarantees protection.",
          },
          {
            icon: Home,
            title: "Indoor Ventilation",
            text: "Outdoor forecasts cannot measure indoor air. Consider local conditions and official indoor-air guidance; no automatic window-opening recommendation is derived from these estimates.",
          },
        ].map(({ icon: Icon, title, text }) => (
          <article className="panel info-card" key={title}>
            <span className="feature-icon">
              <Icon size={22} />
            </span>
            <h2>{title}</h2>
            <p>{text}</p>
            <a
              className="text-link"
              href="https://www.who.int/health-topics/air-pollution"
              target="_blank"
              rel="noreferrer"
            >
              WHO air-pollution information ↗
            </a>
          </article>
        ))}
      </div>
      <div className="grid-equal mt">
        <article className="panel info-card">
          <span className="feature-icon">
            <ShieldCheck size={22} />
          </span>
          <h3>Use official health guidance.</h3>
          <p>
            Consult official sources for current air-quality and public-health
            information. Local conditions and individual sensitivity matter;
            this research platform is informational.
          </p>
          <a
            className="text-link"
            href="https://cpcb.nic.in/"
            target="_blank"
            rel="noreferrer"
          >
            Central Pollution Control Board ↗
          </a>
        </article>
        <article className="panel info-card">
          <span className="feature-icon cyan-icon">
            <Wind size={22} />
          </span>
          <h3>Understand air pollution.</h3>
          <p>
            Read public-health background from the World Health Organization.
            General information does not replace an assessment from a qualified
            healthcare professional.
          </p>
          <a
            className="text-link"
            href="https://www.who.int/health-topics/air-pollution"
            target="_blank"
            rel="noreferrer"
          >
            WHO · Air pollution ↗
          </a>
        </article>
      </div>
    </>
  );
}
