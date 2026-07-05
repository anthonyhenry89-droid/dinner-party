"""Deterministic rules engine for THE DINNER PARTY.

Owns all game state. The LLM never touches this module -- it only ever
sees a rendered summary and picks an action id from a menu built here.
"""

import random

from cast import (COMPLICATIONS, COURSES, ENDINGS, NPC_IDS, PERSONAS,
                  PLAYER_NAME, SECRETS)


def clamp(v, lo=0, hi=100):
    return max(lo, min(hi, v))


class Game:
    def __init__(self, rounds=10, seed=None):
        self.rng = random.Random(seed)
        self.rounds = rounds
        self.round = 0
        self.evening = 65          # party health, 0-100
        self.course = 0            # courses served so far
        self.over = False
        self.ending_key = None
        self.transcript = []       # rolling scene log fed to the LLM
        self.last_player_line = "" # Margaret's most recent free-text line
        self.last_action = {}      # nid -> last chosen action id (variety nudge)

        self.npcs = {}
        for nid in NPC_IDS:
            self.npcs[nid] = {
                "composure": 70,
                "suspicion": PERSONAS[nid]["start_suspicion"],
            }

        self.secrets = {sid: dict(s, exposed=False) for sid, s in SECRETS.items()}

        self.deck = list(COMPLICATIONS)
        self.rng.shuffle(self.deck)
        self.skip_next_complication = False

    # -- transcript ---------------------------------------------------------

    def log(self, line):
        self.transcript.append(line)

    def recent_transcript(self, n=10):
        return self.transcript[-n:]

    # -- effects ------------------------------------------------------------

    def apply_effects(self, effects, actor=None):
        """Apply an effects dict; return narration for any secrets it pops."""
        notes = []
        if not effects:
            return notes
        if "evening" in effects:
            self.evening = clamp(self.evening + effects["evening"])
        for key, table in (("composure", effects.get("composure")),
                           ("suspicion", effects.get("suspicion"))):
            if not table:
                continue
            for target, delta in table.items():
                ids = NPC_IDS if target == "all" else [actor if target == "self" else target]
                for nid in ids:
                    if nid in self.npcs:
                        self.npcs[nid][key] = clamp(self.npcs[nid][key] + delta)
        # Margaret's food secret pops when a sleuth hits 100 suspicion.
        for nid in ("susan", "roland"):
            if self.npcs[nid]["suspicion"] >= 100 and not self.secrets["food"]["exposed"]:
                notes.append(self.expose_secret("food", by=nid))
        return notes

    def expose_secret(self, sid, by=None):
        secret = self.secrets[sid]
        secret["exposed"] = True
        text = secret["reveal"]
        if by:
            text = "%s slams down the evidence. %s" % (PERSONAS[by]["name"], text)
        self.apply_effects(secret["effects"])
        self.log("* " + text)
        if sid == "palate":
            # A critic with no credibility is no longer a threat to the menu.
            self.npcs["roland"]["suspicion"] = 0
        return text

    # -- director -----------------------------------------------------------

    def draw_complication(self):
        """Rising chance per round; Margaret's kitchen trips can skip one."""
        if self.skip_next_complication:
            self.skip_next_complication = False
            return None
        if not self.deck:
            return None
        chance = 0.30 + 0.05 * self.round
        if self.rng.random() > chance:
            return None
        comp = self.deck.pop()
        self.log("* " + comp["text"])
        return comp

    # -- NPC turns ----------------------------------------------------------

    def npc_menu(self, nid, complication=None):
        """Build this NPC's contextual action menu."""
        p = PERSONAS[nid]
        menu = [
            {"id": "SAFE", "label": "Make harmless small talk",
             "effects": {"evening": 3}},
            {"id": "WANT", "label": p["want_label"],
             "effects": p["want_effects"]},
        ]
        target = self.rng.choice(list(p["jabs"].keys()))
        menu.append({
            "id": "JAB",
            "label": p["jabs"][target],
            "effects": {"evening": -2,
                        "composure": {target: -8, "self": 3}},
            "target": target,
        })
        own = self.secrets[p["secret"]]
        if not own["exposed"] and self.npcs[nid]["composure"] < 40:
            menu.append({
                "id": "CRACK",
                "label": ("You are rattled. Come dangerously close to "
                          "revealing your secret"),
                "effects": {"evening": -3},
            })
        if complication:
            menu.append({
                "id": "REACT",
                "label": "React to what just happened: %s" % complication["text"],
                "effects": {"evening": -1},
            })
        return menu

    def apply_npc_action(self, nid, option, line):
        """Resolve a chosen menu option. Returns narration strings."""
        p = PERSONAS[nid]
        self.last_action[nid] = option["id"]
        notes = self.apply_effects(option["effects"], actor=nid)
        if option["id"] == "CRACK":
            if self.npcs[nid]["composure"] < 20:
                notes.append(self.expose_secret(p["secret"]))
            else:
                # Near miss: the almost-confession is a relief valve.
                self.npcs[nid]["composure"] = clamp(self.npcs[nid]["composure"] + 12)
        self.log('%s (%s): "%s"' % (p["name"], option["id"].lower(), line))
        return notes

    # -- player turns ---------------------------------------------------------

    def player_actions(self):
        """Margaret's menu. Returns list of (id, label)."""
        acts = [
            ("room", "Work the room (soothe the whole table)"),
        ]
        if self.course < len(COURSES):
            acts.append(("serve", "Serve the next course -- %s" % COURSES[self.course]))
        acts.append(("smooth", "Smooth someone over (pick a guest)"))
        acts.append(("kitchen", "Slip into the kitchen and hide evidence"))
        acts.append(("toast", "Raise a toast to the whole table"))
        acts.append(("say", "Say something (free line -- the guests will react)"))
        return acts

    def apply_player_action(self, act, target=None, line=None):
        """Resolve Margaret's action. Returns narration strings."""
        notes = []
        if act == "room":
            notes += self.apply_effects({"evening": 6, "composure": {"all": 3}})
            self.log("* Margaret works the room, refilling glasses and morale.")
        elif act == "serve":
            dish = COURSES[self.course]
            self.course += 1
            self.log("* Margaret serves %s." % dish)
            notes += self.apply_effects(
                {"evening": 5, "suspicion": {"susan": 8, "roland": 8}})
        elif act == "smooth":
            name = PERSONAS[target]["name"]
            self.log("* Margaret takes %s aside for a quiet word." % name)
            notes += self.apply_effects(
                {"composure": {target: 12}, "suspicion": {target: -12}})
        elif act == "kitchen":
            self.skip_next_complication = True
            self.log("* Margaret vanishes into the kitchen. Bags rustle. A "
                     "lid clicks shut somewhere.")
            notes += self.apply_effects(
                {"evening": -2, "suspicion": {"susan": -8, "roland": -8}})
        elif act == "toast":
            self.log("* Margaret raises a toast to friendship, to the "
                     "neighborhood, to nights like this.")
            notes += self.apply_effects(
                {"evening": 8, "composure": {"barry": -5}})
        elif act == "say":
            self.last_player_line = line or ""
            if line:
                self.log('Margaret: "%s"' % line)
        return notes

    # -- status & endings -----------------------------------------------------

    def suspicion_phrase(self, nid):
        s = self.npcs[nid]["suspicion"]
        name = PERSONAS[nid]["name"].split()[0]
        if s >= 80: return "%s is one clue from a citizen's arrest" % name
        if s >= 60: return "%s is openly auditing the plates" % name
        if s >= 40: return "%s keeps sniffing things" % name
        return None

    def composure_phrase(self, nid):
        c = self.npcs[nid]["composure"]
        name = PERSONAS[nid]["name"].split()[0]
        if c < 20: return "%s is about to break" % name
        if c < 40: return "%s is fraying" % name
        return None

    def status_lines(self):
        bar = "#" * (self.evening // 10) + "-" * (10 - self.evening // 10)
        lines = ["Evening: [%s] %d/100    Courses served: %d/%d" %
                 (bar, self.evening, self.course, len(COURSES))]
        watch = [p for p in (self.suspicion_phrase(n) for n in ("susan", "roland")) if p]
        frays = [p for p in (self.composure_phrase(n) for n in NPC_IDS) if p]
        if watch: lines.append("Watch: " + "; ".join(watch) + ".")
        if frays: lines.append("Nerves: " + "; ".join(frays) + ".")
        return lines

    def check_over(self, end_of_round=False):
        if self.evening <= 0:
            self.over = True
            self.ending_key = "collapse"
        elif end_of_round and self.round >= self.rounds:
            self.over = True
            if self.evening >= 70: self.ending_key = "triumph"
            elif self.evening >= 40: self.ending_key = "survived"
            else: self.ending_key = "disaster"
        return self.over

    def ending_text(self):
        text = ENDINGS[self.ending_key]
        if self.secrets["food"]["exposed"]:
            text += ENDINGS["exposed_suffix"]
        exposed = [s["desc"] for s in self.secrets.values() if s["exposed"]]
        tally = ["", "Tonight's damage:"]
        if exposed:
            tally += ["  - " + d for d in exposed]
        else:
            tally.append("  - Every secret at the table survived. Somehow.")
        tally.append("  - Final evening score: %d/100 after %d rounds; courses served: %d of 6." %
                     (self.evening, self.round, self.course))
        return text + "\n" + "\n".join(tally)
