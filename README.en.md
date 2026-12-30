# BatteryForgeKit

A zero-dependency Python 3 battery calculation toolkit: mAh / Ah / Wh / joule and voltage conversion, series/parallel pack configuration (capacity, voltage, energy, internal resistance), C-rate <-> current conversion, runtime estimation, charge-time estimation (with efficiency and SOC window), self-discharge decay, state-of-health (SOH) estimation, voltage sag under load and resistive heating — plus a CLI.

[简体中文](README.md) · [繁體中文](README.zh-TW.md)

## Installation

No third-party dependencies; Python >= 3.9 is enough:

```bash
git clone <repo-url> batteryforgekit
cd batteryforgekit
pip install .          # optional: provides the `batteryforgekit` command
# or run it directly: python3 batteryforgekit.py --help
```

## CLI usage

```bash
# How many Wh is 5000mAh @ 3.7V?
python3 batteryforgekit.py convert --mah 5000 --voltage 3.7
# wh: 18.5

# A 4S2P pack (3.7V / 3000mAh cells, 25mΩ each)
python3 batteryforgekit.py pack --notation 4S2P --cell-voltage 3.7 --cell-mah 3000 --cell-mohm 25
# voltage_v: 14.8, capacity_mah: 6000.0, energy_wh: 88.8, internal_resistance_mohm: 50.0

# C-rate: discharge current of a 3000mAh cell at 2C
python3 batteryforgekit.py crate --mah 3000 --c-rate 2        # current_a: 6.0

# Runtime: 5000mAh feeding a 500mA load (80% usable, 90% efficiency)
python3 batteryforgekit.py runtime --mah 5000 --load-ma 500 --usable 0.8 --efficiency 0.9
# Or by power: python3 batteryforgekit.py runtime --wh 100 --load-w 25

# Charge time: 4000mAh at 2000mA (default 85% efficiency)
python3 batteryforgekit.py charge --mah 4000 --charger-ma 2000   # about 2h 21m

# Self-discharge: 2% per month over 6 months
python3 batteryforgekit.py self-discharge --mah 3000 --monthly-rate 2 --months 6

# State of health: 2400mAh measured vs 3000mAh rated
python3 batteryforgekit.py soh --measured-mah 2400 --rated-mah 3000

# Voltage sag: 4.2V open circuit, 10A load, 50mΩ internal resistance
python3 batteryforgekit.py sag --ocv 4.2 --current-a 10 --mohm 50

# Built-in chemistry presets (nominal voltage, self-discharge, ...)
python3 batteryforgekit.py chemistries
```

Every subcommand supports `--json` output.

## Python API example

```python
import batteryforgekit as bf

bf.mah_to_wh(5000, 3.7)                 # 18.5
bf.wh_to_mah(18.5, 3.7)                 # 5000.0
pack = bf.pack_config(4, 2, 3.7, 3000, cell_internal_resistance_mohm=25)
pack.voltage_v, pack.energy_wh          # (14.8, 88.8)
bf.parse_pack_notation("4S2P")          # (4, 2)
bf.c_rate_current_a(3000, 2)            # 6.0 A
bf.current_to_c_rate(3000, 6)           # 2.0 C
bf.runtime_hours(5000, 500, usable_fraction=0.8, efficiency=0.9)   # 7.2
bf.runtime_hours_from_power(100, 25)    # 4.0
bf.charge_time_hours(4000, 2000, efficiency=0.85, from_soc=0.2, to_soc=0.8)
bf.self_discharge_remaining(3000, 2.0, 6)   # remaining mAh after 6 months at 2%/month
bf.soh_percent(2400, 3000)              # 80.0
bf.soh_grade(80)                        # 'good'
bf.capacity_after_cycles(3000, 500, 0.05)   # 0.05% loss per cycle
bf.cycles_until_soh(0.05, 80)           # cycles until SOH drops to 80%
bf.voltage_under_load(4.2, 10, 50)      # 3.7
bf.heat_power_w(10, 50)                 # 5.0
bf.format_duration(2.5)                 # '2h 30m'
bf.CHEMISTRIES["lifepo4"]               # {'nominal_v': 3.2, ...}
```

## API overview

| Function | Description |
|---|---|
| `mah_to_wh(mah, v)` / `wh_to_mah(wh, v)` | Capacity <-> energy |
| `mah_to_ah` / `ah_to_mah` / `ah_to_wh` / `wh_to_ah` | Ah conversions |
| `wh_to_joules` / `joules_to_wh` / `voltage_from_energy(wh, mah)` | Joules; voltage from energy |
| `pack_config(s, p, cell_v, cell_mah, cell_mohm=0)` | Series/parallel pack (returns `Pack`) |
| `series_pack` / `parallel_pack` / `parse_pack_notation("4S2P")` | Pure series/parallel; notation parsing |
| `c_rate_current_a(mah, c)` / `current_to_c_rate(mah, a)` | C-rate <-> current |
| `runtime_hours(mah, load_ma, usable, efficiency)` | Runtime from current load |
| `runtime_hours_from_power(wh, load_w, ...)` | Runtime from power load |
| `charge_time_hours(mah, charger_ma, efficiency, from_soc, to_soc)` | Charge time (current) |
| `charge_time_hours_from_power(wh, charger_w, ...)` | Charge time (power) |
| `self_discharge_remaining(mah, pct_per_month, months)` | Capacity after self-discharge |
| `self_discharge_soc(pct_per_month, months, start_soc)` | SOC after self-discharge |
| `soh_percent(measured, rated)` / `soh_grade(soh)` | State of health and grade |
| `capacity_after_cycles(rated, cycles, loss_pct)` / `cycles_until_soh(loss_pct, target)` | Cycle-life decay |
| `voltage_under_load(ocv, a, mohm)` / `heat_power_w(a, mohm)` | Voltage sag and heating |
| `format_duration(hours)` | Duration formatting, e.g. `2h 30m` |

Invalid arguments (negatives, zero voltage, fractions outside 0-1, ...) raise `ValueError`.

## Notes and limitations

- Estimates use simplified constant-current/constant-power and exponential-decay models. Temperature, discharge curves (Peukert effect) and the CC/CV charge taper are not modelled; results are for order-of-magnitude estimation and comparing options, not a substitute for measurement.
- Self-discharge rates in the built-in chemistry presets (li-ion, lifepo4, lipo, nimh, lead-acid, alkaline) are typical values and vary with temperature and individual cells.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT, see [LICENSE](LICENSE).
