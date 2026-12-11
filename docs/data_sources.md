> Live update, 11 December 2026: accounts, saved preferences and in-app alerts now use the hosted FastAPI service and dedicated Neon PostgreSQL database in the existing Vercel account. Prior browser-only/unhosted statements below are historical for those features. [Current deployment and limitations](live_backend.md).

# Data source register

Updated 2026-12-10. Open-Meteo AQ, weather, geocoding and historical weather were implemented and verified with real New Delhi requests, database storage and API reads. OpenAQ and CPCB are conditional adapters without configured live access in this workspace. See [integration operations](environment_integration.md) and [actual verification](verification/phase3_live.json). Terms and coverage still require review for each additional deployment/location.

| Source | Intended role | Data semantics and access gate |
|---|---|---|
| [Open-Meteo Air Quality](https://open-meteo.com/en/docs/air-quality-api) | External pollutant forecasts; optional modelled past values for a separately labelled experiment | CAMS atmospheric model/grid output, never a station reading. Select applicable global coverage for India; record returned grid and model metadata. Confirm requested variables, horizon and archived depth using real responses. |
| [Open-Meteo Weather](https://open-meteo.com/en/docs) | Temperature, humidity and wind forecasts; compatible historical weather via separately selected historical products | Weather model output/reanalysis is not ground-truth station weather. Preserve run/issue/availability time for forecasting evaluation. |
| [OpenAQ v3](https://docs.openaq.org/using-the-api/quick-start) | Candidate measured pollutant observations and history | Requires an API key. Discover actual Indian locations, sensors, units and temporal coverage; station existence and freshness must be verified. Preserve original provider/operator/license metadata. No assumption of nationwide complete coverage. |
| [CPCB National AQI](https://airquality.cpcb.gov.in/AQI_India/) | Authority for Indian AQI methodology; candidate official datasets | Only ingest through an explicitly permitted usable official interface or downloadable dataset. A public website does not establish an unrestricted ingestion API. No unofficial endpoint or scraping dependency is approved in Phase 1. |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | Map baselayer/geography | Not an air quality source. Show visible OSM attribution and comply with ODbL obligations for derived data. Tile service terms are separate from map data licensing. |
| [Open-Meteo geocoding](https://open-meteo.com/en/docs/geocoding-api) | City search and verified ID resolution | Implemented with GeoNames attribution and real New Delhi verification. Public Nominatim is not used. |

## Licensing and usage

Open-Meteo's air quality documentation requires attribution to Open-Meteo and the applicable CAMS data product. Capture exact product/license links in each adapter; do not treat one attribution string as sufficient for every upstream model. Review [Open-Meteo terms](https://open-meteo.com/en/terms) and [pricing/access tiers](https://open-meteo.com/en/pricing) before production or commercial use. Free access must not be assumed unlimited or appropriate to every deployment.

OpenAQ exposes upstream licensing metadata; record and honor source-specific restrictions and attribution as well as [OpenAQ terms](https://docs.openaq.org/about/terms). An API key does not transfer all upstream licensing rights. For CPCB/downloaded datasets, record the official download URL, publication date, license/permission, checksum, period, units and missing-value codes before approval. If rights or access are unresolved, disable that adapter and report it as unavailable.

[OSM tile policy](https://operations.osmfoundation.org/policies/tiles/) requires visible attribution and compliant caching and prohibits bulk tile prefetch. Use a configurable tile provider; the public tile service has no availability guarantee. [Public Nominatim](https://operations.osmfoundation.org/policies/nominatim/) is only an optional fallback with its application-wide 1 request/second ceiling, caching and identification; do not implement client-side autocomplete against that public endpoint. Prefer the selected geocoder or an appropriately hosted service.

## Adapter contract and normalization

Implemented adapters under `backend/app/services/providers/`: `air_quality_service.py`, `weather_service.py` (live and archive), `openaq_service.py`, `cpcb_service.py`, `geolocation_service.py`, plus shared HTTP/cache, normalization, types and registry modules. The `/sources` endpoint exposes configuration state, capabilities and latest ingestion failures. Providers are not silently substituted across semantic kinds.

Adapter steps: bounded request → retain payload reference/checksum → parse source timestamps → normalize units → validate physical/domain constraints → quarantine rejected fields → commit accepted revisions and run statistics transactionally. Keep upstream sensor ID, location, original value/unit, normalized value, source quality flags and retrieval time. Unknown units are rejected rather than guessed; gas ppm conversions require documented temperature/pressure assumptions and otherwise remain unavailable.

Request timeout initially 15 seconds, at most three attempts for retryable errors, exponential backoff with jitter and Retry-After support. Respect provider account quotas with configurable concurrency and schedules. Candidate polling is hourly for AQ/weather and aligned to sensor cadence for observations; actual schedules follow provider documentation and measured latency. Backfill is chunked, checkpointed and quota-aware. A unique source/series/period/revision key prevents duplicate observations; a hash detects repeat payloads.

## Freshness and fallback

Freshness is calculated from the valid observation period, not retrieval time. Initial policy: hourly data becomes stale after two expected reporting intervals, overridden by measured source cadence and documented configuration. Return the policy and age to clients. Detect clocks in the future and timezone ambiguity.

Fallback may select another verified observation source only with a visible changed source/station and spatial support. Modelled current conditions may be offered in a separate labelled view, never spliced into the station history. External forecasts and ML predictions retain separate tabs/series. If no usable source exists, return an explicit unavailable status with no synthetic readings.

## Phase 3 acceptance evidence

- Confirm provider authorization, terms and Indian geographic/temporal coverage.
- Retrieve one real payload, retain retrieval timestamp/checksum and validate units/schema.
- Confirm a real station's coordinates and metadata before placing a station marker.
- Exercise timeout, 429, malformed data, authentication failure and unavailable responses.
- Demonstrate idempotent re-ingestion, revisions and missing-value handling.
- Verify source labels in API/database, including modelled historical records.
- Establish historical dataset depth and target quality before enabling any ML experiment.

Real Open-Meteo retrieval, storage, cached deduplication, historical reanalysis and external forecast API reads are verified. CPCB ingestion permission/units, OpenAQ access and trained models are not claimed. The provider/worker tests use clearly synthetic fixtures only inside isolated test transactions.

## Phase 8 local demonstration

A separate freshly initialized native PostgreSQL 16 cluster was used to apply all migrations and retrieve New Delhi through real geocoding. Open-Meteo air-quality and weather ingestion both succeeded; API reads returned genuine modelled measurements with null AQI and honest no-model status. See [fresh-install evidence](verification/phase8_fresh_install.json). This does not establish Docker execution or observed-station coverage.

A fresh Compose database has no seeded locations/readings/models. Resolve a real Indian city and run its provider jobs; instructions are in [deployment](deployment.md). Configure authorized OpenAQ credentials or a verified CPCB interface/dataset/manifest to obtain station evidence. No key or unsupported dataset is bundled. Public Open-Meteo academic/non-commercial access, OpenAQ quotas/attribution and OSM tile policies still apply. Automated map tests block external tile traffic; no offline tile dump or bulk prefetch is supplied.

## Stitch/Vercel environmental access

The published frontend has a real, stateless Open-Meteo provider gateway and a 56-place verified GeoNames catalogue; worldwide remote search extends it. It does not serve invented observed-station readings or a hosted model registry. Device coordinates are coarsened before retrieval and not inserted into shared location tables. Actual deployed responses, cache/retrieval semantics and hosted-backend limitations are documented in the [Stitch deployment update](stitch_update.md).
