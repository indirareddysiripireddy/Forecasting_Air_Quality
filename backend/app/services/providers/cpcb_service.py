import csv
import io
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from app.services.providers.normalization import normalize
from app.services.providers.types import Batch, ProviderError, Sample, StationIdentity


class CPCBProvider:
    """Only official interfaces or explicitly verified official export manifests.

    OGD pollutant_avg is not assumed to be concentration: no ingestion without
    verified concentration semantics and per-pollutant units.
    """

    code = "cpcb"
    endpoint = "https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"

    def __init__(self, http, settings):
        self.http, self.settings = http, settings

    def manifest(self):
        if not self.settings.cpcb_manifest_path:
            raise ProviderError(
                "CPCB_METADATA_REQUIRED",
                "CPCB ingestion needs a verified official concentration/unit manifest",
            )
        try:
            manifest = json.loads(
                Path(self.settings.cpcb_manifest_path).read_text(encoding="utf-8")
            )
            if not isinstance(manifest, dict) or not isinstance(manifest.get("source_url"), str):
                raise ValueError()
            host = urlsplit(manifest["source_url"]).hostname or ""
            if not any(
                host == allowed or host.endswith("." + allowed)
                for allowed in ("cpcb.gov.in", "cpcb.nic.in", "data.gov.in")
            ):
                raise ValueError()
            if (
                manifest.get("value_semantics") != "concentration"
                or manifest.get("rights_verified") is not True
            ):
                raise ValueError()
            if not manifest.get("license_url") or not isinstance(manifest["units"], dict):
                raise ValueError()
            ZoneInfo(manifest["timezone"])
            return manifest
        except (OSError, ValueError, KeyError, TypeError):
            raise ProviderError(
                "CPCB_METADATA_UNVERIFIED",
                "CPCB source rights, units or concentration semantics are unverified",
            ) from None

    def fetch(self, location, *, start=None, end=None, **kwargs):
        manifest = self.manifest()
        fetched_at = datetime.now(UTC)
        cache_hit = False
        truncated = False
        if self.settings.cpcb_dataset_path:
            try:
                path = Path(self.settings.cpcb_dataset_path)
                if path.stat().st_size > 20_000_000:
                    raise ValueError()
                rows = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"))))
            except (OSError, ValueError, csv.Error):
                raise ProviderError(
                    "CPCB_DATASET_UNAVAILABLE", "Configured CPCB CSV could not be loaded"
                ) from None
            raw = {"manifest": manifest, "records": rows}
        else:
            key = self.settings.cpcb_api_key.get_secret_value()
            if not key:
                raise ProviderError(
                    "PROVIDER_NOT_CONFIGURED",
                    "CPCB OGD access requires an API key or an official CSV export",
                )
            if start or end:
                raise ProviderError(
                    "HISTORY_UNSUPPORTED",
                    "OGD live snapshots do not establish historical coverage; use verified official exports",
                )
            rows, responses = [], []
            for offset in range(0, 5000, 1000):
                result = self.http.get(
                    self.code,
                    self.endpoint,
                    {
                        "api-key": key,
                        "format": "json",
                        "filters[city]": location.name,
                        "limit": 1000,
                        "offset": offset,
                    },
                    validate=self.validate,
                )
                responses.append(result.body)
                fetched_at, cache_hit = result.retrieved_at, result.cache_hit
                rows.extend(result.body["records"])
                if len(result.body["records"]) < 1000:
                    break
                if offset == 4000:
                    truncated = True
            raw = {"manifest": manifest, "responses": responses}
        batch = self.parse(rows, raw, manifest, location, fetched_at, cache_hit, start, end)
        if truncated:
            batch.rejections.append({"reason": "PAGINATION_TRUNCATED", "limit": 5000})
        return batch

    @staticmethod
    def validate(body):
        if not isinstance(body, dict) or not isinstance(body.get("records"), list):
            raise ProviderError(
                "INVALID_RESPONSE", "Official CPCB interface returned an invalid record array"
            )

    def parse(
        self, rows, raw, manifest, location, fetched_at, cache_hit=False, start=None, end=None
    ):
        batch = Batch(
            provider=self.code,
            retrieved_at=fetched_at,
            raw_payload=raw,
            cache_hit=cache_hit,
            metadata={"official_manifest": manifest},
        )
        columns = manifest.get("columns", {})

        def field(row, name):
            return row[columns.get(name, name)]

        for index, row in enumerate(rows):
            try:
                if str(field(row, "city")).casefold() != location.name.casefold():
                    continue
                variable = str(field(row, "pollutant")).lower().replace(".", "")
                unit = manifest["units"][variable]
                stamp_string = str(field(row, "observed_at"))
                stamp = (
                    datetime.strptime(stamp_string, manifest["timestamp_format"])
                    if manifest.get("timestamp_format")
                    else datetime.fromisoformat(stamp_string.replace("Z", "+00:00"))
                )
                if stamp.tzinfo is None:
                    stamp = stamp.replace(tzinfo=ZoneInfo(manifest["timezone"]))
                stamp = stamp.astimezone(UTC)
                if stamp > fetched_at:
                    raise ProviderError(
                        "INVALID_TIMESTAMP", "A station observation cannot be in the future"
                    )
                if (start and stamp.date() < start) or (end and stamp.date() > end):
                    continue
                value, canonical, flags = normalize(variable, field(row, "value"), unit)
                station = StationIdentity(
                    external_id=str(field(row, "station_id")),
                    name=field(row, "station_name"),
                    latitude=field(row, "latitude"),
                    longitude=field(row, "longitude"),
                    operator="CPCB / official network",
                )
                if manifest.get("averaging_hours"):
                    first = stamp - timedelta(hours=float(manifest["averaging_hours"]))
                    last = stamp
                    semantics = "interval_average"
                else:
                    first, last, semantics = (
                        stamp,
                        stamp + timedelta(microseconds=1),
                        "provider_timestamp_unknown",
                    )
                    flags.append("averaging_period_not_supplied")
                batch.samples.append(
                    Sample(
                        variable=variable,
                        domain="air_quality",
                        kind="station_observation",
                        observed_at=stamp,
                        period_start=first,
                        period_end=last,
                        timestamp_semantics=semantics,
                        value=value,
                        unit=canonical,
                        raw_unit=unit,
                        latitude=station.latitude,
                        longitude=station.longitude,
                        station=station,
                        external_series_key=f"{station.external_id}:{variable}",
                        flags=flags,
                        metadata={"official_manifest": manifest},
                    )
                )
            except (KeyError, ValueError, TypeError, ValidationError, ProviderError) as exc:
                batch.rejections.append(
                    {"reason": getattr(exc, "code", "INVALID_CPCB_ROW"), "row": index}
                )
        return batch
