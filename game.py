"""THE DINNER PARTY -- a six-character comedy engine with a local LLM cast.

The loop: every round the night escalates (complications, restless guests),
one guest corners Margaret with a direct question, and YOU type her answer.
The guest reacts in character and privately judges the reply.

Usage:
  python3 game.py                 play in the terminal (needs Ollama)
  python3 game.py --demo          watch an autopiloted episode
  python3 game.py --no-llm        canned dialogue (no Ollama)
  python3 game.py --rounds 6      shorter episode
  python3 game.py --seed 42       reproducible complications
"""

import argparse

from cast import COURSES, NPC_IDS, PERSONAS, PLAYER_BRIEF, SCENARIO_TITLE
from engine import Game
from llm import LLM

VERDICTS = ("satisfied", "unconvinced", "offended")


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
                       "never state it outright): %s" % secret["desc"])
    return (
        "You are playing %s, %s, a character in an improvised comedy scene "
        "at a tense suburban dinner party hosted by Margaret.\n"
        "YOUR WANT: %s\n"
        "YOUR VOICE: %s\n"
        "STYLE: modern, casual sitcom dialogue -- contractions, everyday "
        "words, one short punchy line. No flowery, poetic, or old-fashioned "
        "phrasing unless YOUR VOICE specifically calls for it.\n"
        "%s\n"
        "Always reply with ONLY valid JSON in exactly the format the task asks "
        "for -- no other text."
        % (p["name"], p["tag"], p["want"], p["voice"], secret_rule))


def scene_summary(game):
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
    return lines


def menu_prompt(nid, game, menu):
    lines = scene_summary(game)
    if game.last_player_line:
        lines.append('Margaret (the host) just said: "%s"' % game.last_player_line)
    lines.append("YOUR ACTION MENU:")
    for opt in menu:
        lines.append("- %s: %s" % (opt["id"], opt["label"]))
    prev = game.last_action.get(nid)
    if prev:
        lines.append("Your previous action was %s -- prefer a different "
                     "one this time." % prev)
    lines.append('Pick exactly one action id. Keep your spoken line UNDER '
                 '25 WORDS. Reply with ONLY JSON: '
                 '{"action": "<ACTION_ID>", "line": "<what you say aloud>"}')
    return "\n".join(lines)


def address_prompt(nid, game):
    lines = scene_summary(game)
    lines.append("It's your moment. Turn to MARGARET, the host, and say ONE "
                 "line directly TO HER -- a question, a demand, or a pointed "
                 "remark she has to answer. Push YOUR WANT.")
    if nid in ("susan", "roland") and game.npcs[nid]["suspicion"] >= 40:
        lines.append("You are increasingly sure something is off about this "
                     "dinner. Press her about the food.")
    if game.npcs[nid]["composure"] < 40:
        lines.append("You are rattled tonight. Let it show.")
    lines.append('UNDER 25 WORDS, in character, aiming for funny. Reply with '
                 'ONLY JSON: {"line": "<what you say to Margaret>"}')
    return "\n".join(lines)


def react_prompt(nid, game, question, reply):
    lines = scene_summary(game)
    lines.append('You just said to Margaret: "%s"' % question)
    lines.append('Margaret answered you: "%s"' % reply)
    lines.append("React to her answer with ONE spoken line (under 25 words, "
                 "in character), then privately judge the answer:")
    lines.append('- "satisfied": she charmed you, flattered you, or gave you '
                 'what you wanted')
    lines.append('- "unconvinced": evasive, weird, or a non-answer')
    lines.append('- "offended": she insulted you or made things worse')
    lines.append('Reply with ONLY JSON: {"line": "<your reaction>", '
                 '"verdict": "satisfied" | "unconvinced" | "offended"}')
    return "\n".join(lines)


# -- character turns ---------------------------------------------------------

def take_npc_turn(game, llm, nid, complication):
    """One menu-based side turn. Returns (option, line, reveal notes)."""
    p = PERSONAS[nid]
    menu = game.npc_menu(nid, complication)
    by_id = {o["id"]: o for o in menu}
    reply = llm.npc_turn(persona_system(nid, game),
                         menu_prompt(nid, game, menu),
                         set(by_id))
    if reply is None:  # canned fallback keeps the show running
        aid = game.rng.choice([o["id"] for o in menu])
        pool = p["canned"].get(aid) or p["canned"]["SAFE"]
        reply = {"action": aid, "line": game.rng.choice(pool)}
    option = by_id[reply["action"]]
    notes = game.apply_npc_action(nid, option, reply["line"])
    return option, reply["line"], notes


def npc_address(game, llm, nid):
    """A guest corners Margaret. Returns the line they say to her."""
    p = PERSONAS[nid]
    reply = llm.chat_json(persona_system(nid, game), address_prompt(nid, game))
    line = ""
    if reply:
        line = LLM.clean_line(reply.get("line", ""))
    if not line:
        line = game.rng.choice(p["canned"]["WANT"])
    game.log('%s (to Margaret): "%s"' % (p["name"], line))
    return line


def npc_react(game, llm, nid, question, margaret_reply):
    """The interrogator reacts to Margaret's typed answer and judges it.

    Returns (line, verdict, reveal notes).
    """
    p = PERSONAS[nid]
    reply = llm.chat_json(persona_system(nid, game),
                          react_prompt(nid, game, question, margaret_reply))
    line, verdict = "", ""
    if reply:
        line = LLM.clean_line(reply.get("line", ""))
        verdict = str(reply.get("verdict", "")).strip().lower()
    if verdict not in VERDICTS:
        verdict = game.rng.choice(("unconvinced", "unconvinced", "satisfied"))
    if not line:
        line = game.rng.choice(p["canned"]["SAFE"])
    notes = game.apply_reaction(nid, verdict)
    game.log('%s (%s): "%s"' % (p["name"], verdict, line))
    return line, verdict, notes


def side_turns(game, llm, complication, exclude, count=2):
    """A couple of other guests keep the table alive. Yields printables."""
    order = [n for n in NPC_IDS if n != exclude]
    game.rng.shuffle(order)
    for nid in order[:count]:
        if game.over:
            return
        option, line, notes = take_npc_turn(game, llm, nid, complication)
        yield nid, option, line, notes
        game.check_over()


# -- CLI ----------------------------------------------------------------------

DEMO_REPLIES = [
    "Everything tonight is from a tiny farm upstate. Very exclusive. You wouldn't have heard of it.",
    "A hostess never reveals her methods, sweetie.",
    "Barry, tell everyone about the yacht. People love the yacht.",
    "More wine? I find questions go down so much easier with wine.",
    "What a fun question. I'm going to cherish it instead of answering it.",
    "You know what this conversation needs? Candles. More candles.",
]


def player_reply(game, autopilot, nid):
    """Get Margaret's response to being cornered.

    Returns ("say", text) or (action_id, None) for a physical dodge.
    """
    acts = game.player_actions()
    if autopilot:
        if game.course < len(COURSES) and game.round % 2 == 0:
            return "serve", None
        return "say", DEMO_REPLIES[game.round % len(DEMO_REPLIES)]
    name = PERSONAS[nid]["name"]
    print("\n%s is waiting for your answer. Type your reply, or dodge with:" % name)
    for aid, label in acts:
        print("  /%s -- %s" % (aid, label))
    while True:
        raw = input("Margaret: ").strip()
        if raw.startswith("/"):
            aid = raw[1:].split()[0].lower() if len(raw) > 1 else ""
            if aid in {a for a, _ in acts}:
                return aid, None
            print("Commands: " + ", ".join("/" + a for a, _ in acts))
        elif raw:
            return "say", raw.rstrip('"')


def print_notes(notes):
    for n in notes:
        print("\n  !! %s\n" % n)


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

            note = game.tick_hunger()
            if note:
                print("\n  ** %s **" % note)
            comp = game.draw_complication()
            if comp:
                print("\n  ** %s **\n" % comp["text"])
                print_notes(game.apply_effects(comp["effects"]))
            if game.check_over():
                break

            nid = game.pick_interrogator()
            q = npc_address(game, llm, nid)
            print('\n  %s (to you): "%s"' % (PERSONAS[nid]["name"], q))

            act, text = player_reply(game, args.demo, nid)
            if act == "say":
                game.apply_player_action("say", line=text)
                if args.demo:
                    print('  Margaret: "%s"' % text)
                rline, verdict, notes = npc_react(game, llm, nid, q, text)
                print('  %s (%s): "%s"' % (PERSONAS[nid]["name"], verdict, rline))
                print_notes(notes)
            else:
                print_notes(game.apply_player_action(act))
                print("  " + game.transcript[-1].lstrip("* "))
                print_notes(game.apply_dodge(nid))
                print("  (%s notices the dodge.)" % PERSONAS[nid]["name"])

            if not game.check_over():
                for snid, option, line, notes in side_turns(game, llm, comp, nid):
                    print('  %s: "%s"' % (PERSONAS[snid]["name"], line))
                    print_notes(notes)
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
