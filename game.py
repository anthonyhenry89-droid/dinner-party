"""THE DINNER PARTY -- a six-character comedy engine with a local LLM cast.

Usage:
  python3 game.py                 play (needs Ollama running)
  python3 game.py --demo          watch an autopiloted episode
  python3 game.py --no-llm        run with canned dialogue (no Ollama)
  python3 game.py --rounds 6      shorter episode
  python3 game.py --seed 42       reproducible complications
"""

import argparse
import sys

from cast import COURSES, NPC_IDS, PERSONAS, PLAYER_BRIEF, SCENARIO_TITLE
from engine import Game
from llm import LLM


def mood_word(evening):
    if evening >= 75: return "warm, almost suspiciously pleasant"
    if evening >= 55: return "holding together"
    if evening >= 35: return "strained; cutlery sounds very loud"
    if evening > 0:   return "one wrong word from collapse"
    return "over"


# -- prompt building ---------------------------------------------------------

def persona_system(nid, game):
    p = PERSONAS[nid]
    secret = game.secrets[p["secret"]]
    if secret["exposed"]:
        secret_rule = ("YOUR SECRET IS OUT -- everyone now knows: %s "
                       "Play the fallout. Deflect, spin, or lean in." % secret["desc"])
    else:
        secret_rule = ("YOUR SECRET (guard it; let it warp your behavior, but "
                       "never state it outright unless your chosen action is "
                       "CRACK): %s" % secret["desc"])
    return (
        "You are playing %s, %s, a character in an improvised comedy scene "
        "at a tense suburban dinner party hosted by Margaret.\n"
        "YOUR WANT: %s\n"
        "YOUR VOICE: %s\n"
        "STYLE: modern, casual sitcom dialogue -- contractions, everyday "
        "words, one short punchy line. No flowery, poetic, or old-fashioned "
        "phrasing unless YOUR VOICE specifically calls for it.\n"
        "%s\n"
        "You will get the scene so far and a menu of actions. Reply with ONLY "
        "valid JSON, nothing else:\n"
        '{"action": "<ACTION_ID from the menu>", "line": "<one spoken line, '
        'max 25 words, in character, aiming for funny>"}'
        % (p["name"], p["tag"], p["want"], p["voice"], secret_rule))


def scene_prompt(nid, game, menu):
    lines = ["ROUND %d of %d. The evening feels %s."
             % (game.round, game.rounds, mood_word(game.evening))]
    if game.course == 0:
        lines.append("FACTS: no food has been served yet -- only drinks and "
                     "a suspicious absence of kitchen smells.")
    else:
        lines.append("FACTS: %d course(s) served. The current course is %s."
                     % (game.course, COURSES[game.course - 1]))
    recent = game.recent_transcript(10)
    if recent:
        lines.append("THE SCENE SO FAR (most recent last):")
        lines += recent
    if game.last_player_line:
        lines.append('Margaret (the host) just said: "%s"' % game.last_player_line)
    lines.append("YOUR ACTION MENU:")
    for opt in menu:
        lines.append("- %s: %s" % (opt["id"], opt["label"]))
    prev = game.last_action.get(nid)
    if prev:
        lines.append("Your previous action was %s -- prefer a different "
                     "one this time." % prev)
    lines.append("Pick exactly one action id from the menu. Keep your spoken "
                 "line UNDER 25 WORDS -- one punchy sentence beats a speech.")
    return "\n".join(lines)


# -- one round ---------------------------------------------------------------

def take_npc_turn(game, llm, nid, complication):
    """One character's turn: build menu, ask the LLM, resolve.

    Returns (chosen option, spoken line, list of reveal narrations).
    Shared by the CLI loop and the web server.
    """
    p = PERSONAS[nid]
    menu = game.npc_menu(nid, complication)
    by_id = {o["id"]: o for o in menu}
    reply = llm.npc_turn(persona_system(nid, game),
                         scene_prompt(nid, game, menu),
                         set(by_id))
    if reply is None:  # canned fallback keeps the show running
        aid = game.rng.choice([o["id"] for o in menu])
        pool = p["canned"].get(aid) or p["canned"]["SAFE"]
        reply = {"action": aid, "line": game.rng.choice(pool)}
    option = by_id[reply["action"]]
    notes = game.apply_npc_action(nid, option, reply["line"])
    return option, reply["line"], notes


def npc_round(game, llm, complication):
    order = list(NPC_IDS)
    game.rng.shuffle(order)
    for nid in order:
        if game.over:
            break
        option, line, notes = take_npc_turn(game, llm, nid, complication)
        print('  %s %s: "%s"' % (stage_note(option), PERSONAS[nid]["name"], line))
        for n in notes:
            print("\n  !! %s\n" % n)
        game.check_over()


def stage_note(option):
    return {"SAFE": "   ", "WANT": "[>]", "JAB": "[x]",
            "CRACK": "[!]", "REACT": "[~]"}.get(option["id"], "   ")


# -- player turn ---------------------------------------------------------------

def player_turn(game, autopilot):
    acts = game.player_actions()
    if autopilot:
        act, target, line = autopilot_choice(game)
    else:
        print("\nYour move, Margaret:")
        for i, (_, label) in enumerate(acts, 1):
            print("  %d. %s" % (i, label))
        act = acts[ask_int(len(acts)) - 1][0]
        target, line = None, None
        if act == "smooth":
            print("Who needs handling?")
            for i, nid in enumerate(NPC_IDS, 1):
                print("  %d. %s" % (i, PERSONAS[nid]["name"]))
            target = NPC_IDS[ask_int(len(NPC_IDS)) - 1]
        elif act == "say":
            line = input('Margaret says: "').strip().rstrip('"')
    game.last_player_line = ""  # a fresh action supersedes last round's line
    before = len(game.transcript)
    notes = game.apply_player_action(act, target=target, line=line)
    if len(game.transcript) > before:
        print("  " + game.transcript[-1].lstrip("* "))
    for n in notes:
        print("\n  !! %s\n" % n)


def ask_int(n):
    while True:
        raw = input("> ").strip()
        if raw.isdigit() and 1 <= int(raw) <= n:
            return int(raw)
        print("Pick 1-%d." % n)


def autopilot_choice(game):
    """Demo-mode Margaret: plays sensibly enough to exercise everything."""
    hot = max(("susan", "roland"), key=lambda n: game.npcs[n]["suspicion"])
    if game.npcs[hot]["suspicion"] >= 60:
        return "smooth", hot, None
    if game.round == 2:
        return "say", None, "So! Has everyone heard about the new roundabout?"
    if game.round == 5:
        return "say", None, "Barry, why don't you tell everyone about your yacht?"
    if game.course < len(COURSES) and game.round % 2 == 0:
        return "serve", None, None
    fraying = [n for n in NPC_IDS if game.npcs[n]["composure"] < 25]
    if fraying:
        return "smooth", fraying[0], None
    return "room", None, None


# -- main ---------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=SCENARIO_TITLE)
    ap.add_argument("--rounds", type=int, default=10)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--model", default="llama3:latest")
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--demo", action="store_true",
                    help="autopilot the player for a full episode")
    args = ap.parse_args()

    llm = LLM(model=args.model, enabled=not args.no_llm)
    ok, msg = llm.check()
    game = Game(rounds=args.rounds, seed=args.seed)

    print("=" * 62)
    print(SCENARIO_TITLE.center(62))
    print("=" * 62)
    print("\n" + PLAYER_BRIEF + "\n")
    print("(%s)" % msg)
    print("\nAt the table: " + ", ".join(
        "%s (%s)" % (PERSONAS[n]["name"], PERSONAS[n]["tag"]) for n in NPC_IDS))

    try:
        while not game.over:
            game.round += 1
            print("\n" + "-" * 62)
            print("ROUND %d of %d" % (game.round, game.rounds))
            for line in game.status_lines():
                print(line)
            print("-" * 62)

            comp = game.draw_complication()
            if comp:
                print("\n  ** %s **\n" % comp["text"])
                for n in game.apply_effects(comp["effects"]):
                    print("\n  !! %s\n" % n)

            if not game.check_over():
                player_turn(game, autopilot=args.demo)
            if not game.check_over():
                npc_round(game, llm, comp)
            game.check_over(end_of_round=True)
    except (KeyboardInterrupt, EOFError):
        print("\n\nMargaret feigns a gas leak. Everyone goes home.")
        game.over = True
        game.ending_key = game.ending_key or "collapse"

    print("\n" + "=" * 62)
    print(game.ending_text())
    print("=" * 62)


if __name__ == "__main__":
    main()
