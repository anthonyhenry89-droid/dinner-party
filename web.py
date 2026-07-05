"""Local web UI server for THE DINNER PARTY.

Stdlib only. Serves web/index.html plus a small JSON API; the engine and
LLM run server-side exactly as in the CLI game.

  python3 web.py                 then open http://127.0.0.1:8377
  python3 web.py --no-llm        canned dialogue, no Ollama needed

API (all responses: {"events": [...], "next": <feed index>, "state": {...}}):
  GET  /api/state?since=N        catch up on the event feed
  POST /api/new                  start a fresh episode
  POST /api/action {action, target?, line?}    Margaret's move
  POST /api/step                 advance one NPC turn (client polls while
                                 phase == "npc", so lines stream in one by one)
"""

import argparse
import json
import os
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from cast import COURSES, NPC_IDS, PERSONAS, PLAYER_BRIEF
from engine import Game
from game import take_npc_turn
from llm import LLM

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")

LOCK = threading.Lock()
SESSION = None
DEFAULTS = {}


class Session:
    """One episode plus the event feed the browser renders."""

    def __init__(self, rounds=10, seed=None, model="llama3:latest", enabled=True):
        self.game = Game(rounds=rounds, seed=seed)
        self.llm = LLM(model=model, enabled=enabled)
        ok, self.llm_msg = self.llm.check()
        self.feed = [{"type": "brief", "text": PLAYER_BRIEF, "llm": self.llm_msg}]
        self.queue = []
        self.complication = None
        self.phase = "player"
        self.start_round()

    def start_round(self):
        g = self.game
        g.round += 1
        self.feed.append({"type": "round", "round": g.round, "rounds": g.rounds})
        comp = g.draw_complication()
        self.complication = comp
        if comp:
            self.feed.append({"type": "complication", "text": comp["text"]})
            for n in g.apply_effects(comp["effects"]):
                self.feed.append({"type": "reveal", "text": n})
        if g.check_over():
            self.finish()
        else:
            self.phase = "player"

    def finish(self):
        self.phase = "over"
        self.feed.append({"type": "ending", "text": self.game.ending_text()})

    def player_action(self, body):
        if self.phase != "player":
            return
        g = self.game
        act = body.get("action")
        target = body.get("target")
        line = (body.get("line") or "").strip()
        if act not in {a for a, _ in g.player_actions()}:
            return
        if act == "smooth" and target not in NPC_IDS:
            return
        if act == "say" and not line:
            return
        g.last_player_line = ""
        before = len(g.transcript)
        notes = g.apply_player_action(act, target=target, line=line)
        if act == "say":
            self.feed.append({"type": "player_line", "text": line})
        elif len(g.transcript) > before:
            self.feed.append({"type": "narration",
                              "text": g.transcript[-1].lstrip("* ")})
        for n in notes:
            self.feed.append({"type": "reveal", "text": n})
        if g.check_over():
            self.finish()
            return
        self.queue = list(NPC_IDS)
        g.rng.shuffle(self.queue)
        self.phase = "npc"

    def step(self):
        if self.phase != "npc" or not self.queue:
            return
        g = self.game
        nid = self.queue.pop(0)
        option, line, notes = take_npc_turn(g, self.llm, nid, self.complication)
        self.feed.append({"type": "line", "who": nid,
                          "name": PERSONAS[nid]["name"],
                          "tag": option["id"].lower(), "text": line})
        for n in notes:
            self.feed.append({"type": "reveal", "text": n})
        if g.check_over():
            self.finish()
        elif not self.queue:
            if g.check_over(end_of_round=True):
                self.finish()
            else:
                self.start_round()

    def payload(self, since):
        g = self.game
        next_speaker = (PERSONAS[self.queue[0]]["name"]
                        if self.phase == "npc" and self.queue else None)
        state = {
            "phase": self.phase,
            "round": g.round, "rounds": g.rounds,
            "evening": g.evening,
            "course": g.course, "courses_total": len(COURSES),
            "llm": self.llm_msg,
            "next_speaker": next_speaker,
            "actions": ([{"id": a, "label": l} for a, l in g.player_actions()]
                        if self.phase == "player" else []),
            "targets": [{"id": n, "name": PERSONAS[n]["name"]} for n in NPC_IDS],
            "guests": [{
                "id": n,
                "name": PERSONAS[n]["name"],
                "tag": PERSONAS[n]["tag"],
                "composure": g.npcs[n]["composure"],
                "suspicion": g.npcs[n]["suspicion"],
                "exposed": g.secrets[PERSONAS[n]["secret"]]["exposed"],
            } for n in NPC_IDS],
        }
        since = max(0, min(since, len(self.feed)))
        return {"events": self.feed[since:], "next": len(self.feed),
                "state": state}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # keep the console quiet

    def _json(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _since(self):
        q = urllib.parse.urlparse(self.path).query
        vals = urllib.parse.parse_qs(q).get("since", ["0"])
        try:
            return int(vals[0])
        except ValueError:
            return 0

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/":
            try:
                with open(os.path.join(WEB_DIR, "index.html"), "rb") as f:
                    body = f.read()
            except OSError:
                self._json(500, {"error": "web/index.html missing"})
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/state":
            with LOCK:
                self._json(200, SESSION.payload(self._since()))
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        global SESSION
        path = urllib.parse.urlparse(self.path).path
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            body = {}
        with LOCK:
            if path == "/api/new":
                SESSION = Session(**DEFAULTS)
                self._json(200, SESSION.payload(0))
            elif path == "/api/action":
                SESSION.player_action(body)
                self._json(200, SESSION.payload(self._since()))
            elif path == "/api/step":
                SESSION.step()
                self._json(200, SESSION.payload(self._since()))
            else:
                self._json(404, {"error": "not found"})


def main():
    global SESSION, DEFAULTS
    ap = argparse.ArgumentParser(description="The Dinner Party web UI")
    ap.add_argument("--port", type=int,
                    default=int(os.environ.get("PORT", "8377")))
    ap.add_argument("--rounds", type=int, default=10)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--model", default="llama3:latest")
    ap.add_argument("--no-llm", action="store_true")
    args = ap.parse_args()

    DEFAULTS = {"rounds": args.rounds, "seed": args.seed,
                "model": args.model, "enabled": not args.no_llm}
    SESSION = Session(**DEFAULTS)

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print("The Dinner Party is served at http://127.0.0.1:%d" % args.port)
    print("(%s)" % SESSION.llm_msg)
    server.serve_forever()


if __name__ == "__main__":
    main()
