"""Çalıştırma (proje kökünden): python -m unittest snmp.test_snmp"""

import unittest

from snmp import collector, simulator
from snmp.collector import IF_LOOPBACK, STORAGE_RAM, cpu_percent, ram_percent, total_traffic
from snmp.simulator import DEVICES, STORAGE_DISK, SimDevice


class HesapTest(unittest.TestCase):

    def test_cpu_cekirdek_ortalamasi(self):
        self.assertEqual(cpu_percent({"1": 10, "2": 90}), 50)
        self.assertIsNone(cpu_percent({}))

    def test_ram_diski_degil_bellegi_secer(self):
        types = {"1": STORAGE_DISK, "2": STORAGE_RAM}
        self.assertEqual(ram_percent(types, {"1": 1000, "2": 1000}, {"1": 950, "2": 300}), 30)

    def test_ram_satiri_yoksa_none(self):
        self.assertIsNone(ram_percent({"1": STORAGE_DISK}, {"1": 1000}, {"1": 950}))
        self.assertIsNone(ram_percent({"1": STORAGE_RAM}, {"1": 0}, {"1": 0}))

    def test_trafik_loopback_haric_toplam(self):
        types = {"1": IF_LOOPBACK, "2": 6, "3": 6}
        self.assertEqual(total_traffic({"1": 111, "2": 1000, "3": 500}, types), 1500)
        self.assertIsNone(total_traffic({"1": 111}, types))


class SimulatorTest(unittest.TestCase):
    """Gerçek UDP üzerinden: collector -> simülatör."""

    @classmethod
    def setUpClass(cls):
        # Demo simülatörüyle çakışmasın diye testte başka adresler.
        cls.socks = []
        for spec, ip in zip(DEVICES, ("127.0.0.21", "127.0.0.22", "127.0.0.23")):
            device = SimDevice(spec[0], ip, *spec[2:])
            device.started -= 60  # 1 dakikadır açık
            cls.socks.append(simulator.start(device))

    @classmethod
    def tearDownClass(cls):
        for sock in cls.socks:
            sock.close()

    def test_sunucu_tum_degerleri_verir(self):
        m = collector.collect("127.0.0.23")
        self.assertEqual(m["status"], "online")
        self.assertTrue(10 <= m["cpu"] <= 60)
        self.assertTrue(40 <= m["ram"] <= 60)   # %80 dolu olan diski okumuyor
        self.assertGreaterEqual(m["uptime"], 60)
        self.assertGreater(m["traffic_in"], m["traffic_out"])

    def test_cpu_ram_sunmayan_cihaz_yine_online(self):
        m = collector.collect("127.0.0.22")
        self.assertEqual(m["status"], "online")
        self.assertIsNone(m["cpu"])
        self.assertIsNone(m["ram"])
        self.assertIsNotNone(m["traffic_in"])

    def test_cevap_vermeyen_cihaz_offline(self):
        m = collector.collect("127.0.0.29")
        self.assertEqual(m["status"], "offline")
        self.assertIsNone(m["uptime"])


if __name__ == "__main__":
    unittest.main()
