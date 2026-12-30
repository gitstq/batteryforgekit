"""BatteryForgeKit — zero-dependency battery calculation toolkit.

Covers capacity/energy conversion (mAh, Ah, Wh, joules), series/parallel
pack configuration, C-rate, runtime and charge-time estimation,
self-discharge decay, state-of-health (SOH) estimation and voltage sag
under load.  Standard library only.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass

__version__ = "0.1.0"
__all__ = [
    "CHEMISTRIES", "Pack", "mah_to_ah", "ah_to_mah", "mah_to_wh", "wh_to_mah",
    "ah_to_wh", "wh_to_ah", "wh_to_joules", "joules_to_wh",
    "voltage_from_energy", "series_pack", "parallel_pack", "pack_config",
    "c_rate_current_a", "current_to_c_rate", "runtime_hours",
    "runtime_hours_from_power", "charge_time_hours",
    "charge_time_hours_from_power", "self_discharge_remaining",
    "self_discharge_soc", "soh_percent", "soh_grade",
    "capacity_after_cycles", "cycles_until_soh", "voltage_under_load",
    "heat_power_w", "format_duration", "parse_pack_notation",
]

# Typical nominal voltage (V/cell) and monthly self-discharge (%/month).
CHEMISTRIES = {
    "li-ion": {"nominal_v": 3.7, "max_v": 4.2, "min_v": 3.0, "self_discharge_pct_month": 2.0},
    "lifepo4": {"nominal_v": 3.2, "max_v": 3.65, "min_v": 2.5, "self_discharge_pct_month": 3.0},
    "lipo": {"nominal_v": 3.7, "max_v": 4.2, "min_v": 3.0, "self_discharge_pct_month": 5.0},
    "nimh": {"nominal_v": 1.2, "max_v": 1.45, "min_v": 1.0, "self_discharge_pct_month": 20.0},
    "lead-acid": {"nominal_v": 2.0, "max_v": 2.4, "min_v": 1.75, "self_discharge_pct_month": 5.0},
    "alkaline": {"nominal_v": 1.5, "max_v": 1.6, "min_v": 0.9, "self_discharge_pct_month": 0.25},
}


def _positive(name, value, allow_zero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    if value < 0 or (value == 0 and not allow_zero):
        raise ValueError(f"{name} must be {'non-negative' if allow_zero else 'positive'}")
    return float(value)


def _fraction(name, value):
    _positive(name, value, allow_zero=True)
    if value > 1:
        raise ValueError(f"{name} must be between 0 and 1")
    return float(value)


def _count(name, value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


# --- capacity / energy conversion -------------------------------------------
def mah_to_ah(mah):
    return _positive("mah", mah, allow_zero=True) / 1000.0


def ah_to_mah(ah):
    return _positive("ah", ah, allow_zero=True) * 1000.0


def mah_to_wh(mah, voltage):
    """Energy in watt-hours: Wh = mAh * V / 1000."""
    return _positive("mah", mah, allow_zero=True) * _positive("voltage", voltage) / 1000.0


def wh_to_mah(wh, voltage):
    return _positive("wh", wh, allow_zero=True) * 1000.0 / _positive("voltage", voltage)


def ah_to_wh(ah, voltage):
    return _positive("ah", ah, allow_zero=True) * _positive("voltage", voltage)


def wh_to_ah(wh, voltage):
    return _positive("wh", wh, allow_zero=True) / _positive("voltage", voltage)


def wh_to_joules(wh):
    return _positive("wh", wh, allow_zero=True) * 3600.0


def joules_to_wh(joules):
    return _positive("joules", joules, allow_zero=True) / 3600.0


def voltage_from_energy(wh, mah):
    """Recover nominal voltage from energy and charge capacity."""
    return _positive("wh", wh) * 1000.0 / _positive("mah", mah)


# --- series / parallel packs -------------------------------------------------
@dataclass(frozen=True)
class Pack:
    series: int
    parallel: int
    voltage_v: float
    capacity_mah: float
    energy_wh: float
    internal_resistance_mohm: float
    cell_count: int

    def to_dict(self):
        return asdict(self)


def pack_config(series, parallel, cell_voltage_v, cell_capacity_mah,
                cell_internal_resistance_mohm=0.0):
    """Combine identical cells: series adds voltage, parallel adds capacity.

    Internal resistance: series strings add, parallel strings divide.
    """
    s, p = _count("series", series), _count("parallel", parallel)
    v = _positive("cell_voltage_v", cell_voltage_v)
    cap = _positive("cell_capacity_mah", cell_capacity_mah)
    r = _positive("cell_internal_resistance_mohm",
                  cell_internal_resistance_mohm, allow_zero=True)
    voltage, capacity = v * s, cap * p
    return Pack(s, p, voltage, capacity, mah_to_wh(capacity, voltage),
                r * s / p, s * p)


def series_pack(count, cell_voltage_v, cell_capacity_mah,
                cell_internal_resistance_mohm=0.0):
    return pack_config(count, 1, cell_voltage_v, cell_capacity_mah,
                       cell_internal_resistance_mohm)


def parallel_pack(count, cell_voltage_v, cell_capacity_mah,
                  cell_internal_resistance_mohm=0.0):
    return pack_config(1, count, cell_voltage_v, cell_capacity_mah,
                       cell_internal_resistance_mohm)


def parse_pack_notation(text):
    """Parse notations like ``4S2P`` into ``(series, parallel)``."""
    if not isinstance(text, str):
        raise ValueError("pack notation must be a string like '4S2P'")
    t = text.strip().upper().replace(" ", "")
    if "S" not in t:
        raise ValueError("pack notation must contain 'S', e.g. '4S2P'")
    s_part, _, rest = t.partition("S")
    p_part = rest[:-1] if rest.endswith("P") else rest
    if rest and not rest.endswith("P"):
        raise ValueError("pack notation must look like '4S2P'")
    try:
        series = int(s_part)
        parallel = int(p_part) if p_part else 1
    except ValueError:
        raise ValueError("pack notation must look like '4S2P'") from None
    return _count("series", series), _count("parallel", parallel)


# --- C-rate, runtime, charging ----------------------------------------------
def c_rate_current_a(capacity_mah, c_rate):
    """Current (A) corresponding to a C-rate for a given capacity."""
    return _positive("capacity_mah", capacity_mah) / 1000.0 * _positive("c_rate", c_rate)


def current_to_c_rate(capacity_mah, current_a):
    return _positive("current_a", current_a) / (_positive("capacity_mah", capacity_mah) / 1000.0)


def runtime_hours(capacity_mah, load_current_ma, usable_fraction=1.0,
                  efficiency=1.0):
    """Hours a battery can supply a constant current load."""
    cap = _positive("capacity_mah", capacity_mah)
    load = _positive("load_current_ma", load_current_ma)
    usable = _fraction("usable_fraction", usable_fraction)
    eff = _fraction("efficiency", efficiency)
    if usable == 0 or eff == 0:
        raise ValueError("usable_fraction and efficiency must be > 0")
    return cap * usable * eff / load


def runtime_hours_from_power(energy_wh, load_power_w, usable_fraction=1.0,
                             efficiency=1.0):
    wh = _positive("energy_wh", energy_wh)
    watts = _positive("load_power_w", load_power_w)
    usable = _fraction("usable_fraction", usable_fraction)
    eff = _fraction("efficiency", efficiency)
    if usable == 0 or eff == 0:
        raise ValueError("usable_fraction and efficiency must be > 0")
    return wh * usable * eff / watts


def charge_time_hours(capacity_mah, charger_current_ma, efficiency=0.85,
                      from_soc=0.0, to_soc=1.0):
    """Hours to charge between two states of charge at constant current."""
    cap = _positive("capacity_mah", capacity_mah)
    charger = _positive("charger_current_ma", charger_current_ma)
    eff = _fraction("efficiency", efficiency)
    start, end = _fraction("from_soc", from_soc), _fraction("to_soc", to_soc)
    if eff == 0:
        raise ValueError("efficiency must be > 0")
    if end <= start:
        raise ValueError("to_soc must be greater than from_soc")
    return cap * (end - start) / (charger * eff)


def charge_time_hours_from_power(energy_wh, charger_power_w, efficiency=0.85,
                                 from_soc=0.0, to_soc=1.0):
    wh = _positive("energy_wh", energy_wh)
    watts = _positive("charger_power_w", charger_power_w)
    eff = _fraction("efficiency", efficiency)
    start, end = _fraction("from_soc", from_soc), _fraction("to_soc", to_soc)
    if eff == 0:
        raise ValueError("efficiency must be > 0")
    if end <= start:
        raise ValueError("to_soc must be greater than from_soc")
    return wh * (end - start) / (watts * eff)


# --- self-discharge ----------------------------------------------------------
def self_discharge_remaining(capacity_mah, monthly_rate_percent, months):
    """Remaining capacity after exponential self-discharge decay."""
    cap = _positive("capacity_mah", capacity_mah, allow_zero=True)
    rate = _positive("monthly_rate_percent", monthly_rate_percent, allow_zero=True)
    if rate >= 100:
        raise ValueError("monthly_rate_percent must be < 100")
    span = _positive("months", months, allow_zero=True)
    return cap * (1.0 - rate / 100.0) ** span


def self_discharge_soc(monthly_rate_percent, months, start_soc=1.0):
    start = _fraction("start_soc", start_soc)
    return self_discharge_remaining(start * 100.0, monthly_rate_percent, months) / 100.0


# --- state of health ---------------------------------------------------------
def soh_percent(measured_capacity_mah, rated_capacity_mah):
    """State of health: measured vs. rated capacity, in percent."""
    return (_positive("measured_capacity_mah", measured_capacity_mah, allow_zero=True)
            / _positive("rated_capacity_mah", rated_capacity_mah) * 100.0)


def soh_grade(soh):
    """Coarse grade for a SOH percentage."""
    value = _positive("soh", soh, allow_zero=True)
    if value >= 90:
        return "excellent"
    if value >= 80:
        return "good"
    if value >= 70:
        return "fair"
    if value >= 60:
        return "poor"
    return "replace"


def capacity_after_cycles(rated_capacity_mah, cycles, loss_percent_per_cycle):
    """Capacity after N cycles with a fixed fractional loss per cycle."""
    cap = _positive("rated_capacity_mah", rated_capacity_mah)
    n = _positive("cycles", cycles, allow_zero=True)
    loss = _positive("loss_percent_per_cycle", loss_percent_per_cycle, allow_zero=True)
    if loss >= 100:
        raise ValueError("loss_percent_per_cycle must be < 100")
    return cap * (1.0 - loss / 100.0) ** n


def cycles_until_soh(loss_percent_per_cycle, target_soh_percent=80.0):
    """Cycles until SOH drops to the target, given per-cycle loss."""
    loss = _positive("loss_percent_per_cycle", loss_percent_per_cycle)
    target = _positive("target_soh_percent", target_soh_percent)
    if loss >= 100 or target >= 100:
        raise ValueError("loss and target SOH must be < 100")
    return math.log(target / 100.0) / math.log(1.0 - loss / 100.0)


# --- voltage sag / heat ------------------------------------------------------
def voltage_under_load(open_circuit_v, current_a, internal_resistance_mohm):
    """Terminal voltage after ohmic sag: V = OCV - I * R."""
    ocv = _positive("open_circuit_v", open_circuit_v)
    current = _positive("current_a", current_a, allow_zero=True)
    r = _positive("internal_resistance_mohm", internal_resistance_mohm, allow_zero=True)
    return ocv - current * r / 1000.0


def heat_power_w(current_a, internal_resistance_mohm):
    """Resistive heating power: P = I^2 * R."""
    current = _positive("current_a", current_a, allow_zero=True)
    r = _positive("internal_resistance_mohm", internal_resistance_mohm, allow_zero=True)
    return current ** 2 * r / 1000.0


def format_duration(hours):
    """Format a duration in hours as e.g. ``2h 30m`` or ``45m``."""
    total_minutes = round(_positive("hours", hours, allow_zero=True) * 60)
    h, m = divmod(total_minutes, 60)
    if h and m:
        return f"{h}h {m}m"
    if h:
        return f"{h}h"
    return f"{m}m"


# --- CLI ---------------------------------------------------------------------
def _emit(data, as_json):
    if as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        for key, value in data.items():
            print(f"{key}: {value}")


def build_parser():
    p = argparse.ArgumentParser(prog="batteryforgekit",
                                description="Battery calculation toolkit")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("--json", action="store_true", help="output JSON")
        return sp

    sp = add("convert", "mAh/Wh/voltage conversion")
    sp.add_argument("--mah", type=float)
    sp.add_argument("--wh", type=float)
    sp.add_argument("--voltage", type=float, required=True)

    sp = add("pack", "series/parallel pack configuration")
    sp.add_argument("--notation", help="e.g. 4S2P")
    sp.add_argument("--series", type=int, default=1)
    sp.add_argument("--parallel", type=int, default=1)
    sp.add_argument("--cell-voltage", type=float, required=True)
    sp.add_argument("--cell-mah", type=float, required=True)
    sp.add_argument("--cell-mohm", type=float, default=0.0)

    sp = add("crate", "C-rate <-> current")
    sp.add_argument("--mah", type=float, required=True)
    sp.add_argument("--c-rate", type=float)
    sp.add_argument("--current-a", type=float)

    sp = add("runtime", "runtime estimation")
    sp.add_argument("--mah", type=float)
    sp.add_argument("--wh", type=float)
    sp.add_argument("--load-ma", type=float)
    sp.add_argument("--load-w", type=float)
    sp.add_argument("--usable", type=float, default=1.0)
    sp.add_argument("--efficiency", type=float, default=1.0)

    sp = add("charge", "charge-time estimation")
    sp.add_argument("--mah", type=float, required=True)
    sp.add_argument("--charger-ma", type=float, required=True)
    sp.add_argument("--efficiency", type=float, default=0.85)
    sp.add_argument("--from-soc", type=float, default=0.0)
    sp.add_argument("--to-soc", type=float, default=1.0)

    sp = add("self-discharge", "self-discharge decay")
    sp.add_argument("--mah", type=float, required=True)
    sp.add_argument("--monthly-rate", type=float, required=True,
                    help="percent per month")
    sp.add_argument("--months", type=float, required=True)

    sp = add("soh", "state of health")
    sp.add_argument("--measured-mah", type=float, required=True)
    sp.add_argument("--rated-mah", type=float, required=True)

    sp = add("sag", "voltage sag under load")
    sp.add_argument("--ocv", type=float, required=True)
    sp.add_argument("--current-a", type=float, required=True)
    sp.add_argument("--mohm", type=float, required=True)

    add("chemistries", "list built-in chemistry presets")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "convert":
            if (args.mah is None) == (args.wh is None):
                raise ValueError("give exactly one of --mah / --wh")
            if args.mah is not None:
                data = {"mah": args.mah, "voltage_v": args.voltage,
                        "wh": round(mah_to_wh(args.mah, args.voltage), 6),
                        "ah": round(mah_to_ah(args.mah), 6)}
            else:
                data = {"wh": args.wh, "voltage_v": args.voltage,
                        "mah": round(wh_to_mah(args.wh, args.voltage), 6),
                        "joules": round(wh_to_joules(args.wh), 6)}
        elif args.command == "pack":
            series, parallel = (parse_pack_notation(args.notation)
                                if args.notation else (args.series, args.parallel))
            data = pack_config(series, parallel, args.cell_voltage,
                               args.cell_mah, args.cell_mohm).to_dict()
        elif args.command == "crate":
            if (args.c_rate is None) == (args.current_a is None):
                raise ValueError("give exactly one of --c-rate / --current-a")
            if args.c_rate is not None:
                data = {"mah": args.mah, "c_rate": args.c_rate,
                        "current_a": round(c_rate_current_a(args.mah, args.c_rate), 6)}
            else:
                data = {"mah": args.mah, "current_a": args.current_a,
                        "c_rate": round(current_to_c_rate(args.mah, args.current_a), 6)}
        elif args.command == "runtime":
            if args.mah is not None and args.load_ma is not None:
                hours = runtime_hours(args.mah, args.load_ma, args.usable,
                                      args.efficiency)
            elif args.wh is not None and args.load_w is not None:
                hours = runtime_hours_from_power(args.wh, args.load_w,
                                                 args.usable, args.efficiency)
            else:
                raise ValueError("give --mah with --load-ma, or --wh with --load-w")
            data = {"runtime_hours": round(hours, 6),
                    "runtime": format_duration(hours)}
        elif args.command == "charge":
            hours = charge_time_hours(args.mah, args.charger_ma, args.efficiency,
                                      args.from_soc, args.to_soc)
            data = {"charge_hours": round(hours, 6),
                    "charge_time": format_duration(hours)}
        elif args.command == "self-discharge":
            remaining = self_discharge_remaining(args.mah, args.monthly_rate,
                                                 args.months)
            data = {"initial_mah": args.mah, "months": args.months,
                    "remaining_mah": round(remaining, 6),
                    "remaining_percent": round(remaining / args.mah * 100, 6)
                    if args.mah else 0.0}
        elif args.command == "soh":
            soh = soh_percent(args.measured_mah, args.rated_mah)
            data = {"soh_percent": round(soh, 6), "grade": soh_grade(soh)}
        elif args.command == "sag":
            data = {"voltage_under_load_v": round(
                        voltage_under_load(args.ocv, args.current_a, args.mohm), 6),
                    "heat_power_w": round(heat_power_w(args.current_a, args.mohm), 6)}
        elif args.command == "chemistries":
            data = CHEMISTRIES
        else:  # pragma: no cover - argparse enforces choices
            raise ValueError(f"unknown command {args.command}")
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    _emit(data, args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
