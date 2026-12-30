# BatteryForgeKit

零相依 Python 3 電池計算工具：mAh / Ah / Wh / 焦耳與電壓互轉、串並聯電池組（容量、電壓、能量、內阻）、放電倍率 C-rate 與電流互轉、續航時間估算、充電時間估算（含效率與 SOC 區間）、自放電衰減、健康度 SOH 估算、負載電壓跌落與發熱功率，並提供 CLI。

[简体中文](README.md) · [English](README.en.md)

## 安裝

無需第三方相依，Python ≥ 3.9 即可：

```bash
git clone <repo-url> batteryforgekit
cd batteryforgekit
pip install .          # 可選：安裝後可直接用 batteryforgekit 指令
# 或不安裝，直接執行：python3 batteryforgekit.py --help
```

## CLI 用法

```bash
# 5000mAh @3.7V 是多少 Wh
python3 batteryforgekit.py convert --mah 5000 --voltage 3.7
# wh: 18.5

# 4S2P 電池組（單節 3.7V / 3000mAh / 內阻 25mΩ）
python3 batteryforgekit.py pack --notation 4S2P --cell-voltage 3.7 --cell-mah 3000 --cell-mohm 25
# voltage_v: 14.8, capacity_mah: 6000.0, energy_wh: 88.8, internal_resistance_mohm: 50.0

# C-rate：3000mAh 電池 2C 放電電流
python3 batteryforgekit.py crate --mah 3000 --c-rate 2        # current_a: 6.0

# 續航：5000mAh 供 500mA 負載（可用容量 80%、效率 90%）
python3 batteryforgekit.py runtime --mah 5000 --load-ma 500 --usable 0.8 --efficiency 0.9
# 也可按功率：python3 batteryforgekit.py runtime --wh 100 --load-w 25

# 充電時間：4000mAh 用 2000mA 充電（預設效率 85%）
python3 batteryforgekit.py charge --mah 4000 --charger-ma 2000   # 約 2h 21m

# 自放電：每月 2%，存放 6 個月後剩餘
python3 batteryforgekit.py self-discharge --mah 3000 --monthly-rate 2 --months 6

# 健康度 SOH：實測 2400mAh / 額定 3000mAh
python3 batteryforgekit.py soh --measured-mah 2400 --rated-mah 3000

# 負載壓降：開路 4.2V、10A、內阻 50mΩ
python3 batteryforgekit.py sag --ocv 4.2 --current-a 10 --mohm 50

# 內建化學體系預設（標稱電壓、自放電率等）
python3 batteryforgekit.py chemistries
```

所有子指令都支援 `--json` 輸出。

## Python API 範例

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
bf.self_discharge_remaining(3000, 2.0, 6)   # 每月自放電 2%，6 個月後剩餘 mAh
bf.soh_percent(2400, 3000)              # 80.0
bf.soh_grade(80)                        # 'good'
bf.capacity_after_cycles(3000, 500, 0.05)   # 每循環衰減 0.05%
bf.cycles_until_soh(0.05, 80)           # 衰減到 80% SOH 的循環數
bf.voltage_under_load(4.2, 10, 50)      # 3.7
bf.heat_power_w(10, 50)                 # 5.0
bf.format_duration(2.5)                 # '2h 30m'
bf.CHEMISTRIES["lifepo4"]               # {'nominal_v': 3.2, ...}
```

## API 一覽

| 函式 | 說明 |
|---|---|
| `mah_to_wh(mah, v)` / `wh_to_mah(wh, v)` | 容量與能量互轉 |
| `mah_to_ah` / `ah_to_mah` / `ah_to_wh` / `wh_to_ah` | Ah 相關互轉 |
| `wh_to_joules` / `joules_to_wh` / `voltage_from_energy(wh, mah)` | 焦耳換算、由能量反推電壓 |
| `pack_config(s, p, cell_v, cell_mah, cell_mohm=0)` | 串並聯電池組（回傳 `Pack`） |
| `series_pack` / `parallel_pack` / `parse_pack_notation("4S2P")` | 純串/純並與記號解析 |
| `c_rate_current_a(mah, c)` / `current_to_c_rate(mah, a)` | C-rate 與電流互轉 |
| `runtime_hours(mah, load_ma, usable, efficiency)` | 按電流估算續航 |
| `runtime_hours_from_power(wh, load_w, ...)` | 按功率估算續航 |
| `charge_time_hours(mah, charger_ma, efficiency, from_soc, to_soc)` | 充電時間（電流版） |
| `charge_time_hours_from_power(wh, charger_w, ...)` | 充電時間（功率版） |
| `self_discharge_remaining(mah, pct_per_month, months)` | 自放電後剩餘容量 |
| `self_discharge_soc(pct_per_month, months, start_soc)` | 自放電後剩餘 SOC |
| `soh_percent(measured, rated)` / `soh_grade(soh)` | 健康度與評級 |
| `capacity_after_cycles(rated, cycles, loss_pct)` / `cycles_until_soh(loss_pct, target)` | 循環衰減估算 |
| `voltage_under_load(ocv, a, mohm)` / `heat_power_w(a, mohm)` | 壓降與發熱 |
| `format_duration(hours)` | 時長格式化，如 `2h 30m` |

參數不合法（負數、零電壓、比例超出 0–1 等）統一拋出 `ValueError`。

## 說明與局限

- 估算基於恆流/恆功率與指數衰減等簡化模型，未建模溫度、放電曲線（Peukert 效應）、充電 CC/CV 尾段電流遞減等真實因素，結果適合做量級估算與方案對比，不替代實測。
- 內建化學體系預設（li-ion、lifepo4、lipo、nimh、lead-acid、alkaline）的自放電率為典型值，實際隨溫度與個體差異變化較大。

## 測試

```bash
python3 -m unittest discover -s tests -v
```

## 授權

MIT，見 [LICENSE](LICENSE)。
