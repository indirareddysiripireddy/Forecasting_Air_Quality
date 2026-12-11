import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import select

from app.ml.policy import FEATURE_SCHEMA, MLUnavailable
from app.models import (
    AirQualityObservation,
    DatasetVersion,
    DataSource,
    Location,
    Series,
    WeatherObservation,
)
from app.services.quality import rejected_flags


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def ensure_under(path, root):
    path, root = Path(path).resolve(), Path(root).resolve()
    if not path.is_relative_to(root):
        raise MLUnavailable(
            "ARTIFACT_PATH_REJECTED", "Artifact path is outside the configured root"
        )
    return path


def source_rows(
    session, location_id, source_code, kind, domain, *, start=None, end=None, as_of=None
):
    model = AirQualityObservation if domain == "air_quality" else WeatherObservation
    now = as_of or datetime.now(UTC)
    stmt = (
        select(model, Series, DataSource)
        .join(Series, Series.id == model.series_id)
        .join(DataSource, DataSource.id == Series.source_id)
        .where(
            Series.location_id == location_id,
            Series.data_kind == kind,
            DataSource.code == source_code,
            model.retrieved_at <= now,
            model.period_end <= now,
        )
    )
    if start:
        stmt = stmt.where(model.period_start >= start)
    if end:
        stmt = stmt.where(model.period_start < end)
    result = []
    for record, series, source in session.execute(stmt):
        result.append(
            {
                "id": str(record.id),
                "series_id": str(series.id),
                "variable": series.variable_code,
                "valid_at": (record.observed_at or record.period_end).isoformat(),
                "available_at": record.retrieved_at.isoformat(),
                "value": record.value,
                "unit": series.canonical_unit,
                "revision": record.revision,
                "kind": series.data_kind,
                "domain": domain,
                "source_id": str(source.id),
                "source_code": source.code,
                "source_url": source.source_url,
                "attribution": source.attribution,
                "license_url": source.license_url,
                "latitude": record.latitude
                if record.latitude is not None
                else (series.grid_metadata or {}).get("latitude"),
                "longitude": record.longitude
                if record.longitude is not None
                else (series.grid_metadata or {}).get("longitude"),
                "station_id": str(series.station_id) if series.station_id else None,
                "timestamp_semantics": record.timestamp_semantics or "unknown",
                "quality_flags": json.dumps(record.quality_flags),
                "payload_id": str(record.payload_id),
            }
        )
    return result


def clean_records(records):
    """Keep raw lineage separately; never fabricate targets or delete legitimate spikes."""
    if not records:
        raise MLUnavailable(
            "INSUFFICIENT_TRAINING_DATA", "No matching historical records are stored"
        )
    data = pd.DataFrame(records).copy()
    data["station_id"] = data["station_id"].map(
        lambda value: value if pd.notna(value) and value != "" else None
    )
    for column in ("valid_at", "available_at"):
        data[column] = pd.to_datetime(data[column], utc=True, errors="coerce")
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    bad_time = data["valid_at"].isna() | data["available_at"].isna()
    excluded_time = int(bad_time.sum())
    data = data.loc[~bad_time].copy()
    if data.empty:
        raise MLUnavailable("INSUFFICIENT_TRAINING_DATA", "No valid time-stamped history exists")
    invalid = ~np.isfinite(data["value"].to_numpy(dtype=float))
    invalid |= (data["variable"] != "temperature") & (data["value"] < 0)
    invalid |= (data["variable"] == "humidity") & (data["value"] > 100)
    flagged = pd.Series(
        [
            bool(
                rejected_flags(
                    json.loads(raw) if isinstance(raw, str) else raw,
                    kind,
                    allow_unknown_period=True,
                )
            )
            for raw, kind in zip(data.quality_flags, data.kind, strict=True)
        ],
        index=data.index,
    )
    data.loc[invalid | flagged, "value"] = np.nan
    # Fail rather than silently merge stations, grids, sources or different units.
    for variable, group in data.groupby("variable"):
        if group["series_id"].nunique() != 1 or group["unit"].nunique() != 1:
            raise MLUnavailable(
                "AMBIGUOUS_SERIES",
                "Select one stable source/station/grid series per variable",
                {"variable": variable},
            )
        if group["latitude"].dropna().nunique() > 1 or group["longitude"].dropna().nunique() > 1:
            raise MLUnavailable(
                "SPATIAL_SUPPORT_CHANGED",
                "A dataset cannot silently combine moved stations or grids",
                {"variable": variable},
            )
        if group["timestamp_semantics"].nunique() > 1:
            raise MLUnavailable(
                "AVERAGING_SEMANTICS_CHANGED",
                "Target averaging semantics changed within a series",
                {"variable": variable},
            )
    before = len(data)
    data = data.sort_values(["valid_at", "variable", "revision", "available_at"]).drop_duplicates(
        ["variable", "valid_at"], keep="last"
    )
    # Do not round non-hourly measurements into invented hourly means.
    off_grid = data["valid_at"] != data["valid_at"].dt.floor("h")
    off_grid_count = int(off_grid.sum())
    data = data.loc[~off_grid].copy()
    if data.empty:
        raise MLUnavailable("HOURLY_AGGREGATION_REQUIRED", "No verified hourly time axis exists")
    index = pd.date_range(data.valid_at.min(), data.valid_at.max(), freq="h", tz="UTC")
    values = data.pivot(index="valid_at", columns="variable", values="value").reindex(index)
    available = data.pivot(index="valid_at", columns="variable", values="available_at").reindex(
        index
    )
    lineage = {
        variable: {
            "series_id": str(group.iloc[-1].series_id),
            "source_code": str(group.iloc[-1].source_code),
            "kind": str(group.iloc[-1].kind),
            "unit": str(group.iloc[-1].unit),
            "timestamp_semantics": str(group.iloc[-1].timestamp_semantics),
            "station_id": group.iloc[-1].station_id,
            "latitude": group.iloc[-1].latitude,
            "longitude": group.iloc[-1].longitude,
        }
        for variable, group in data.groupby("variable")
    }
    summary = {
        "input_rows": len(records),
        "invalid_timestamps": excluded_time,
        "invalid_or_missing_values": int(invalid.sum()),
        "provider_flagged_values": int(flagged.sum()),
        "duplicate_revisions_removed": before - len(data) - off_grid_count,
        "non_hourly_rows_excluded": off_grid_count,
        "hourly_rows": len(index),
        "coverage": {str(c): float(values[c].notna().mean()) for c in values},
        "lineage": lineage,
    }
    return values, available, summary


def export_dataset(
    session,
    settings,
    location_id,
    *,
    air_source="open_meteo_air_quality",
    kind="modelled_estimate",
    weather_source="open_meteo_weather",
    start=None,
    end=None,
):
    location = session.get(Location, location_id)
    if not location:
        raise MLUnavailable("LOCATION_NOT_FOUND", "Dataset location does not exist")
    rows = source_rows(session, location_id, air_source, kind, "air_quality", start=start, end=end)
    rows += source_rows(
        session, location_id, weather_source, "modelled_estimate", "weather", start=start, end=end
    )
    air = [r for r in rows if r["domain"] == "air_quality"]
    if not air:
        raise MLUnavailable("INSUFFICIENT_TRAINING_DATA", "No matching pollutant history exists")
    values, available, quality = clean_records(rows)
    # Frame identity includes provenance, not just numerical values.
    frame = pd.DataFrame(rows).sort_values(["variable", "valid_at", "revision", "id"])
    csv = frame.to_csv(index=False, lineterminator="\n", na_rep="")
    checksum = hashlib.sha256(csv.encode()).hexdigest()
    existing = session.scalar(select(DatasetVersion).where(DatasetVersion.checksum == checksum))
    if existing:
        return existing
    root = Path(settings.ml_dataset_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    directory = root / checksum
    directory.mkdir(exist_ok=True)
    path = directory / "records.csv"
    path.write_text(csv, encoding="utf-8", newline="")
    provenance = {
        "location_id": str(location_id),
        "location_name": location.name,
        "timezone": location.timezone,
        "air_source": air_source,
        "weather_source": weather_source,
        "target_kind": kind,
        "historical_availability_verified": False,
        "quality": quality,
        "csv_sha256": checksum,
        "collected_at": datetime.now(UTC).isoformat(),
        "scientific_limitations": [
            "Collection timestamps do not prove historical publication availability.",
            "Modelled targets are not measured station ground truth.",
        ],
    }
    manifest = {
        "feature_schema_version": FEATURE_SCHEMA,
        "records_file": "records.csv",
        **provenance,
    }
    (directory / "manifest.json").write_text(
        json.dumps(manifest, indent=2, default=str, allow_nan=False), encoding="utf-8"
    )
    dataset = DatasetVersion(
        name=f"{location.name} {kind} historical snapshot",
        manifest_uri=str(directory / "manifest.json"),
        checksum=checksum,
        provenance=provenance,
        period_start=values.index.min().to_pydatetime(),
        period_end=(values.index.max() + pd.Timedelta(1, unit="h")).to_pydatetime(),
        row_count=len(frame),
        feature_schema_version=FEATURE_SCHEMA,
    )
    session.add(dataset)
    session.commit()
    return dataset


def load_dataset(dataset, settings):
    manifest_path = ensure_under(dataset.manifest_uri, settings.ml_dataset_root)
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if any(
            manifest.get(key) != dataset.provenance.get(key)
            for key in (
                "location_id",
                "timezone",
                "air_source",
                "weather_source",
                "target_kind",
                "csv_sha256",
            )
        ):
            raise MLUnavailable(
                "DATASET_PROVENANCE_MISMATCH",
                "Dataset manifest differs from its immutable database provenance",
            )
        path = ensure_under(
            manifest_path.parent / manifest["records_file"], settings.ml_dataset_root
        )
        if sha256(path) != dataset.checksum or manifest["csv_sha256"] != dataset.checksum:
            raise MLUnavailable("DATASET_CHECKSUM_MISMATCH", "Dataset snapshot was modified")
        # Keep identifiers and units exactly as exported; numerical cleaning is explicit.
        frame = pd.read_csv(path, keep_default_na=False)
        return clean_records(frame.to_dict("records")), manifest
    except (OSError, ValueError, KeyError) as exc:
        if isinstance(exc, MLUnavailable):
            raise
        raise MLUnavailable("DATASET_UNAVAILABLE", "Dataset snapshot could not be read") from None
