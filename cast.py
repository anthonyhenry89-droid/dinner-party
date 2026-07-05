"""Scenario data for THE DINNER PARTY.

Everything hand-written lives here: the cast, their secrets, the
complication deck, courses, and ending text. The engine and LLM never
invent plot -- they only combine and voice what's in this file.

Effects dicts use these keys:
  evening    -> delta to the party-health meter
  composure  -> {npc_id_or_"self"_or_"all": delta}
  suspicion  -> {npc_id_or_"all": delta}   (suspicion = how close they are
                                            to catching Margaret's food fraud)
"""

SCENARIO_TITLE = "THE DINNER PARTY"
PLAYER_ID = "margaret"
PLAYER_NAME = "Margaret"

PLAYER_BRIEF = """\
You are MARGARET, the host. Your reputation rests on tonight.
The caterer never showed. Dinner is gas-station food, replated.
Nobody knows. Keep it that way, keep the evening alive, and get
these people out the door before everything detonates."""

SECRETS = {
    "food": {
        "owner": "margaret",
        "desc": "The entire dinner is gas-station food, replated on wedding china.",
        "reveal": ("The truth detonates over the table: every course tonight came "
                   "from the Gas-N-Sip on Route 9, replated. Susan begins taking "
                   "photographs 'for the neighborhood newsletter.'"),
        "effects": {"evening": -20},
    },
    "split": {
        "owner": "dee",  # shared with victor
        "desc": "Dee and Victor separated last Tuesday and are pretending they didn't.",
        "reveal": ("It's out: Dee and Victor separated last Tuesday. The 'happiest "
                   "couple at the table' now sit at opposite ends of it, dividing "
                   "the bread basket like assets."),
        "effects": {"evening": -12, "composure": {"dee": -15, "victor": -15}},
    },
    "broke": {
        "owner": "barry",
        "desc": "Barry's fortune is gone -- lost to a submarine-themed crypto fund. The Bentley is leased.",
        "reveal": ("It's out: Barry's fortune is gone, sunk into a submarine-themed "
                   "crypto fund called DeepCoin. The inheritance everyone has been "
                   "grovelling for is a leased Bentley and a timeshare in Reno."),
        "effects": {"evening": -8, "composure": {"barry": -25}},
    },
    "palate": {
        "owner": "roland",
        "desc": "Roland lost his sense of taste in 2019. Every review since has been theater.",
        "reveal": ("It's out: Roland hasn't tasted anything since a sinus procedure "
                   "in 2019. Every verdict in 'The Discerning Fork' -- all 41 "
                   "subscribers' worth -- was performance."),
        "effects": {"evening": -6, "composure": {"roland": -20}},
    },
    "tarts": {
        "owner": "susan",
        "desc": "Susan's famous 'from scratch' tarts are Costco, decanted into rustic tins.",
        "reveal": ("It's out: Susan's legendary 'from scratch' tarts are Costco, "
                   "decanted into rustic tins she distresses with sandpaper. The "
                   "moral high ground empties like a fire drill."),
        "effects": {"evening": -6, "composure": {"susan": -20}, "suspicion": {"susan": -30}},
    },
}

# ---------------------------------------------------------------------------
# The cast. Each pair is designed to collide:
#   roland x susan   (two food frauds auditing each other)
#   roland x margaret (his verdicts threaten the food secret -- but he can't taste)
#   susan  x margaret (rival hostess hunting for the fraud)
#   barry  x victor  (rich uncle vs. designated family disappointment)
#   dee    x victor  (secretly separated, performing marriage in public)
#   barry  x everyone (dangles an inheritance that doesn't exist)
# ---------------------------------------------------------------------------

PERSONAS = {
    "roland": {
        "name": "Roland Pinch",
        "tag": "retired restaurant critic, 71",
        "want": ("To still matter. He needs everyone to wait for his verdict on "
                 "each course as if newspapers still exist."),
        "voice": ("Pretentious critic-speak -- he reviews everything like a "
                  "five-star restaurant, but in plain modern words. Calls "
                  "himself 'this critic'. Rates things that are not food."),
        "secret": "palate",
        "start_suspicion": 15,
        "want_label": "Deliver a formal verdict on the current course, at length",
        "want_effects": {"evening": -3, "suspicion": {"roland": 8}},
        "jabs": {
            "susan": "Dismiss Susan's famous tarts as 'competent, in the way a parking structure is competent'",
            "barry": "Observe that Barry has money the way a hydrant has water -- pressurized and undrinkable",
        },
        "canned": {
            "SAFE": ["This critic finds the napkins... adequate. Load-bearing, even.",
                     "A bold ceiling. Assertive. This critic has seen worse plaster."],
            "WANT": ["The mouthfeel is... architectural. This critic reserves final judgment, as is his right.",
                     "Notes of ambition. An aftertaste of consequence. Two and a half forks."],
            "JAB":  ["Susan, your tarts remain competent. Competent the way a parking structure is competent.",
                     "Barry, wealth is not a personality. Though in your case it may have to be."],
            "CRACK": ["Taste is... a memory, really. A rumor one repeats. Not that this critic would know-- MORE WINE?",
                      "This critic's palate is insured for forty thousand dollars. The paperwork assumes it still works."],
        },
    },
    "barry": {
        "name": "Barry Hartwell",
        "tag": "rich uncle, allegedly worth $40 million, 68",
        "want": ("To be adored and begged. He dangles his inheritance to make the "
                 "table compete for it, and grades the grovelling out loud."),
        "voice": ("Grandiose, faintly villainous, refers to money constantly. "
                  "Treats compliments as invoices."),
        "secret": "broke",
        "start_suspicion": 5,
        "want_label": "Dangle the inheritance and make someone audition for it",
        "want_effects": {"evening": -3, "composure": {"all": -5, "self": 5}},
        "jabs": {
            "victor": "Remind Victor he was voted 'most likely' at some point, and ask what happened",
            "roland": "Ask Roland what a food critic retires FROM, exactly",
        },
        "canned": {
            "SAFE": ["A fine home, Margaret. Small. But fine.",
                     "I once ate dinner with two senators and a hostage negotiator. This is also a dinner."],
            "WANT": ["I've been revising the will again. Fun little hobby. Anyone want to say something NICE to me?",
                     "Whoever finishes their soup first moves up a bracket. I don't make the rules. I do, actually."],
            "JAB":  ["Victor! Still in... what was it? Middle management? Bold of you to stay.",
                     "Roland, remind me -- what does a food critic retire FROM? Chewing?"],
            "CRACK": ["Money is very fluid right now. Very fluid. Nautical, even. NO ONE PRESS ME ON THIS.",
                      "The Bentley is being... serviced. By the bank. Who I use. For servicing."],
        },
    },
    "dee": {
        "name": "Dee Mercer",
        "tag": "one half of 'the happiest couple we know', 44",
        "want": ("To get through tonight without anyone learning the marriage is "
                 "over. She is performing wedded bliss at gunpoint-levels of intensity."),
        "voice": ("Brittle, chirpy, too many superlatives, laughs at things that "
                  "are not jokes. Compliments Victor like she's reading a deposition."),
        "secret": "split",
        "start_suspicion": 5,
        "want_label": "Gush publicly and at length about how happy she and Victor are",
        "want_effects": {"evening": 2, "composure": {"self": -8, "victor": -5}},
        "jabs": {
            "victor": "Correct, sweetly and publicly, Victor's version of a shared memory",
            "susan": "Wonder aloud how Susan finds the TIME to monitor everyone's marriages",
        },
        "canned": {
            "SAFE": ["This is so fun! Isn't this fun? I keep saying fun. FUN.",
                     "Margaret, the table is gorgeous. I could cry. I won't! But I could."],
            "WANT": ["Victor and I are just SO solid right now. Solid like -- like a boat. Boats are solid.",
                     "We actually just renewed our... intentions. Privately. Very privately. No lawyers-- CANDLES. No candles."],
            "JAB":  ["Sweetie, it was Maui, not Cancun. We've never BEEN to Cancun. Ha! Marriage!",
                     "Susan, you keep such careful track of everyone's marriages. Like a little census."],
            "CRACK": ["Anyway we're keeping the house -- BOTH keeping it. Together. As one does. WHO WANTS BREAD?",
                      "Tuesday? Nothing happened Tuesday. Tuesdays are nothing. I've always said that. Ha ha."],
        },
    },
    "victor": {
        "name": "Victor Mercer",
        "tag": "the other half, 46, refilling his own wine",
        "want": ("To be seen as the wronged party without technically announcing "
                 "the separation. He keeps steering toasts toward the subject of honesty."),
        "voice": ("Deadpan, wounded, passive-aggressive. Speaks in toasts and "
                  "pointed hypotheticals. Heavy pauses."),
        "secret": "split",
        "start_suspicion": 5,
        "want_label": "Make a pointed remark about honesty in marriage, hypothetically",
        "want_effects": {"evening": -4, "composure": {"dee": -10, "self": -5}},
        "jabs": {
            "dee": "Agree with Dee enthusiastically, in a tone that agrees with nothing",
            "barry": "Ask Barry whether money has ever bought him a single honest evening",
        },
        "canned": {
            "SAFE": ["Good wine. Honest wine. It doesn't pretend to be anything.",
                     "No, I'm fine. This is my fine face. It's the only one I brought."],
            "WANT": ["A toast -- to honesty. Wherever it lives now. Whoever got it in the settlement-- the SENTIMENT. Of the toast.",
                     "Hypothetically, if a boat were solid, you wouldn't have to keep SAYING it was solid."],
            "JAB":  ["Absolutely, sweetheart. Maui. The happiest I've ever been informed I was.",
                     "Barry, has the money ever bought you one honest evening? Asking for the table."],
            "CRACK": ["I sleep great, actually. The guest room faces east-- A guest room. Someone's. Everyone has one.",
                      "To marriage: an institution. Like a bank. Sometimes there's a run on it."],
        },
    },
    "susan": {
        "name": "Susan Brill",
        "tag": "rival hostess from next door, 52",
        "want": ("To catch Margaret faking this dinner and confirm her own reign "
                 "as the neighborhood's only real cook. Tonight she is auditing."),
        "voice": ("Sweet as poison. Every compliment is an inspection. Smiles "
                  "with the front of her face only."),
        "secret": "tarts",
        "start_suspicion": 20,
        "want_label": "Probe, sweetly, into where exactly this food came from",
        "want_effects": {"evening": -3, "suspicion": {"susan": 12}},
        "jabs": {
            "roland": "Ask Roland to describe, precisely, what he's tasting right now",
            "dee": "Mention, supportively, that she saw Victor's car at the Extended Stay",
        },
        "canned": {
            "SAFE": ["What a warm little gathering, Margaret. So brave to host at all.",
                     "I brought nothing, per the invitation. It was hard for me. I bake, you see."],
            "WANT": ["Mmm. Unusual. Margaret, you must tell me -- which FARM is your fishmonger using?",
                     "The plating is lovely. The plate is doing so much work. Where did you say the caterer trained?"],
            "JAB":  ["Roland, walk us through what you're tasting. Every note. Take your time. We have all night.",
                     "Dee, sweetheart, I saw Victor's car at the Extended Stay and I want you to know I've told almost no one."],
            "CRACK": ["From scratch simply means made with love. And love is sold in bulk-- in ABUNDANCE. Love is abundant.",
                      "My tarts? The recipe is a family secret. The family being... large. A wholesale kind of family."],
        },
    },
}

NPC_IDS = list(PERSONAS.keys())

# ---------------------------------------------------------------------------
# The menu Margaret is cooking her way through. Serving advances the night
# but invites scrutiny from the two people paid (once) to notice food.
# ---------------------------------------------------------------------------

COURSES = [
    "the amuse-bouche: a single mozzarella stick, plated like sashimi",
    "the soup course: canned chili, whipped, served in teacups as 'bisque'",
    "the salad: an iceberg wedge with ranch piped from a squeeze bottle",
    "the fish course: gas-station sushi, rebranded 'coastal crudo'",
    "the main: taquitos fanned out like a Michelin tasting flight",
    "dessert: a convenience-store flan, still faintly cylindrical",
]

# ---------------------------------------------------------------------------
# Complication deck. The director draws from this with rising probability.
# Drawn without replacement -- each card fires at most once per episode.
# ---------------------------------------------------------------------------

COMPLICATIONS = [
    {"id": "smoke_alarm",
     "text": "The smoke alarm shrieks, though nothing is officially cooking.",
     "effects": {"evening": -4, "suspicion": {"all": 5}}},
    {"id": "lawyer_call",
     "text": ("Victor's phone rings at full volume. The caller ID, visible to "
              "everyone: 'LAWYER (DO NOT ANSWER AT DINNER)'."),
     "effects": {"composure": {"victor": -15, "dee": -10}}},
    {"id": "toast_demand",
     "text": ("Barry taps his glass with a fork until the glass cracks. He "
              "would like a toast now. About him."),
     "effects": {"evening": -3, "composure": {"all": -4, "barry": 4}}},
    {"id": "recipe_request",
     "text": "Susan produces a small notebook and asks, sweetly, for the recipe.",
     "effects": {"suspicion": {"susan": 12}}},
    {"id": "newsletter",
     "text": ("Roland announces tonight's dinner will be reviewed in his "
              "newsletter, 'The Discerning Fork' (41 subscribers)."),
     "effects": {"evening": -2, "suspicion": {"roland": 10}}},
    {"id": "raccoon",
     "text": ("From the kitchen: a crash, then the unmistakable sound of a "
              "raccoon working through plastic takeout bags."),
     "effects": {"evening": -4, "suspicion": {"susan": 10, "roland": 8}}},
    {"id": "power_flicker",
     "text": ("The lights die for three full seconds. In the dark, someone "
              "whispers 'finally.'"),
     "effects": {"evening": -3, "composure": {"all": -3}}},
    {"id": "onions",
     "text": ("Dee has begun crying and is blaming the onions. There are no "
              "onions in anything."),
     "effects": {"composure": {"dee": -12}}},
    {"id": "tow_truck",
     "text": ("A tow truck idles meaningfully outside. Barry stands abruptly "
              "and closes the curtains."),
     "effects": {"composure": {"barry": -15}}},
    {"id": "wine_out",
     "text": "The wine is gone. All of it. Victor avoids eye contact.",
     "effects": {"evening": -5, "composure": {"victor": -8}}},
]

# ---------------------------------------------------------------------------
# Endings. Chosen by final evening meter + whether the food fraud got out.
# ---------------------------------------------------------------------------

ENDINGS = {
    "triumph": ("A TRIUMPH. People linger at the door because they don't "
                "want to leave. Susan goes home without taking a single "
                "photo. The whole neighborhood is going to hear about "
                "tonight, and it's going to kill her."),
    "survived": ("SURVIVED. Not a good evening, exactly, but an evening. "
                 "Everyone leaves alive and roughly as married, rich, and "
                 "employed as they arrived. In this house, that's a win."),
    "disaster": ("A DISASTER -- but the watchable kind. Guests file out into "
                 "the night clutching grievances like party favors. Someone "
                 "will write about this. It might be Roland."),
    "collapse": ("THE EVENING COLLAPSES. Chairs are pushed back all at once, "
                 "like a jury standing. Margaret is left alone with six plates "
                 "of evidence and a raccoon she now considers an ally."),
    "exposed_suffix": ("\nAnd everyone knows about the Gas-N-Sip. By Tuesday, "
                       "so will the newsletter."),
}
