"""雨晨 2026-11-22 定的：圣六式空凌是魔法的招；灵力圣使的魔法加倍按魔法的成分算；氪屏障除了伽马射线都挡。"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shai import Battle  # noqa: E402
from shai.data import SKILLS  # noqa: E402
from shai.describe import codex  # noqa: E402
from test_batch_1119 import fight  # noqa: E402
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


class MagicShareForLingLi(unittest.TestCase):
    """灵力圣使的魔法加倍按魔法的成分算；特效回合数不再加倍；圣六式空凌不加倍。"""

    def hit(self, attacker, move):
        b = fight(attacker, "武圣")
        b.choose("A", move)
        b.choose("B", "d1")
        while b.pending:
            b.answer("A" if b.pending["kind"] == "zei" else b.pending["options"][0]["id"])
        return b.fighter("B")

    def test_three_attributes_get_four_thirds(self):
        self.assertEqual(self.hit("欧阳修", "21").hp, 100000 - 20000)            # 雷神之怒：物理、魔法、特技
        foe = self.hit("灵力圣使", "21")
        self.assertEqual(foe.hp, 100000 - 26667)                                # 2 万的 4/3
        self.assertEqual(foe.statuses["昏睡"].turns, 4)                          # 回合数不加倍

    def test_shen_liu_shi_stays_ninety_thousand(self):
        foe = self.hit("灵力圣使", "6")
        self.assertEqual(foe.hp, 100000 - 90000)
        self.assertEqual(foe.statuses["封土"].turns, 4)

    def test_share_formula(self):
        b = fight("灵力圣使", "武圣")
        me = b.fighter("A")
        spec = dict(SKILLS["21"], attributes=("物理", "魔法"), id="test")
        self.assertEqual(b.duration(me, spec, 10), 10)
        # 两种属性：1.5 倍。直接看伤害：用一个假的 2 万的两属性招
        foe = b.fighter("B")
        b.deal_skill_damage(me, foe, spec, 20000, 1, prechecked=True)
        self.assertEqual(foe.hp, 100000 - 30000)


class KryptonBlocksRadiationExceptGamma(unittest.TestCase):
    def test_every_source_but_gamma_is_blocked(self):
        b = Battle(["欧阳修"], ["宋濂"], seed=1, true_body=False)
        foe = b.fighter("B")
        b.apply_status(foe, "氪", 5, "B", force_body=True)
        for reason in ("X光", "放射性", "宇宙边缘射线", "粒子加速器", "激光", "β射线", "行星撞地球"):
            b.add_radiation(foe, 5, "A", reason)
        self.assertEqual(foe.radiation, 0)
        self.assertFalse(foe.defeated)
        self.assertTrue(any("氪屏障" in e.get("text", "") for e in b.events if e["t"] == "log"))

    def test_gamma_goes_through_krypton(self):
        b = Battle(["达伽马"], ["宋濂"], seed=1, true_body=False)
        foe = b.fighter("B")
        b.apply_status(foe, "氪", 5, "B", force_body=True)
        b.gamma_ray(b.fighter("A"), foe)                    # 一次累计 15 次辐射
        self.assertTrue(foe.defeated)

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

    def test_descriptions(self):
        c = codex()
        status = next(s for s in c["statuses"] if s["name"] == "氪")
        self.assertIn("除了伽马射线", status["text"])
        shield = next(s for s in c["skills"] if s["id"] == "26")
        self.assertTrue(any("除了伽马射线" in text for _, text in shield["lines"]))
        gamma = next(s for s in c["skills"] if s["id"] == "24")
        self.assertTrue(any("氪屏障挡不住" in text for _, text in gamma["lines"]))


if __name__ == "__main__":
    unittest.main()
