import unittest
from datetime import datetime, timezone

from syslog.syslog_parser import parse

# Sabit bir "ulaşma anı": testler her çalıştırmada aynı sonucu versin.
ALINDI = datetime(2026, 10, 23, 15, 0, 0, tzinfo=timezone.utc)
IP = "192.168.1.10"


class ParserTest(unittest.TestCase):

    def test_rfc3164(self):
        log = parse("<34>Oct 23 18:04:21 server-01 sshd[811]: Failed password", IP, ALINDI)
        self.assertEqual(log["severity"], "critical")
        self.assertEqual(log["facility"], 4)
        self.assertEqual(log["hostname"], "server-01")
        self.assertEqual(log["message"], "sshd[811]: Failed password")
        self.assertEqual(log["timestamp"], ALINDI)   # yıl/saat dilimi yok -> ulaşma anı

    def test_rfc5424_cihaz_saati_utc_ye_cevrilir(self):
        log = parse("<165>1 2026-10-23T21:04:21+03:00 Router-01 app - - - Disk 91%", IP, ALINDI)
        self.assertEqual(log["severity"], "notice")
        self.assertEqual(log["hostname"], "Router-01")
        self.assertEqual(log["message"], "Disk 91%")
        self.assertEqual(log["timestamp"], datetime(2026, 10, 23, 18, 4, 21, tzinfo=timezone.utc))

    def test_cisco_hostname_ile(self):
        log = parse("<187>23: R1: *Mar  1 00:05:12.345: %LINK-3-UPDOWN: Interface Fa0/0, changed state to down", IP, ALINDI)
        self.assertEqual(log["format"], "cisco")
        self.assertEqual(log["severity"], "error")
        self.assertEqual(log["hostname"], "R1")
        self.assertEqual(log["message"], "%LINK-3-UPDOWN: Interface Fa0/0, changed state to down")
        self.assertEqual(log["timestamp"], ALINDI)   # Cisco saatine güvenmiyoruz

    def test_cisco_hostname_olmadan(self):
        log = parse("<189>45: *Mar  1 00:01:00.000: %SYS-5-CONFIG_I: Configured from console", IP, ALINDI)
        self.assertEqual(log["severity"], "notice")
        self.assertIsNone(log["hostname"])
        self.assertTrue(log["message"].startswith("%SYS-5-CONFIG_I"))

    def test_pri_yoksa_varsayilan_notice(self):
        log = parse("sadece duz metin", IP, ALINDI)
        self.assertEqual(log["severity"], "notice")
        self.assertEqual(log["message"], "sadece duz metin")

    def test_bozuk_girdi_cokmez(self):
        for raw in ["", "<999>x", "<abc>", "<14>", "\x00\n"]:
            log = parse(raw, IP, ALINDI)
            self.assertIn(log["severity"], ["notice", "info"])
            self.assertEqual(log["source_ip"], IP)


if __name__ == "__main__":
    unittest.main()
