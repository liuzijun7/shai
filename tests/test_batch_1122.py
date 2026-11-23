"""雨晨 2026-11-22 定的两条：圣六式空凌是魔法的招；氪屏障挡所有辐射。"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shai import Battle  # noqa: E402
from shai.data import SKILLS  # noqa: E402
from shai.describe import codex  # noqa: E402
from test_battle import legal, play  # noqa: E402


class ShenLiuShiIsMagic(unittest.TestCase):
    def test_attribute(self):
        self.assertEqual(tuple(SKILLS["6"]["attributes"]), ("魔法",))
        card = next(s for s in codex()["skills"] if s["id"] == "6")
        self.assertEqual(card["tag"], "魔法")

    def test_sealed_by_feng_mo_not_feng_wu(self):
        b = Battle(["饕餮"], ["武圣"], seed=1, true_body=False)
        me = b.fighter("A")
        b.apply_status(me, "封物", 3, "B", force_body=True)
        self.assertTrue(legal(b, "A")["6"]["legal"])
        b.apply_status(me, "封魔", 3, "B", force_body=True)
        self.assertFalse(legal(b, "A")["6"]["legal"])


class KryptonBlocksAllRadiation(unittest.TestCase):
    def test_every_source_is_blocked(self):
        b = Battle(["欧阳修"], ["宋濂"], seed=1, true_body=False)
        foe = b.fighter("B")
        b.apply_status(foe, "氪", 5, "B", force_body=True)
        for reason in ("X光", "伽马射线", "放射性", "宇宙边缘射线", "粒子加速器", "激光"):
            b.add_radiation(foe, 5, "A", reason)
        b.add_radiation(foe, 15, "A", "伽马射线")      # 一次累计 15 次的那一下也挡得住
        self.assertEqual(foe.radiation, 0)
        self.assertFalse(foe.defeated)
        self.assertTrue(any("氪屏障" in e.get("text", "") for e in b.events if e["t"] == "log"))

    def test_radiation_counts_again_when_krypton_is_gone(self):
        b = Battle(["欧阳修"], ["宋濂"], seed=1, true_body=False)
        foe = b.fighter("B")
        b.add_radiation(foe, 2, "A", "X光")
        self.assertEqual(foe.radiation, 2)

    def test_xray_move_through_krypton(self):
        b = Battle(["武圣"], ["饕餮"], seed=1, true_body=False)
        foe = b.fighter("B")
        b.apply_status(foe, "氪", 5, "B", force_body=True)
        self.assertTrue(legal(b, "A")["20"]["legal"])
        play(b, "20", "d1")
        self.assertEqual(foe.radiation, 0)
        lines = [e["text"] for e in b.events if e["t"] == "log" and "氪屏障" in e["text"]]
        self.assertEqual(len(lines), 1)                   # 只写一行，不重复

    def test_descriptions_say_all_radiation(self):
        c = codex()
        status = next(s for s in c["statuses"] if s["name"] == "氪")
        self.assertIn("所有辐射", status["text"])
        shield = next(s for s in c["skills"] if s["id"] == "26")
        self.assertTrue(any("所有辐射" in text for _, text in shield["lines"]))


if __name__ == "__main__":
    unittest.main()
