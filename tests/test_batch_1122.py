"""雨晨 2026-11-22 定的：圣六式空凌是魔法的招；灵力圣使的魔法加倍按魔法的成分算；氪屏障除了伽马射线都挡。"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shai import Battle  # noqa: E402
from shai.data import SKILLS  # noqa: E402
from shai.describe import codex  # noqa: E402
from shai.model import Parasite  # noqa: E402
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
        foe = b.fighter("B")                              # 回合里人物对象会换成新的，要重新取
        self.assertEqual((foe.hp, foe.radiation), (150000, 0))
        lines = [e["text"] for e in b.events if e["t"] == "log" and "氪屏障" in e["text"]]
        self.assertEqual(len(lines), 1)                   # 只写一行，不重复

    def test_xray_takes_an_eighth_and_radiation(self):
        b = Battle(["武圣"], ["饕餮"], seed=1, true_body=False)
        play(b, "20", "d1")
        foe = b.fighter("B")
        self.assertEqual((foe.hp, foe.radiation), (150000 - 150000 // 8, 5))

    def test_beta_takes_an_eighth_unless_krypton(self):
        b = Battle(["欧阳修"], ["武圣"], seed=1, true_body=False)
        src, foe = b.fighter("A"), b.fighter("B")
        foe.hp = 80000
        b.beta_ray(src, foe)
        self.assertEqual((foe.hp, foe.radiation), (70000, 2))
        b.apply_status(foe, "氪", 5, "B", force_body=True)
        b.beta_ray(src, foe)
        self.assertEqual((foe.hp, foe.radiation), (70000, 2))         # 氪屏障：体力和辐射都不扣

    def test_descriptions(self):
        c = codex()
        status = next(s for s in c["statuses"] if s["name"] == "氪")
        self.assertIn("除了伽马射线", status["text"])
        shield = next(s for s in c["skills"] if s["id"] == "26")
        self.assertTrue(any("除了伽马射线" in text for _, text in shield["lines"]))
        gamma = next(s for s in c["skills"] if s["id"] == "24")
        self.assertTrue(any("氪屏障挡不住" in text for _, text in gamma["lines"]))


class BugsStayOnTheBench(unittest.TestCase):
    """雨晨 2026-11-22：换下场时虫子都留着（不良状态照旧清掉），在场下停住，回到场上接着算。"""

    def test_switch_keeps_bugs_and_freezes_them(self):
        b = Battle(["欧阳修", "武圣"], ["饕餮"], seed=1, true_body=False)
        first = b.fighter("A")
        first.parasites["蚂蟥"] = Parasite("蚂蟥", 1, "B")
        b.apply_status(first, "封喉", 3, "B", force_body=True)
        play(b, "switch:1", "d1")
        first = b.players["A"].team[0]                    # 回合里人物对象会换成新的，要重新取
        self.assertEqual(b.players["A"].active, 1)
        self.assertIn("蚂蟥", first.parasites)
        self.assertNotIn("封喉", first.statuses)
        age, hp = first.parasites["蚂蟥"].age, first.hp
        play(b, "d1", "d1")
        first = b.players["A"].team[0]
        self.assertEqual((first.parasites["蚂蟥"].age, first.hp), (age, hp))   # 在场下不吸血、不长回合


class AnswersOf1123(unittest.TestCase):
    """雨晨 2026-11-23 对 28 条清单的回答。"""

    def test_radiation_immune_takes_no_hp_from_rays(self):
        b = Battle(["武圣"], ["纵目青铜怪"], seed=1, true_body=False)
        src, foe = b.fighter("A"), b.fighter("B")
        hp = foe.hp
        b.ray(src, foe, 5, "X光")
        b.beta_ray(src, foe)
        self.assertEqual((foe.hp, foe.radiation), (hp, 0))

    def test_shield_takes_the_eighth_but_radiation_still_counts(self):
        b = Battle(["武圣"], ["巫师"], seed=1, true_body=False)
        src, foe = b.fighter("A"), b.fighter("B")
        hp, shield = foe.hp, foe.shield
        b.ray(src, foe, 5, "X光")
        self.assertEqual((foe.hp, foe.shield, foe.radiation), (hp, shield - hp // 8, 5))

    def test_switching_out_clears_good_statuses_too(self):
        b = Battle(["欧阳修", "武圣"], ["饕餮"], seed=1, true_body=False)
        first = b.fighter("A")
        b.apply_status(first, "狂龙", 3, "A", force_body=True)
        b.apply_status(first, "无敌", 3, "A", force_body=True)
        play(b, "switch:1", "d1")
        self.assertEqual(b.players["A"].team[0].statuses, {})

    def test_tree_grows_with_phantom(self):
        b = Battle(["巫师"], ["饕餮"], seed=1, true_body=False)        # 巫师幻影 4
        play(b, "x21", "d1")                                           # 4 级幻影：每回合一个招算 5 个招
        self.assertEqual(b.players["A"].tree, 5)

    def test_all_inner_characters_lose_both_floating_skills(self):
        from shai.data import CHARACTERS
        for c in CHARACTERS.values():
            self.assertFalse("轻于鸿毛" in c["inner"] and "重于泰山" in c["inner"], c["name"])
        pharaoh = next(c for c in CHARACTERS.values() if c["name"] == "埃及法老")
        self.assertNotIn("轻于鸿毛", pharaoh["inner"])


if __name__ == "__main__":
    unittest.main()
