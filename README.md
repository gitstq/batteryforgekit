# BatteryForgeKit

零依赖 Python 3 电池计算工具：mAh / Ah / Wh / 焦耳与电压互转、串并联电池组（容量、电压、能量、内阻）、放电倍率 C-rate 与电流互转、续航时间估算、充电时间估算（含效率与 SOC 区间）、自放电衰减、健康度 SOH 估算、负载电压跌落与发热功率，并提供 CLI。

[繁體中文](README.zh-TW.md) · [English](README.en.md)

## 安装

无需第三方依赖，Python ≥ 3.9 即可：

```bash
git clone <repo-url> batteryforgekit
cd batteryforgekit
pip install .          # 可选：安装后可直接用 batteryforgekit 命令
# 或不安装，直接运行：python3 batteryforgekit.py --help
```

## CLI 用法

```bash
# 5000mAh @3.7V 是多少 Wh
python3 batteryforgekit.py convert --mah 5000 --voltage 3.7
# wh: 18.5

# 4S2P 电池组（单节 3.7V / 3000mAh / 内阻 25mΩ）
python3 batteryforgekit.py pack --notation 4S2P --cell-voltage 3.7 --cell-mah 3000 --cell-mohm 25
# voltage_v: 14.8, capacity_mah: 6000.0, energy_wh: 88.8, internal_resistance_mohm: 50.0

# C-rate：3000mAh 电池 2C 放电电流
python3 batteryforgekit.py crate --mah 3000 --c-rate 2        # current_a: 6.0

# 续航：5000mAh 供 500mA 负载（可用容量 80%、效率 90%）
python3 batteryforgekit.py runtime --mah 5000 --load-ma 500 --usable 0.8 --efficiency 0.9
# 也可按功率：python3 batteryforgekit.py runtime --wh 100 --load-w 25

# 充电时间：4000mAh 用 2000mA 充电（默认效率 85%）
python3 batteryforgekit.py charge --mah 4000 --charger-ma 2000   # 约 2h 21m

# 自放电：每月 2%，存放 6 个月后剩余
python3 batteryforgekit.py self-discharge --mah 3000 --monthly-rate 2 --months 6

# 健康度 SOH：实测 2400mAh / 额定 3000mAh
python3 batteryforgekit.py soh --measured-mah 2400 --rated-mah 3000

# 负载压降：开路 4.2V、10A、内阻 50mΩ
python3 batteryforgekit.py sag --ocv 4.2 --current-a 10 --mohm 50

# 内置化学体系预设（标称电压、自放电率等）
python3 batteryforgekit.py chemistries
```

所有子命令都支持 `--json` 输出。

## Python API 示例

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
bf.self_discharge_remaining(3000, 2.0, 6)   # 每月自放电 2%，6 个月后剩余 mAh
bf.soh_percent(2400, 3000)              # 80.0
bf.soh_grade(80)                        # 'good'
bf.capacity_after_cycles(3000, 500, 0.05)   # 每循环衰减 0.05%
bf.cycles_until_soh(0.05, 80)           # 衰减到 80% SOH 的循环数
bf.voltage_under_load(4.2, 10, 50)      # 3.7
bf.heat_power_w(10, 50)                 # 5.0
bf.format_duration(2.5)                 # '2h 30m'
bf.CHEMISTRIES["lifepo4"]               # {'nominal_v': 3.2, ...}
```

## API 一览

| 函数 | 说明 |
|---|---|
| `mah_to_wh(mah, v)` / `wh_to_mah(wh, v)` | 容量与能量互转 |
| `mah_to_ah` / `ah_to_mah` / `ah_to_wh` / `wh_to_ah` | Ah 相关互转 |
| `wh_to_joules` / `joules_to_wh` / `voltage_from_energy(wh, mah)` | 焦耳换算、由能量反推电压 |
| `pack_config(s, p, cell_v, cell_mah, cell_mohm=0)` | 串并联电池组（返回 `Pack`） |
| `series_pack` / `parallel_pack` / `parse_pack_notation("4S2P")` | 纯串/纯并与记号解析 |
| `c_rate_current_a(mah, c)` / `current_to_c_rate(mah, a)` | C-rate 与电流互转 |
| `runtime_hours(mah, load_ma, usable, efficiency)` | 按电流估算续航 |
| `runtime_hours_from_power(wh, load_w, ...)` | 按功率估算续航 |
| `charge_time_hours(mah, charger_ma, efficiency, from_soc, to_soc)` | 充电时间（电流版） |
| `charge_time_hours_from_power(wh, charger_w, ...)` | 充电时间（功率版） |
| `self_discharge_remaining(mah, pct_per_month, months)` | 自放电后剩余容量 |
| `self_discharge_soc(pct_per_month, months, start_soc)` | 自放电后剩余 SOC |
| `soh_percent(measured, rated)` / `soh_grade(soh)` | 健康度与评级 |
| `capacity_after_cycles(rated, cycles, loss_pct)` / `cycles_until_soh(loss_pct, target)` | 循环衰减估算 |
| `voltage_under_load(ocv, a, mohm)` / `heat_power_w(a, mohm)` | 压降与发热 |
| `format_duration(hours)` | 时长格式化，如 `2h 30m` |

参数不合法（负数、零电压、比例超出 0–1 等）统一抛出 `ValueError`。

## 说明与局限

- 估算基于恒流/恒功率与指数衰减等简化模型，未建模温度、放电曲线（Peukert 效应）、充电 CC/CV 尾段电流递减等真实因素，结果适合做量级估算与方案对比，不替代实测。
- 内置化学体系预设（li-ion、lifepo4、lipo、nimh、lead-acid、alkaline）的自放电率为典型值，实际随温度与个体差异变化较大。

## 测试

```bash
python3 -m unittest discover -s tests -v
```

## 许可证

MIT，见 [LICENSE](LICENSE)。
