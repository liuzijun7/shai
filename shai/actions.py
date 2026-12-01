"""每个招打出去以后发生什么。从刘同学 ``engine.py`` 的 ``_resolve_action`` 逐条搬过来。

和原来不同的地方（都来自雨晨的回答）：
- 概率全部走 ``self._chance``：流星是否继续、死亡笔记秒杀、硫酸秒杀、臭伽马；
- 臭伽马的概率是八分之一，昏睡 10 回合是强制的，真空屏障过滤不掉；
- 新增纵目青铜怪的“换血”。
"""

from __future__ import annotations

from typing import Any

from .data import (ACCELERATOR_BIG, QUAKES_TO_CORE, SCENES, SEAL_BY_ATTRIBUTE, SELF_BUFFS, TREE_GROWTHS,
                   accelerator_level)
from .model import Fighter, Status


class Actions:
    def resolve_action(self, actor: Fighter, target: Fighter, spec: dict[str, Any], destination: str | None) -> None:
        effect = spec["effect"]
        traits = self.traits(actor)
        base = self.character_damage(actor, spec)
        reps = self.effect_repetitions(actor)
        L = self.label

        if effect in {"laser", "xray"}:
            reps = 1                                    # 幻影对激光（本子）、X光（雨晨 2026-11-23）不起作用
        # ----- 只和自己有关的动作 -----
        if effect == "grow_tree":
            player = self.players[actor.side]
            gain = int(SCENES[actor.scene].get("tree_multiplier", 1)) * reps     # 幻影也让神树多长（雨晨 2026-11-23）
            player.tree = min(TREE_GROWTHS, player.tree + gain)
            self._emit("build", side=actor.side, name="通天神树", progress=player.tree, of=TREE_GROWTHS)
            self._log(f"{L(actor)}的通天神树长了{gain}次，一共{player.tree}次。"
                      + ("长满了：这个玩家的神技不再限次数。" if player.tree >= TREE_GROWTHS else ""))
            return
        if effect == "learn":
            return self.learn(actor, spec["inner"])
        if effect == "collect_oxygen":
            return self.collect(actor, "氧气", reps, scene_multiplier=SCENES[actor.scene].get("oxygen_multiplier", 1))
        if effect == "collect_supernova":
            return self.collect(actor, "超新星", reps)
        if effect == "collect_star":
            return self.collect(actor, "星体能量", reps)
        if effect == "collect_wine":
            return self.collect(actor, "酒", reps, scene_multiplier=1)
        if effect == "collect_panacea":
            return self.collect(actor, "万灵丹", reps, scene_multiplier=1)
        if effect == "collect_glue":
            self.apply_status(actor, "万能胶", 5, actor.side, force_body=True)
            if actor.has_status("烧伤") or actor.has_status("点燃"):
                actor.statuses.pop("万能胶", None)
                self._log(f"{L(actor)}身上的火系状态使万能胶立即失效。")
            return
        if effect == "drink_wine":
            actor.resources["酒"] -= 1
            actor.statuses["无敌"] = Status("无敌", 1, actor.side, fresh=False)
            actor.counters["wine_invincible_until_next_turn"] = True
            self._emit("status", side=actor.side, name="无敌", turns=1, good=True)
            self._log(f"{L(actor)}喝下1个酒，本轮无敌。")
            return
        if effect == "choose_scene":
            return self.set_scene(actor, destination or "地面")
        if effect in {"build_yueyang", "build_pyramid"}:
            key = "岳阳楼" if effect == "build_yueyang" else "金字塔"
            actor.counters[key] = int(actor.counters.get(key, 0)) + reps
            self._log(f"{L(actor)}的{key}进度为{actor.counters[key]}/5。")
            while actor.counters[key] >= 5:
                actor.counters[key] -= 5
                self.upgrade_all_inner(actor)
            return
        if effect == "build_accelerator":
            built = min(ACCELERATOR_BIG["builds"], int(actor.devices.get("粒子加速器", 0)) + reps)
            actor.devices["粒子加速器"] = built
            self._emit("build", side=actor.side, name="粒子加速器", progress=built, of=ACCELERATOR_BIG["builds"])
            self._log(f"{L(actor)}造粒子加速器，造了{built}下。"
                      + ("已经可以打了。" if accelerator_level(built) else ""))
            return
        if effect == "panacea":                         # 雨晨：万灵丹不用收集，直接用
            self.cleanse(actor)
            self._log(f"{L(actor)}清除了不良状态和寄生虫。")
            return
        if effect == "rebirth":
            if actor.defeated:                          # 浴火重生现在最先生效（battle 第 4 步），一般走不到这里
                self._log(f"{L(actor)}已经倒下，浴火重生救不回来。")
                return
            self.cleanse(actor)
            actor.hp = int(actor.max_hp)
            # 本子：“清除自身所有坏东西并防一招”。无敌只管用的这一回合，回合结束就没有了。
            actor.statuses["无敌"] = Status("无敌", 1, actor.side, fresh=False)
            if actor.name == "巫师":
                actor.shield = 0
                actor.max_shield = 0
            self._emit("heal", side=actor.side, amount=0, reason="浴火重生", **self.vitals(actor))
            self._emit("status", side=actor.side, name="无敌", turns=1, good=True)
            self._log(f"{L(actor)}浴火重生，体力回满并获得无敌。")
            return
        if effect == "self_status":
            for name, turns in spec["statuses"]:
                self.apply_status(actor, name, turns, actor.side, force_body=True)
            return

        # ----- 下面都要有一个活着的对手 -----
        if target.defeated:
            self._log(f"对手已经倒下，【{spec['name']}】没有目标。")
            return

        if effect == "dispel":                          # 通灵之手：不算打人，不看对手无敌、免疫、闪避
            self.dispel(actor, target)
            return self.after_special(actor, spec)
        if effect == "three_hits":                      # 排山倒海：三下各贼一次，赢了才打中
            if self.blocked_by_immunity(actor, target, spec):
                if actor is not target and self.drains_on_air(actor, spec):
                    return self.air_strike(actor, target, spec, "对手无敌或免疫，打不到他", shown=True)
                return self.after_special(actor, spec)
            sure = actor is target or "必中" in traits or actor.has_status("心眼")
            series = self.series_start(target)
            for index, amount in enumerate(spec["hits"], 1):
                if self.series_over(target, series):
                    break
                if sure or self._chance(0.5, actor.side, f"{L(actor)}的排山倒海第{index}下打不打得中",
                                        yes=f"第{index}下打中", no="这一下打空"):
                    self.deal_skill_damage(actor, target, spec, amount, reps, prechecked=True)
                else:
                    self._log(f"排山倒海第{index}下打空了。")
            return self.after_special(actor, spec)
        if effect == "self_status_and_damage":
            if self.skill_hits(actor, target, spec) and not self.blocked_by_immunity(actor, target, spec):
                self.deal_skill_damage(actor, target, spec, base, reps, prechecked=True)
            elif actor is not target and self.drains_on_air(actor, spec):
                self.air_strike(actor, target, spec, "打不到对手", shown=True, finish=False)
            else:
                self._log(f"【{spec['name']}】没有影响到{L(target)}。")
            for name, turns in spec["statuses"]:
                self.apply_status(actor, name, turns, actor.side, force_body=True)
            return self.after_special(actor, spec)
        if effect == "meteor":
            hits, series = 0, self.series_start(target)
            for _ in range(reps):
                while not self.series_over(target, series):
                    hits += 1
                    self.deal_skill_damage(actor, target, spec, base, 1)
                    if self.series_over(target, series) or not self._chance(
                            0.5, actor.side, f"{L(actor)}的流星还打不打下一拳", yes="再打一拳", no="流星到此为止"):
                        break
            self._log(f"流星共打出{hits}拳。")
            return

        if effect == "sound_wave" and SCENES[target.scene].get("vacuum"):
            self._log(f"{L(target)}处于真空，声波炮无效。")
            return self.after_special(actor, spec)
        if spec["target"] == "enemy":
            # 先看这个招对他有没有用。没用就不用为“躲不躲得开”贼了。
            # 吸血的招打不到对手（对手无敌或免疫、被躲开）：打在空气上照样回血（雨晨 2026-11-30）。
            if self.blocked_by_immunity(actor, target, spec):
                if actor is not target and self.drains_on_air(actor, spec):
                    return self.air_strike(actor, target, spec, "对手无敌或免疫，打不到他", shown=True)
                return self.after_special(actor, spec)
            if self.only_filtered_statuses(actor, target, spec):
                return self.after_special(actor, spec)
            if not self.skill_hits(actor, target, spec):
                if actor is not target and self.drains_on_air(actor, spec):
                    return self.air_strike(actor, target, spec, "被躲开了", shown=True)
                return self.after_special(actor, spec)
        self.pay_costs(actor, spec)

        if effect == "swap_hp":
            actor.hp, target.hp = target.hp, actor.hp
            actor.max_hp, target.max_hp = target.max_hp, actor.max_hp
            self._emit("swap_hp", side=actor.side, vitals={actor.side: self.vitals(actor), target.side: self.vitals(target)})
            self._log(f"{L(actor)}与{L(target)}互换体力和体力上限。")
            self.check_death(actor, target.side, "换血")
            self.check_death(target, actor.side, "换血")
            return
        if effect == "ultimate_drain":
            full = int(target.max_hp * self.drain_ratio(actor))
            dealt = self.apply_nonbasic_damage(actor, target, full, "究极吸取")
            self.heal(actor, self.drain_heal_amount(full, dealt, hit=True, effect=effect), "究极吸取", over_cap=True)
            return self.after_special(actor, spec)
        if effect == "xray":
            self.ray(actor, target, 5, "X光")       # 扣当前体力的 1/8，累计辐射 5 次；氪屏障、免疫辐射都挡；幻影不重复
            return
        if effect == "gamma":
            if target.has_status("无敌"):
                self._log(f"{L(target)}处于无敌，伽马射线无效。")
                return
            self.gamma_ray(actor, target)
            return self.after_special(actor, spec)
        if effect == "sulfuric_acid" and actor.name in {"生化大师", "猪带小天王"}:
            if self._chance(0.5, actor.side, f"{L(actor)}的硫酸能不能秒杀", yes="直接打掉对手这条命", no="没有秒杀"):
                self.kill_current_life(target, actor.side, all_lives=False, reason="硫酸秒杀")
            else:
                self._log("硫酸的秒杀没有触发。")
            return self.after_special(actor, spec)
        if effect == "ether":
            if actor.name in {"生化大师", "猪带小天王"}:
                self.apply_status(target, "昏睡", self.duration(actor, spec, 5), actor.side)
            else:
                if target.has_status("烧伤") or target.has_status("点燃"):
                    self.apply_nonbasic_damage(actor, target, int(target.max_hp * 0.50), "乙醚联动")
                target.counters.setdefault("delayed_effects", []).append(
                    {"remaining": 2, "status": "昏睡", "turns": self.duration(actor, spec, 5), "source": actor.side})
                self._log(f"{L(target)}将在两个自己的回合后昏睡。")
            return self.after_special(actor, spec)      # 乙醚现在带特技：用完自己被封喉（自己的大招除外）
        if effect == "parasite":                        # 2026-11-19 加的六种虫子，各放一条
            name = spec["parasite"]
            self.add_parasite(target, name, 1, actor.side)
            if name == "华支睾吸虫" and name in target.parasites and target.hp > target.max_hp:
                excess = int(target.hp - target.max_hp)   # 超出上限的体力一下被吸走
                target.hp = int(target.max_hp)
                self._emit("damage", side=target.side, amount=excess, layer="hp", reason=name, **self.vitals(target))
                self._log(f"{L(target)}超出上限的{excess}体力被华支睾吸虫吸走。")
                if actor is not target:
                    self.heal(actor, excess, name)
            return self.after_special(actor, spec)
        if effect == "pork_tapeworm":
            return self.add_parasite(target, "猪带绦虫", reps, actor.side)
        if effect == "sleep_tapeworm":
            self.add_parasite(target, "昏睡绦虫", reps, actor.side)
            self.apply_status(target, "昏睡", 1, actor.side)
            return
        if effect == "leech":
            return self.add_parasite(target, "蚂蟥", reps, actor.side)
        if effect == "leech_wave":
            self.deal_skill_damage(actor, target, spec, base, reps, prechecked=True)
            self.add_parasite(target, "蚂蟥", 3 * reps, actor.side)
            return self.after_special(actor, spec)
        if effect == "taotie_fang":
            total, series, tally = 0, self.series_start(target), {"full": 0}
            for _ in range(2 * reps):
                if self.series_over(target, series):
                    # 一个招只能打掉一个盾牌或一条命：这一下落空，对手不受，回血照算（雨晨 2026-11-30：打中也按全额回）
                    tally["full"] += int(round(base * self.attack_multiplier(actor, spec)))
                    continue
                total += self.deal_skill_damage(actor, target, spec, base, 1, prechecked=True, tally=tally)
            self.taotie_heal(actor, self.drain_heal_amount(tally["full"], total, hit=True, effect=effect))
            for name, turns in spec["statuses"]:        # 燃烧饕餮牙：再加点燃
                self.apply_status(target, name, self.duration(actor, spec, turns), actor.side)
            return self.after_special(actor, spec)

        # ----- 大部分招共用的流程：伤害，状态，附加效果 -----
        lives = target.lives_remaining
        self.deal_skill_damage(actor, target, spec, base, reps, prechecked=True)
        if target.defeated or target.lives_remaining < lives:
            # 这一招已经打掉了对手一条命：剩下的特效不会落到他的下一条命上（雨晨）。
            return self.after_special(actor, spec)
        self.begin_status_batch()
        for name, turns in spec["statuses"]:
            who = actor if name in SELF_BUFFS else target
            fixed = actor.name == "灵力圣使" and "魔法" in spec["attributes"] and who is target
            self.apply_status(who, name, self.duration(actor, spec, turns), actor.side,
                              force_body=who is actor, unremovable=fixed)
        self.end_status_batch()
        if effect == "rise_self":
            self.move_vertical(actor, 2 if "圣六式覆盖" in traits else 1)
        elif effect == "lower_target":
            self.move_vertical(target, -4 if actor.name == "龙王" and spec["id"] == "9" else -1)
            if spec["name"] == "地震":                  # 被地震震满 10 下，掉进地心深处
                target.counters["quaked"] = int(target.counters.get("quaked", 0)) + reps
                if target.counters["quaked"] >= QUAKES_TO_CORE and target.scene != "地心深处":
                    target.counters["quaked"] = 0
                    self.set_scene(target, "地心深处", f"被地震震了{QUAKES_TO_CORE}下")
        elif effect == "antarctic":
            self.set_scene(target, "南极")
            if actor.name == "龙王":
                self.apply_status(target, "昏睡", self.duration(actor, spec, 3), actor.side)
        elif effect == "flood":
            self.water_level += 1
            self._emit("water", level=self.water_level)
            self._log(f"水面上升到高度{self.water_level}。")
        elif effect == "death_note":
            before = target.lives_remaining
            if self._chance(0.125, actor.side, f"{L(actor)}的死亡笔记能不能秒杀", yes="直接打掉对手这条命", no="没有秒杀"):
                self.kill_current_life(target, actor.side, all_lives=False, reason="死亡笔记秒杀")
            if not target.defeated and target.lives_remaining == before:
                self.set_scene(target, "黑暗之城", "被死亡笔记打进黑暗之城")
        elif effect == "drop_ground":
            if target.scene_height > 0:
                self.set_scene(target, "地面")
        elif effect == "sunspot":
            if target.scene_height > 0:
                self.set_scene(target, "地面")
            for name in list(target.inner):
                target.inner[name] = max(0, target.inner[name] - 1)
            self._log(f"{L(target)}的全部内功下降一级。")
        elif effect == "accelerator":
            level = accelerator_level(int(actor.devices.get("粒子加速器", 0)))
            if level:
                self.add_radiation(target, int(level["radiation"]) * reps, actor.side, "粒子加速器")
        elif effect == "to_scene":
            self.set_scene(target, spec["scene"])
        elif effect == "leave_antarctic":
            if target.scene == "南极":
                self.set_scene(target, "地面", "被九里烧真火赶出南极")
        elif effect == "laser":                          # 激光没有辐射（雨晨 2026-11-23）
            if not target.defeated:
                self.laser_seals(actor, target)
        elif effect == "foehn":
            if target.statuses.pop("万能胶", None):
                self._emit("status_end", side=target.side, name="万能胶")
                self._log(f"{L(target)}的万能胶被吹掉。")
            self.set_scene(target, "地面")
        elif effect == "planet":
            if target.scene_height > 0:
                self.set_scene(target, "地面")
            self.add_radiation(target, 1, actor.side, "行星撞地球")
        elif effect == "u92":
            if self._chance(0.5, actor.side, f"{L(actor)}的九十二三弑能不能让对手昏睡", yes="对手昏睡3回合", no="对手不昏睡"):
                self.apply_status(target, "昏睡", self.duration(actor, spec, 3), actor.side)
            if not target.defeated:
                self.add_radiation(target, 1, actor.side, "九十二三弑")
        elif effect == "melamine":
            target.counters["panacea_spoiled"] = True     # 换一条命就好了（counters 在丢命时清空）
            self._log(f"{L(target)}的万灵丹失效了：这条命里不能再用。")
        elif effect == "typhoon":
            for key in target.resources:
                if key != "氧气":
                    target.resources[key] = 0
            self._log(f"{L(target)}失去全部物品。")
            self.set_scene(target, "黑暗之城深处", "被台风刮进黑暗之城深处")
        self.after_special(actor, spec)


    def pay_costs(self, actor: Fighter, spec: dict[str, Any]) -> None:
        """出招要花的东西：太阳黑子爆、行星撞地球、伽马射线（达伽马不花）。"""
        effect = spec["effect"]
        if effect == "sunspot":
            actor.resources["星体能量"] -= 3
        if effect == "planet":
            actor.resources["超新星"] -= 1
            actor.resources["星体能量"] -= 3
        if effect == "gamma" and actor.name != "达伽马":
            actor.resources["超新星"] -= 1
            actor.resources["星体能量"] -= 5

    def taotie_heal(self, actor: Fighter, amount: int) -> None:
        """饕餮牙、燃烧饕餮牙吸到的体力：可以超过上限，超过了就多一条命（被华支睾吸虫寄生时不行）。"""
        if amount <= 0 or actor.defeated:
            return
        actor.hp += amount
        if "华支睾吸虫" in actor.parasites:           # 被华支睾吸虫寄生：体力不能超过上限，也不能加命
            actor.hp = min(int(actor.hp), int(actor.max_hp))
        if actor.hp > actor.max_hp:
            actor.lives_total += 1
            actor.lives_remaining += 1
            actor.hp = int(actor.max_hp)
            self._log(f"{self.label(actor)}突破上限，增加一条命。")
        self._emit("heal", side=actor.side, amount=amount, reason="饕餮牙", **self.vitals(actor))

    def air_strike(self, actor: Fighter, target: Fighter, spec: dict[str, Any], why: str,
                   shown: bool = False, finish: bool = True) -> None:
        """打空气（雨晨 2026-11-30）：吸血的招打不到对手时，对手什么都不受（不掉体力，不加特效）；出招的人照全额回血。
        要花的东西、用完以后的事（特技封喉）照常。出招的人这边的加成和幻影照算，暴击照常贼。
        shown：对手头上已经出过字了（防住了、无效、Miss），这里不再出 Miss。finish：要不要在这里处理“用完以后”。"""
        if not shown:
            self._emit("miss", side=target.side, skill=spec["name"])
        self._log(f"{self.label(actor)}的【{spec['name']}】{why}，打在空气上，照样吸血。")
        self.pay_costs(actor, spec)
        effect, base = spec["effect"], self.character_damage(actor, spec)
        reps = 1 if effect in {"laser", "xray"} else self.effect_repetitions(actor)

        def swing(count: int) -> int:                # 出招的人这边算出来的伤害；道威每一下都回
            full = 0
            for _ in range(count):
                amount = int(round(base * self.attack_multiplier(actor, spec))) if base > 0 else 0
                full += amount
                if actor.has_status("道威"):
                    self.heal(actor, self.drain_heal_amount(amount, 0, hit=False), "道威")
            return full

        if effect == "taotie_fang":
            self.taotie_heal(actor, self.drain_heal_amount(swing(2 * reps), 0, hit=False))
        elif effect == "ultimate_drain":
            full = int(target.max_hp * self.drain_ratio(actor))
            self.heal(actor, self.drain_heal_amount(full, 0, hit=False), "究极吸取", over_cap=True)
        else:
            swing(reps)
        if finish:
            self.after_special(actor, spec)

    LASER_SLEEP = "昏睡"                     # 激光能选的特效里，除了封八种属性，还有“昏睡 1 回合”

    def laser_seals(self, actor: Fighter, target: Fighter) -> None:
        """激光（雨晨）：出激光的人选三个特效，每个和对手贼一次，赢了就加上。
        能选的特效：封八种属性里的一种（封 3 回合），或者昏睡 1 回合（雨晨 2026-11-23 补的）。

        激光落在出招的人自己身上的两种情况：
        - 被平面镜弹回来：由拿镜子的人选三个特效，和出激光的人贼，赢了加在出激光的人身上（我定的，雨晨默认同意）；
        - 自己对自己用（雨晨 2026-11-23）：自己决定加不加、加哪几个（最多三个），不用贼，直接加上。
        """
        L, picked = self.label, []
        chooser, own = actor, False
        if actor is target:
            mirror = getattr(self, "_reflected_by", None)
            if mirror is None:
                own = True
            else:
                chooser = self.fighter(mirror)
                if chooser.defeated:
                    return
        label = lambda p: "昏睡 1 回合" if p == self.LASER_SLEEP else "封" + p       # noqa: E731
        for index in range(1, 4):
            options = [{"id": a, "name": "封" + a} for a in SEAL_BY_ATTRIBUTE if a not in picked]
            if self.LASER_SLEEP not in picked:
                options.append({"id": self.LASER_SLEEP, "name": "昏睡 1 回合"})
            if own:
                options.insert(0, {"id": "", "name": "不再加了"})
                reason = f"{L(actor)}对自己用激光：选第{index}个要加在自己身上的特效（最多 3 个，不用贼；不想加就选“不再加了”）"
            else:
                reason = (f"{L(actor)}的激光：{L(chooser) + '来' if chooser is not actor else ''}选第{index}个特效"
                          f"（一共选 3 个，每个贼一次，赢了就加上：封属性 3 回合，或者昏睡 1 回合）")
            value = self._decide("choose", side=chooser.side, options=options, reason=reason)["value"]
            if not value:
                break
            picked.append(value)
        if not picked:
            self._log(f"{L(actor)}的激光打在自己身上，什么特效也没加。")
            return
        self._log(f"{L(actor)}的激光要加：{'、'.join(label(p) for p in picked)}。")
        if own:
            for effect in picked:
                self._laser_apply(actor, target, effect)
            return
        # 雨晨 2026-11-19：选的属性正好是对面这回合还没打出来的那一招的属性，这一个不用贼，直接封住，对面那一招憋回去。
        live = self.pending_attributes(target.side) if chooser is actor and actor is not target else set()
        for effect in picked:
            if target.defeated:
                break
            if effect in live:
                self._log(f"{effect}正好是{L(target)}这回合那一招的属性：不用贼，直接封住。")
                self._laser_apply(actor, target, effect)
                continue
            question = f"{L(actor)}的激光能不能让对手昏睡" if effect == self.LASER_SLEEP else f"{L(actor)}的激光封不封得住{effect}"
            outcome = ({chooser.side: "昏睡 1 回合", target.side: "没睡着"} if effect == self.LASER_SLEEP
                       else {chooser.side: f"{effect}被封 3 回合", target.side: f"{effect}没封上"})
            if self._zei(chooser.side, target.side, "decisive", question, outcome) == chooser.side:
                self._laser_apply(actor, target, effect)

    def _laser_apply(self, actor: Fighter, target: Fighter, effect: str) -> None:
        if effect == self.LASER_SLEEP:
            self.apply_status(target, "昏睡", 1, actor.side)
        else:
            self.apply_status(target, SEAL_BY_ATTRIBUTE[effect], 3, actor.side)

    def dispel(self, actor: Fighter, target: Fighter) -> None:
        """通灵之手（雨晨）：消掉自己身上一个坏特效，或者对手身上一个好特效，用的人自己选。"""
        L, options = self.label, []
        for name, status in actor.statuses.items():
            if name not in SELF_BUFFS and name != "无敌" and not status.unremovable:
                options.append({"id": f"me:s:{name}", "name": f"消掉自己的{name}"})
        for name in actor.parasites:
            options.append({"id": f"me:p:{name}", "name": f"消掉自己身上的{name}"})
        if target is not actor and not target.defeated:
            for name in target.statuses:
                if name in SELF_BUFFS or name == "无敌":
                    options.append({"id": f"foe:s:{name}", "name": f"消掉对手的{name}"})
        if not options:
            self._log(f"{L(actor)}的通灵之手没有可以消的特效。")
            return
        choice = self._decide("choose", side=actor.side, options=options,
                              reason=f"{L(actor)}的通灵之手：消掉哪一个特效")["value"]
        who, kind, name = choice.split(":", 2)
        owner = actor if who == "me" else target
        if kind == "p":
            self.remove_parasite(owner, name, "通灵之手")
        elif owner.statuses.pop(name, None) is not None:
            self._emit("status_end", side=owner.side, name=name)
            self._log(f"{L(actor)}用通灵之手消掉了{L(owner)}的{name}。")

