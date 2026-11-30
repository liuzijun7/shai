"""雨晨 2026-11-29 同意的同名招改法：对战里技能卡和说明框显示“现在这个人物”的版本；图鉴里一个名字一条，下面列“谁用不一样”。"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shai import Battle  # noqa: E402
from shai.data import CHARACTERS, DEFERRED_NAMES, SKILLS  # noqa: E402
from shai.describe import VARIANTS, codex, skill_lines  # noqa: E402


def powers(name):
    b = Battle([name], ["范仲淹"], seed=1, true_body=False)
    return {a["id"]: a for a in b.legal_actions("A")}


class CardsShowThisCharactersNumbers(unittest.TestCase):
    def test_own_numbers(self):
        dragon = powers("龙王")
        self.assertEqual((dragon["10"]["power"], dragon["9"]["power"], dragon["c_dragon_typhoon"]["power"]), (50000, 50000, 50000))
        self.assertEqual(dragon["10"]["user"], "龙王")
        self.assertEqual(powers("灵力圣使")["6"]["power"], 90000)
        self.assertEqual(powers("牛顿")["2"]["power"], 90000)

    def test_everyone_else_sees_the_shared_numbers(self):
        other = powers("武圣")
        self.assertEqual((other["10"]["power"], other["6"]["power"], other["2"]["power"]), (15000, 20000, 10000))
        self.assertEqual(other["10"]["damage"], 15000)             # damage 字段不动：结算照原来的走

    def test_card_number_is_what_the_engine_deals(self):
        for c in CHARACTERS.values():
            if c["name"] in DEFERRED_NAMES or c["id"] == "0":
                continue
            b = Battle([c["name"]], ["范仲淹"], seed=1, true_body=False)
            for entry in b.legal_actions("A"):
                if entry["action_kind"] == "skill":
                    self.assertEqual(entry["power"], b.character_damage(b.fighter("A"), entry), (c["name"], entry["name"]))

    def test_actual_hits_match_the_card(self):
        for attacker, move in (("龙王", "10"), ("牛顿", "2"), ("灵力圣使", "6")):
            b = Battle([attacker], ["范仲淹"], seed=1, true_body=False)
            settle = lambda: [b.answer("A" if b.pending["kind"] == "zei" else b.pending["options"][0]["id"])     # noqa: E731
                              for _ in range(20) if b.pending]
            settle()                                            # 龙王、牛顿回合开始要选场景：选第一个（不动）
            power = {a["id"]: a for a in b.legal_actions("A")}[move]["power"]
            b.choose("A", move)
            b.choose("B", "d1")
            settle()
            self.assertEqual(b.fighter("B").hp, 100000 - power, attacker)


class CodexHasOneEntryPerName(unittest.TestCase):
    def setUp(self):
        self.skills = codex()["skills"]
        self.by_id = {s["id"]: s for s in self.skills}

    def test_only_one_typhoon(self):
        self.assertEqual([s["id"] for s in self.skills if s["name"] == "台风" and not s["alias_of"]], ["x24"])
        self.assertEqual(self.by_id["c_dragon_typhoon"]["alias_of"], "x24")       # 规则里还是单独的一个招，说明框要用它
        dragon = next(u for u in self.by_id["x24"]["users"] if u["name"] == "龙王")
        for words in ("威力 5 万", "什么防御都防不住", "物品全部清空", "不封喉", "必中"):
            self.assertIn(words, dragon["summary"])

    def test_cold_wave_rows_match_the_design(self):
        rows = [(u["name"], u["summary"]) for u in self.by_id["10"]["users"]]
        self.assertEqual(rows, [("龙王", "威力 5 万，再昏睡 3 回合。必中。"), ("肥龙王", "威力 8 万。必中。")])

    def test_dragon_sees_his_own_cold_wave(self):
        lines = next(u for u in self.by_id["10"]["users"] if u["name"] == "龙王")["lines"]
        text = "\n".join(t for _, t in lines)
        self.assertEqual(lines[0], ("flag", "必中"))
        self.assertIn("威力 5 万", text)
        self.assertIn("再昏睡 3 回合。", text)
        self.assertNotIn("龙王用", text)
        self.assertNotIn("肥龙王", text)

    def test_shared_text_has_no_per_character_notes(self):
        for s in self.skills:
            for style, text in s["lines"]:
                self.assertNotIn("用：", text, s["name"])
                self.assertNotIn("的大招：", text, s["name"])

    def test_removed_statuses_are_not_on_that_characters_card(self):
        for skill_id, people in VARIANTS.items():
            for name, variant in people.items():
                gone = {old.split("【", 1)[1].split("】", 1)[0] for old in variant.get("replace", {}) if old.startswith("对手【")}
                if not gone:
                    continue
                version = next(u for u in self.by_id[skill_id]["users"] if u["name"] == name)
                self.assertFalse(gone & {status for status, _ in version["statuses"]}, (skill_id, name))
        acid = next(u for u in self.by_id["28"]["users"] if u["name"] == "生化大师")
        self.assertEqual((acid["statuses"], acid["card"]), ([], ("特效", "一半秒杀")))

    def test_bio_master_acid_does_not_burn(self):
        b = Battle(["生化大师"], ["范仲淹"], seed=1, true_body=False)
        b.choose("A", "28")
        b.choose("B", "d1")
        while b.pending:
            b.answer("B" if b.pending["kind"] == "zei" else b.pending["options"][0]["id"])     # 贼输了：没有秒杀
        self.assertNotIn("点燃", b.fighter("B").statuses)

    def test_every_replaced_sentence_exists(self):
        for skill_id, people in VARIANTS.items():
            generic = [t for _, t in skill_lines(SKILLS[skill_id])]
            for name, variant in people.items():
                for old in variant.get("replace", {}):
                    self.assertIn(old, generic, (skill_id, name))


if __name__ == "__main__":
    unittest.main()
