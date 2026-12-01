"""雨晨 2026-11-30：吸血的招打不到对手时，打空气也照样回血。

吸血的招：饕餮牙、燃烧饕餮牙、究极吸取，以及道威状态下有伤害的招。
“打不到”：够不着、被防御挡住、被躲开、对手无敌或免疫。打空气时对手什么都不受，出招的人照全额回血。
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shai import Battle  # noqa: E402
from test_battle import legal, settle  # noqa: E402


def battle(a, b):
    return Battle([a], [b], seed=1, true_body=False)


def round_of(b, a_move, b_move, zei="A"):
    settle(b, zei)                                      # 回合开始的问题先答掉
    b.choose("A", a_move)
    b.choose("B", b_move)
    settle(b, zei)


def events(b, kind, side):
    return [e for e in b.events if e["t"] == kind and e.get("side") == side]


class TaotieFangOnAir(unittest.TestCase):
    def test_hit_for_comparison(self):
        b = battle("饕餮", "范仲淹")
        b.fighter("A").hp = 50000
        round_of(b, "t1", "d1")
        self.assertEqual((b.fighter("A").hp, b.fighter("B").hp), (130000, 100000 - 80000))

    # 雨晨 2026-11-30：饕餮牙打中了也按全额回（“全额吧”）。对手那边照常掉，回血都是两下的全额 8 万。
    def test_hit_on_a_shield_still_heals_in_full(self):
        b = battle("饕餮", "巫师")                                  # 巫师有 10 万的盾
        b.fighter("A").hp = 50000
        round_of(b, "t1", "d1")
        foe = b.fighter("B")
        self.assertEqual((foe.shield, foe.hp), (100000 - 80000, foe.max_hp))     # 两下都打在盾上
        self.assertEqual(b.fighter("A").hp, 130000)

    def test_hit_on_iron_skin_still_heals_in_full(self):
        b = battle("饕餮", "范仲淹")
        b.fighter("A").hp = 50000
        b.fighter("B").inner["铁布衫"] = 2                          # 少挨 30%
        round_of(b, "t1", "d1")
        self.assertEqual(b.fighter("B").hp, 100000 - 2 * 28000)
        self.assertEqual(b.fighter("A").hp, 130000)

    def test_target_with_little_hp_left_still_heals_in_full(self):
        b = battle("饕餮", "范仲淹")
        b.fighter("A").hp = 50000
        b.fighter("B").hp = 5000                                   # 第一下就打掉这条命，第二下落空
        round_of(b, "t1", "d1")
        self.assertTrue(b.fighter("B").defeated)
        self.assertEqual(b.fighter("A").hp, 130000)

    def test_drain_and_daowei_still_heal_what_landed(self):
        # 究极吸取、道威打中时还是打掉多少回多少（雨晨还没定）
        b = battle("武圣", "范仲淹")
        b.fighter("A").hp = 10000
        b.fighter("B").hp = 5000                                   # 80% 是 8 万，可是对手只剩 5000
        round_of(b, "19", "d1")
        self.assertEqual(b.fighter("A").hp, 10000 + 5000)
        b = battle("范仲淹", "武圣")
        b.fighter("A").hp = 50000
        b.fighter("B").hp = 3000
        b.apply_status(b.fighter("A"), "道威", 3, "A", force_body=True)
        round_of(b, "0", "d2")                                     # 普通攻击 1 万，只打掉 3000
        self.assertEqual(b.fighter("A").hp, 50000 + 3000)

    def test_out_of_reach(self):
        b = battle("饕餮", "范仲淹")
        b.fighter("A").hp = 50000
        b.fighter("B").scene = "宇宙"
        acts = legal(b, "A")
        self.assertTrue(acts["t1"]["legal"])
        self.assertEqual(acts["t1"]["warning"], "够不着对手，打空气，只回血")
        self.assertFalse(acts["0"]["legal"])                      # 不吸血的招还是够不着
        round_of(b, "t1", "d1")
        self.assertEqual((b.fighter("A").hp, b.fighter("B").hp), (130000, 100000))
        self.assertEqual(len(events(b, "miss", "B")), 1)             # 对手头上一个 Miss
        self.assertEqual([e["amount"] for e in events(b, "heal", "A")], [80000])

    def test_full_heal_can_add_a_life(self):
        b = battle("饕餮", "范仲淹")
        b.fighter("A").hp = 140000
        b.fighter("B").scene = "宇宙"
        round_of(b, "t1", "d1")
        me = b.fighter("A")
        self.assertEqual((me.hp, me.lives_remaining, me.lives_total), (me.max_hp, 2, 2))

    def test_blocked_by_defense(self):
        b = battle("饕餮", "范仲淹")
        b.fighter("A").hp = 50000
        round_of(b, "t1", "d4")                                   # 饕餮牙防御 4 能防住
        self.assertEqual((b.fighter("A").hp, b.fighter("B").hp), (130000, 100000))

    def test_invincible_target(self):
        b = battle("饕餮", "范仲淹")
        b.fighter("A").hp = 50000
        b.apply_status(b.fighter("B"), "无敌", 3, "B", force_body=True)
        round_of(b, "t1", "d1")
        self.assertEqual((b.fighter("A").hp, b.fighter("B").hp), (130000, 100000))

    def test_burning_fang_on_air_does_not_burn(self):
        b = battle("饕餮", "范仲淹")
        b.fighter("A").hp = 50000
        b.fighter("B").scene = "宇宙"
        round_of(b, "t11", "d1")
        self.assertEqual(b.fighter("A").hp, 130000)
        self.assertNotIn("点燃", b.fighter("B").statuses)
        self.assertNotIn("封喉", b.fighter("A").statuses)             # 他的大招：用完不封喉

    def test_cancelled_move_gives_nothing(self):
        b = battle("饕餮", "饕餮")
        b.fighter("A").hp = 50000
        round_of(b, "t1", "t1")                                   # 两边同招抵消：这一招没出成
        self.assertEqual(b.fighter("A").hp, 50000)


class UltimateDrainOnAir(unittest.TestCase):
    def test_dodged(self):
        b = battle("武圣", "陶渊明")                                # 陶渊明有虚空神术 3
        b.fighter("A").hp = 10000
        round_of(b, "19", "d1", zei="B")                          # 贼全让 B 赢：躲开了
        self.assertEqual(b.fighter("B").hp, 150000)
        self.assertEqual(b.fighter("A").hp, 10000 + 120000)        # 按对手体力上限的 80%，可以超过自己的上限
        self.assertIn("封喉", b.fighter("A").statuses)              # 特技用完照样封喉
        self.assertEqual(len(events(b, "miss", "B")), 1)             # 躲开时已经出过 Miss，不再出第二个

    def test_fat_glutton_takes_all(self):
        b = battle("肥饕餮", "范仲淹")
        b.fighter("A").hp = 10000
        b.fighter("B").scene = "宇宙"
        round_of(b, "19", "d1")
        self.assertEqual(b.fighter("A").hp, 10000 + 100000)


class DaoweiOnAir(unittest.TestCase):
    def test_out_of_reach_with_daowei(self):
        b = battle("范仲淹", "武圣")
        me = b.fighter("A")
        me.hp = 50000
        b.fighter("B").scene = "宇宙"
        self.assertFalse(legal(b, "A")["0"]["legal"])             # 没有道威：够不着就选不了
        b.apply_status(me, "道威", 3, "A", force_body=True)
        self.assertTrue(legal(b, "A")["0"]["legal"])
        round_of(b, "0", "d2")
        self.assertEqual((b.fighter("A").hp, b.fighter("B").hp), (60000, 100000))   # 普通攻击 1 万

    def test_reflected_back_gives_no_heal(self):
        b = battle("范仲淹", "武圣")
        me = b.fighter("A")
        me.hp = 50000
        b.apply_status(me, "道威", 3, "A", force_body=True)
        round_of(b, "x17", "dj")                                  # 激光被平面镜弹回来，落在自己身上
        self.assertEqual(b.fighter("A").hp, 40000)


if __name__ == "__main__":
    unittest.main()
