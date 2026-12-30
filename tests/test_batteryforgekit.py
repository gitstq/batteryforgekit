import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

import batteryforgekit as bf


class ConversionTests(unittest.TestCase):
    def test_mah_to_wh(self):
        self.assertAlmostEqual(bf.mah_to_wh(5000, 3.7), 18.5)

    def test_wh_to_mah_inverse(self):
        self.assertAlmostEqual(bf.wh_to_mah(18.5, 3.7), 5000)

    def test_mah_ah(self):
        self.assertAlmostEqual(bf.mah_to_ah(2500), 2.5)
        self.assertAlmostEqual(bf.ah_to_mah(2.5), 2500)

    def test_ah_wh(self):
        self.assertAlmostEqual(bf.ah_to_wh(2.5, 12), 30)
        self.assertAlmostEqual(bf.wh_to_ah(30, 12), 2.5)

    def test_joules(self):
        self.assertAlmostEqual(bf.wh_to_joules(1), 3600)
        self.assertAlmostEqual(bf.joules_to_wh(7200), 2)

    def test_voltage_from_energy(self):
        self.assertAlmostEqual(bf.voltage_from_energy(18.5, 5000), 3.7)

    def test_zero_capacity_allowed(self):
        self.assertEqual(bf.mah_to_wh(0, 3.7), 0)

    def test_negative_rejected(self):
        with self.assertRaises(ValueError):
            bf.mah_to_wh(-100, 3.7)

    def test_zero_voltage_rejected(self):
        with self.assertRaises(ValueError):
            bf.wh_to_mah(10, 0)


class PackTests(unittest.TestCase):
    def test_series_adds_voltage(self):
        pack = bf.series_pack(4, 3.2, 3000, 20)
        self.assertAlmostEqual(pack.voltage_v, 12.8)
        self.assertAlmostEqual(pack.capacity_mah, 3000)
        self.assertAlmostEqual(pack.internal_resistance_mohm, 80)

    def test_parallel_adds_capacity(self):
        pack = bf.parallel_pack(3, 3.7, 2500, 30)
        self.assertAlmostEqual(pack.voltage_v, 3.7)
        self.assertAlmostEqual(pack.capacity_mah, 7500)
        self.assertAlmostEqual(pack.internal_resistance_mohm, 10)

    def test_pack_config_energy(self):
        pack = bf.pack_config(4, 2, 3.7, 3000, 25)
        self.assertAlmostEqual(pack.voltage_v, 14.8)
        self.assertAlmostEqual(pack.capacity_mah, 6000)
        self.assertAlmostEqual(pack.energy_wh, 88.8)
        self.assertEqual(pack.cell_count, 8)
        self.assertAlmostEqual(pack.internal_resistance_mohm, 50)

    def test_parse_notation(self):
        self.assertEqual(bf.parse_pack_notation("4S2P"), (4, 2))
        self.assertEqual(bf.parse_pack_notation(" 6s "), (6, 1))
        self.assertEqual(bf.parse_pack_notation("1S3P"), (1, 3))

    def test_parse_notation_invalid(self):
        for bad in ("4P2S", "S2P", "0S1P", "", "4X2P"):
            with self.assertRaises(ValueError, msg=bad):
                bf.parse_pack_notation(bad)

    def test_pack_count_validation(self):
        with self.assertRaises(ValueError):
            bf.pack_config(0, 1, 3.7, 3000)
        with self.assertRaises(ValueError):
            bf.pack_config(2.5, 1, 3.7, 3000)


class CRateRuntimeChargeTests(unittest.TestCase):
    def test_c_rate_current(self):
        self.assertAlmostEqual(bf.c_rate_current_a(3000, 2), 6.0)
        self.assertAlmostEqual(bf.c_rate_current_a(3000, 0.5), 1.5)

    def test_current_to_c_rate(self):
        self.assertAlmostEqual(bf.current_to_c_rate(3000, 6), 2.0)

    def test_runtime_current(self):
        self.assertAlmostEqual(bf.runtime_hours(5000, 500), 10)

    def test_runtime_usable_and_efficiency(self):
        self.assertAlmostEqual(
            bf.runtime_hours(5000, 500, usable_fraction=0.8, efficiency=0.9), 7.2)

    def test_runtime_power(self):
        self.assertAlmostEqual(bf.runtime_hours_from_power(100, 25), 4)

    def test_runtime_fraction_validation(self):
        with self.assertRaises(ValueError):
            bf.runtime_hours(5000, 500, usable_fraction=1.5)
        with self.assertRaises(ValueError):
            bf.runtime_hours(5000, 500, efficiency=0)

    def test_charge_time(self):
        self.assertAlmostEqual(
            bf.charge_time_hours(4000, 2000, efficiency=1.0), 2.0)

    def test_charge_time_efficiency_and_soc(self):
        # Half the pack at 85% efficiency: 4000*0.5/(2000*0.85)
        self.assertAlmostEqual(
            bf.charge_time_hours(4000, 2000, 0.85, from_soc=0.2, to_soc=0.7),
            2000 / 1700)

    def test_charge_time_power(self):
        self.assertAlmostEqual(
            bf.charge_time_hours_from_power(50, 25, efficiency=1.0), 2.0)

    def test_charge_soc_order(self):
        with self.assertRaises(ValueError):
            bf.charge_time_hours(4000, 2000, from_soc=0.8, to_soc=0.5)


class DecaySohTests(unittest.TestCase):
    def test_self_discharge(self):
        self.assertAlmostEqual(
            bf.self_discharge_remaining(1000, 10, 2), 810)

    def test_self_discharge_zero_months(self):
        self.assertAlmostEqual(bf.self_discharge_remaining(1000, 5, 0), 1000)

    def test_self_discharge_soc(self):
        self.assertAlmostEqual(bf.self_discharge_soc(50, 1, start_soc=0.8), 0.4)

    def test_self_discharge_rate_validation(self):
        with self.assertRaises(ValueError):
            bf.self_discharge_remaining(1000, 100, 1)

    def test_soh_percent(self):
        self.assertAlmostEqual(bf.soh_percent(2400, 3000), 80)

    def test_soh_grades(self):
        self.assertEqual(bf.soh_grade(95), "excellent")
        self.assertEqual(bf.soh_grade(85), "good")
        self.assertEqual(bf.soh_grade(75), "fair")
        self.assertEqual(bf.soh_grade(65), "poor")
        self.assertEqual(bf.soh_grade(50), "replace")

    def test_capacity_after_cycles(self):
        self.assertAlmostEqual(bf.capacity_after_cycles(1000, 2, 10), 810)

    def test_cycles_until_soh(self):
        cycles = bf.cycles_until_soh(0.1, 80)
        self.assertAlmostEqual(bf.capacity_after_cycles(1000, cycles, 0.1), 800,
                               places=6)


class SagAndMiscTests(unittest.TestCase):
    def test_voltage_under_load(self):
        self.assertAlmostEqual(bf.voltage_under_load(4.2, 10, 50), 3.7)

    def test_heat_power(self):
        self.assertAlmostEqual(bf.heat_power_w(10, 50), 5.0)

    def test_format_duration(self):
        self.assertEqual(bf.format_duration(2.5), "2h 30m")
        self.assertEqual(bf.format_duration(2), "2h")
        self.assertEqual(bf.format_duration(0.75), "45m")
        self.assertEqual(bf.format_duration(0), "0m")

    def test_chemistries_presets(self):
        self.assertAlmostEqual(bf.CHEMISTRIES["lifepo4"]["nominal_v"], 3.2)
        self.assertIn("li-ion", bf.CHEMISTRIES)


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = bf.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_convert_json(self):
        code, out, _ = self.run_cli(
            ["convert", "--mah", "5000", "--voltage", "3.7", "--json"])
        self.assertEqual(code, 0)
        self.assertAlmostEqual(json.loads(out)["wh"], 18.5)

    def test_cli_pack_notation(self):
        code, out, _ = self.run_cli(
            ["pack", "--notation", "4S2P", "--cell-voltage", "3.7",
             "--cell-mah", "3000", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertAlmostEqual(data["voltage_v"], 14.8)
        self.assertEqual(data["cell_count"], 8)

    def test_cli_runtime_text(self):
        code, out, _ = self.run_cli(
            ["runtime", "--mah", "5000", "--load-ma", "500"])
        self.assertEqual(code, 0)
        self.assertIn("10h", out)

    def test_cli_soh(self):
        code, out, _ = self.run_cli(
            ["soh", "--measured-mah", "2400", "--rated-mah", "3000", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["grade"], "good")

    def test_cli_error_code(self):
        code, _, err = self.run_cli(
            ["convert", "--mah", "5000", "--wh", "10", "--voltage", "3.7"])
        self.assertEqual(code, 2)
        self.assertIn("error", err)


if __name__ == "__main__":
    unittest.main()
