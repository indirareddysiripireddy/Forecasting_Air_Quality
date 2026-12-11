"""Semantic labels are not invalid data; unknown/provider failure flags are withheld."""


def rejected_flags(flags, kind, *, allow_unknown_period=False):
    allowed = {"unit_converted"}
    if kind == "modelled_estimate":
        allowed |= {"model_output", "provider_hourly_sample_not_aqi_average"}
    if allow_unknown_period:
        allowed.add("averaging_period_not_supplied")
    return set(flags) - allowed
