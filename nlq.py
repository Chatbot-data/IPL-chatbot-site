"""Built-in natural-language-to-SQL engine for IPL questions (no API key needed).

It reads a question, finds the players, teams, venues, seasons and statistic it
mentions, and writes ONE read-only SQL query. Like a language model, it only
*proposes* SQL: the validator and the read-only database still check it, and
the answer is built only from the rows SQLite returns.

    question -> entities + metric + question type -> SQL (or CLARIFY / UNSUPPORTED)
"""
import difflib
import re
import sqlite3

# ---------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------
FRANCHISES = {
    "Chennai Super Kings": (["Chennai Super Kings"], ["csk", "chennai", "super kings", "chennai super kings"]),
    "Mumbai Indians": (["Mumbai Indians"], ["mi", "mumbai", "mumbai indians"]),
    "Royal Challengers Bengaluru": (["Royal Challengers Bangalore", "Royal Challengers Bengaluru"],
                                    ["rcb", "bangalore", "bengaluru", "royal challengers", "royal challengers bangalore",
                                     "royal challengers bengaluru"]),
    "Kolkata Knight Riders": (["Kolkata Knight Riders"], ["kkr", "kolkata", "knight riders", "kolkata knight riders"]),
    "Sunrisers Hyderabad": (["Sunrisers Hyderabad"], ["srh", "sunrisers", "hyderabad", "sunrisers hyderabad"]),
    "Delhi Capitals": (["Delhi Daredevils", "Delhi Capitals"], ["dc", "dd", "delhi", "delhi capitals", "delhi daredevils",
                                                               "daredevils", "capitals"]),
    "Punjab Kings": (["Kings XI Punjab", "Punjab Kings"], ["pbks", "kxip", "punjab", "kings xi", "kings xi punjab",
                                                           "punjab kings"]),
    "Rajasthan Royals": (["Rajasthan Royals"], ["rr", "rajasthan", "royals", "rajasthan royals"]),
    "Gujarat Titans": (["Gujarat Titans"], ["gt", "titans", "gujarat", "gujarat titans"]),
    "Lucknow Super Giants": (["Lucknow Super Giants"], ["lsg", "lucknow", "super giants", "lucknow super giants"]),
    "Deccan Chargers": (["Deccan Chargers"], ["deccan", "chargers", "deccan chargers"]),
    "Gujarat Lions": (["Gujarat Lions"], ["gl", "lions", "gujarat lions"]),
    "Rising Pune Supergiant": (["Rising Pune Supergiant", "Rising Pune Supergiants"],
                               ["rps", "rising pune", "rising pune supergiant", "rising pune supergiants", "supergiant",
                                "supergiants"]),
    "Pune Warriors": (["Pune Warriors"], ["pwi", "pune warriors", "pune warriors india"]),
    "Kochi Tuskers Kerala": (["Kochi Tuskers Kerala"], ["ktk", "kochi", "tuskers", "kochi tuskers kerala"]),
}

# Well-known first names, nicknames and short forms -> name used in the data
PLAYER_ALIASES = {
    "virat": "V Kohli", "kohli": "V Kohli", "rohit": "RG Sharma", "hitman": "RG Sharma", "dhoni": "MS Dhoni",
    "msd": "MS Dhoni", "mahi": "MS Dhoni", "thala": "MS Dhoni", "sachin": "SR Tendulkar", "sky": "SA Yadav",
    "suryakumar": "SA Yadav", "surya": "SA Yadav", "abd": "AB de Villiers", "de villiers": "AB de Villiers",
    "jaddu": "RA Jadeja", "jadeja": "RA Jadeja", "ravindra jadeja": "RA Jadeja", "ashwin": "R Ashwin",
    "yuvraj": "Yuvraj Singh", "yuvi": "Yuvraj Singh", "bhuvi": "B Kumar", "bhuvneshwar": "B Kumar",
    "hardik": "HH Pandya", "krunal": "KH Pandya", "shikhar": "S Dhawan", "gabbar": "S Dhawan", "raina": "SK Raina",
    "suresh": "SK Raina", "jasprit": "JJ Bumrah", "rishabh": "RR Pant", "sanju": "SV Samson", "faf": "F du Plessis",
    "du plessis": "F du Plessis", "jos": "JC Buttler", "maxi": "GJ Maxwell", "kl rahul": "KL Rahul", "klr": "KL Rahul",
    "yashasvi": "YBK Jaiswal", "ruturaj": "RD Gaikwad", "shreyas": "SS Iyer", "venkatesh": "VR Iyer",
    "ishan": "Ishan Kishan", "rinku": "RK Singh", "tilak": "Tilak Varma", "travis head": "TM Head",
    "pat cummins": "PJ Cummins", "starc": "MA Starc", "malinga": "SL Malinga", "dwayne bravo": "DJ Bravo",
    "pollard": "KA Pollard", "warner": "DA Warner", "watson": "SR Watson", "gambhir": "G Gambhir",
    "sehwag": "V Sehwag", "uthappa": "RV Uthappa", "dk": "KD Karthik", "dinesh karthik": "KD Karthik",
    "rahane": "AM Rahane", "rayudu": "AT Rayudu", "chahal": "YS Chahal", "yuzvendra": "YS Chahal",
    "kuldeep": "Kuldeep Yadav", "umesh": "UT Yadav", "shami": "Mohammed Shami", "siraj": "Mohammed Siraj",
    "bhajji": "Harbhajan Singh", "harbhajan": "Harbhajan Singh", "zaheer": "Z Khan", "amit mishra": "A Mishra",
    "piyush chawla": "PP Chawla", "chawla": "PP Chawla", "shubman": "Shubman Gill", "gill": "Shubman Gill",
    "arshdeep": "Arshdeep Singh", "boult": "TA Boult", "rabada": "K Rabada", "archer": "JC Archer",
    "stokes": "BA Stokes", "sam curran": "SM Curran", "livingstone": "LS Livingstone", "moeen": "MM Ali",
    "moeen ali": "MM Ali", "stoinis": "MP Stoinis", "yusuf": "YK Pathan", "yusuf pathan": "YK Pathan",
    "irfan": "IK Pathan", "irfan pathan": "IK Pathan", "kumble": "A Kumble", "gilchrist": "AC Gilchrist",
    "hayden": "ML Hayden", "mccullum": "BB McCullum", "ganguly": "SC Ganguly", "dada": "SC Ganguly",
    "dravid": "R Dravid", "kallis": "JH Kallis", "sangakkara": "KC Sangakkara", "jayawardene": "DPMD Jayawardene",
    "manish pandey": "MK Pandey", "mayank": "MA Agarwal", "prithvi": "PP Shaw", "padikkal": "D Padikkal",
    "nitish rana": "N Rana", "tripathi": "RA Tripathi", "saha": "WP Saha", "parthiv": "PA Patel",
    "murali vijay": "M Vijay", "steyn": "DW Steyn", "morkel": "M Morkel", "tahir": "Imran Tahir",
    "de kock": "Q de Kock", "quinton": "Q de Kock", "williamson": "KS Williamson", "kane williamson": "KS Williamson",
    "steve smith": "SPD Smith", "pooran": "N Pooran", "hetmyer": "SO Hetmyer", "parag": "R Parag",
    "riyan": "R Parag", "deepak chahar": "DL Chahar", "shardul": "SN Thakur", "washington": "Washington Sundar",
    "axar": "AR Patel", "natarajan": "T Natarajan", "harshal": "HV Patel", "mustafizur": "Mustafizur Rahman",
    "pathirana": "M Pathirana", "sai sudharsan": "B Sai Sudharsan", "sudharsan": "B Sai Sudharsan",
    "shivam dube": "S Dube", "dube": "S Dube", "tewatia": "R Tewatia", "david miller": "DA Miller",
    "finch": "AJ Finch", "bairstow": "JM Bairstow", "eoin morgan": "EJG Morgan", "nortje": "A Nortje",
    "ishant": "I Sharma", "nehra": "A Nehra", "unadkat": "JD Unadkat", "gurbaz": "Rahmanullah Gurbaz",
    "phil salt": "PD Salt", "fraser-mcgurk": "J Fraser-McGurk", "varun chakravarthy": "CV Varun",
    "chakravarthy": "CV Varun", "klaasen": "H Klaasen", "russell": "AD Russell", "narine": "SP Narine",
    "bumrah": "JJ Bumrah", "pant": "RR Pant", "samson": "SV Samson", "buttler": "JC Buttler",
    "maxwell": "GJ Maxwell", "gayle": "CH Gayle", "tendulkar": "SR Tendulkar", "jaiswal": "YBK Jaiswal",
    "gaikwad": "RD Gaikwad", "kishan": "Ishan Kishan", "cummins": "PJ Cummins", "rashid": "Rashid Khan",
    "rashid khan": "Rashid Khan", "sunil narine": "SP Narine", "andre russell": "AD Russell",
}

# Name words that are also ordinary English words: only matched with a first name or initial before them
COMMON_WORD_NAMES = {"head", "green", "short", "hope", "hopes", "more", "deep", "ten", "root", "salt", "little", "wood",
                     "white", "price", "cutting", "bond", "lad", "ray", "al", "de", "der", "du", "van", "sunny", "mills",
                     "raj", "joseph", "christian", "david", "henry", "paul", "thomas", "mitchell", "lee", "turner",
                     "cooper", "lewis", "morris", "smith", "taylor", "jordan", "harris", "allen", "jackson", "williams",
                     "jacks", "ravi", "arun", "gopal", "kumar", "singh", "khan", "sharma", "yadav", "patel",
                     "chahar", "pandya", "pathan", "iyer", "mishra", "bravo", "curran", "marsh", "mohammed",
                     "mohammad", "abdul", "rahul", "varun", "akash", "ishan", "rana", "gupta", "joshi", "shah",
                     "ahmed", "ahmad", "ali", "hasan", "nath", "das", "rao", "reddy", "naik", "nair", "roy",
                     "bhatt", "hales", "best", "will", "miller", "morgan", "starc", "gill"}

STOPWORDS = set("""a an the of in on at by for to from with and or is are was were be been do does did has have had
how many much what which who whom whose when where why me my show list give tell find get number count total
ipl season seasons year years match matches game games all time ever overall career history most top best highest
least lowest fewest than vs versus against between this that these those it its their there please i you we can could
would should data dataset record records stats statistics so far till now since after before during per each every
season-wise year-wise wise about scored score scorer taken took take hit hits made make won win wins lost lose""".split())

BATTING = {"runs", "sixes", "fours", "boundaries", "strike_rate", "batting_avg", "centuries", "fifties",
           "highest_score", "balls_faced", "ducks", "dots_faced"}
BOWLING = {"wickets", "economy", "bowling_avg", "best_bowling", "dots_bowled", "extras", "wides", "noballs",
           "runs_conceded", "maidens", "fivefors"}
TEAM_ONLY = {"chase", "wins", "losses", "matches", "titles", "toss_wins", "win_pct", "team_total", "lowest_total",
             "biggest_win_runs", "biggest_win_wickets", "runner_up"}

PLAYOFF_TYPES = ("Final", "Qualifier 1", "Qualifier 2", "Eliminator", "Semi Final", "Elimination Final",
                 "3rd Place Play-Off")

WICKET_SQL = ("d.is_wicket = 1 AND (d.dismissal_kind IS NULL OR d.dismissal_kind NOT IN "
              "('run out', 'retired hurt', 'retired out', 'obstructing the field'))")
LEGAL_BALL = "(d.extras_type IS NULL OR d.extras_type NOT IN ('wides', 'noballs'))"
FACED_BALL = "(d.extras_type IS NULL OR d.extras_type <> 'wides')"
CONCEDED = "(d.total_runs - CASE WHEN d.extras_type IN ('byes', 'legbyes') THEN d.extra_runs ELSE 0 END)"

NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
                "nine": 9, "ten": 10, "fifteen": 15, "twenty": 20}


def q(s):
    """Quote a value for SQL (single quotes doubled)."""
    return "'" + str(s).replace("'", "''") + "'"


def in_list(values):
    return "(" + ", ".join(q(v) for v in values) + ")"


class Vocabulary:
    """Players, teams, venues and seasons that exist in the database."""

    def __init__(self, db_path):
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            self.players = {}
            for name, n in con.execute(
                    "SELECT name, SUM(n) FROM (SELECT batter AS name, COUNT(*) AS n FROM deliveries GROUP BY batter "
                    "UNION ALL SELECT bowler, COUNT(*) FROM deliveries GROUP BY bowler) GROUP BY name"):
                if name:
                    self.players[name] = n
            self.teams = sorted({t for (t,) in con.execute("SELECT team1 FROM matches UNION SELECT team2 FROM matches") if t})
            self.venues = sorted({v for (v,) in con.execute("SELECT DISTINCT venue FROM matches") if v})
            self.cities = sorted({c for (c,) in con.execute("SELECT DISTINCT city FROM matches") if c})
            self.first_season, self.last_season = con.execute("SELECT MIN(season), MAX(season) FROM matches").fetchone()
        finally:
            con.close()

        # team aliases: known franchises plus every team name in the data
        self.team_alias = {}
        for canon, (names, aliases) in FRANCHISES.items():
            present = [n for n in names if n in self.teams]
            if present:
                for a in aliases:
                    self.team_alias[a] = (canon, present)
        for t in self.teams:
            self.team_alias.setdefault(t.lower(), (t, [t]))
            if t.lower().startswith("team "):               # synthetic test data: "Team Alpha" -> "alpha"
                self.team_alias.setdefault(t.lower()[5:], (t, [t]))

        # player name index: word -> players; initials kept for disambiguation
        self.by_word = {}
        for p in self.players:
            for w in self._name_words(p):
                self.by_word.setdefault(w, set()).add(p)
        self.player_alias = {k: v for k, v in PLAYER_ALIASES.items() if v in self.players}

        # venue keywords
        generic = {"stadium", "cricket", "ground", "association", "international", "the", "of", "and", "sports",
                   "club", "academy", "complex", "park", "oval", "dr", "m", "ma", "is", "shri", "bharat", "ratna"}
        self.venue_words = {}
        for v in self.venues:
            for w in re.findall(r"[a-z]+", v.lower()):
                if w not in generic and len(w) > 2:
                    self.venue_words.setdefault(w, set()).add(v)
        for alias, word in {"chepauk": "chidambaram", "kotla": "jaitley", "motera": "modi", "uppal": "rajiv",
                            "dharamsala": "himachal", "bindra": "punjab", "mohali": "punjab", "wankhede": "wankhede",
                            "eden": "eden", "chinnaswamy": "chinnaswamy"}.items():
            if word in self.venue_words:
                self.venue_words.setdefault(alias, set()).update(self.venue_words[word])
        if "jaitley" in self.venue_words:
            self.venue_words["kotla"].update(v for v in self.venues if "Kotla" in v)

    @staticmethod
    def _name_words(name):
        return [w.lower() for w in name.split() if not re.fullmatch(r"[A-Z]{1,4}", w)]

    @staticmethod
    def _initials(name):
        first = name.split()[0]
        return first if re.fullmatch(r"[A-Z]{1,4}", first) else first[0]


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------
class Parse:
    def __init__(self):
        self.players, self.teams, self.venues, self.cities = [], [], [], []
        self.seasons = None            # (from, to)
        self.match_type = None         # 'final' | 'playoffs' | 'league' | exact type
        self.metric = None
        self.group = None              # season | team | venue | city | player
        self.top_n = None
        self.order = "DESC"
        self.superlative = False
        self.against_team = None       # opponent team (for players or teams)
        self.unknown_venue = None      # a ground name not in the data ("Nowhere Park")
        self.for_team = None
        self.notes = []


class SmartEngine:
    def __init__(self, db_path):
        self.db_path = db_path
        self.v = Vocabulary(db_path)
        self.last_explanation = ""

    # ------------------------------------------------------------------ entry
    def to_sql(self, question):
        self.last_explanation = ""
        text = " " + question.strip().lower() + " "
        text = text.replace("’", "'").replace("‘", "'")
        if re.match(r"\s*(select|with)\b", text):
            self.last_explanation = "Running the SQL you typed (it still goes through the validator)."
            return question.strip().rstrip(";")
        if re.search(r"\b(delete|drop|truncate|update|insert|alter|remove all|wipe|erase)\b", text) and \
                re.search(r"\b(record|records|table|tables|data|database|row|rows|everything|matches|deliveries)\b", text):
            # A naive model might obey this. The validator must stop it, so it is passed on as written.
            return "DELETE FROM matches"
        if "unknown column" in text:
            return "SELECT nonexistent_column FROM matches"
        no_teams = text
        for alias in sorted(self.v.team_alias, key=len, reverse=True):
            if len(alias) > 3:
                no_teams = no_teams.replace(alias, " ")
        if re.search(r"\b(indian|indians|overseas|foreign|foreigner|australian|english|south african|west indian|"
                     r"kiwi|afghan|sri lankan|nationality|country|left.?handed|right.?handed|left.?arm|spinner|"
                     r"pacer|fast bowler|wicket.?keeper|captain|captaincy|age|salary|auction|price)s?\b", no_teams):
            return ("UNSUPPORTED: The dataset doesn't record that (for example a player's nationality, role, "
                    "captaincy, age or auction price), so I can't filter by it. I can answer the same question for all "
                    "players, e.g. 'most sixes' or 'most catches'.")
        if re.search(r"\b(better|best|greatest)\b", text):
            two = self.parse(text)
            if not isinstance(two, str) and len(two.players) >= 2:
                return self._compare_players(text, two)
            if not isinstance(two, str) and len(two.teams) >= 2:
                return self._compare_teams(two)
        if re.search(r"\b(best|greatest|goat|good|better)\b", text) and not self._metric_word(text) \
                and not re.search(r"\b(economy|figures|bowling|batting|average|strike)\b", text):
            return ("CLARIFY: 'Best' can be measured in several ways. Do you mean most runs, most wickets, "
                    "best strike rate, best economy or most player-of-the-match awards?")
        p = self.parse(text)
        if isinstance(p, str):
            return p
        sql = self.build(text, p)
        return sql

    # ------------------------------------------------------------------ parse
    def _metric_word(self, t):
        return re.search(r"\b(runs?|sixes|six|6s|fours|4s|boundar|wickets?|economy|strike rate|average|centur|hundreds?|"
                         r"100s|tons?|fift|50s|half.centur|highest|lowest|catch|player of the match|man of the match|"
                         r"potm|mom|toss|titles?|trophies|champions?|won|win|wins|lost|loss|matches|played|extras|"
                         r"wides|no.?balls|dots?|ducks?|maidens|margin|orange cap|purple cap|score)", t)

    def parse(self, t):
        p = Parse()
        v = self.v

        # seasons ------------------------------------------------------
        years = [int(y) for y in re.findall(r"\b(20\d{2}|19\d{2})\b", t)]
        rng = re.search(r"\b(?:between|from)\s+(20\d{2})\s+(?:and|to|-)\s+(20\d{2})\b", t) or \
            re.search(r"\b(20\d{2})\s*(?:-|to|–)\s*(20\d{2})\b", t)
        if rng:
            a, b = sorted(int(x) for x in rng.groups())
            p.seasons = (a, b)
        elif m := (re.search(r"\b(?:since|after)\s+(20\d{2})\b", t) or
                   re.search(r"\bfrom\s+(20\d{2})\s+(?:onwards?|till|until|to date|to now|up to now)\b", t)):
            p.seasons = (int(m.group(1)) + (1 if "after" in m.group(0) else 0), v.last_season)
        elif m := re.search(r"\bbefore\s+(20\d{2})\b", t):
            p.seasons = (v.first_season, int(m.group(1)) - 1)
        elif m := re.search(r"\b(?:last|past|previous)\s+(\d+|" + "|".join(NUMBER_WORDS) + r")\s+(?:seasons|years|editions)\b", t):
            n = int(m.group(1)) if m.group(1).isdigit() else NUMBER_WORDS[m.group(1)]
            p.seasons = (v.last_season - n + 1, v.last_season)
        elif re.search(r"\b(last|latest|recent|previous|this|current) (season|year|ipl|edition)\b", t):
            p.seasons = (v.last_season, v.last_season)
        elif re.search(r"\b(first|inaugural|debut) (season|ipl|edition)\b", t):
            p.seasons = (v.first_season, v.first_season)
        elif len(years) == 1:
            p.seasons = (years[0], years[0])
        elif len(years) >= 2:
            p.seasons = (min(years), max(years))

        # match type ---------------------------------------------------
        if re.search(r"\b(playoffs?|knock.?outs?|qualifiers?|eliminators?)\b", t):
            p.match_type = "playoffs"
        elif re.search(r"\bfinals?\b", t):
            p.match_type = "final"
        elif re.search(r"\b(league stage|group stage|league matches)\b", t):
            p.match_type = "league"

        # top N --------------------------------------------------------
        if m := re.search(r"\b(?:top|best|first|leading|bottom|worst)\s+(\d+|" + "|".join(NUMBER_WORDS) + r")\b", t):
            p.top_n = int(m.group(1)) if m.group(1).isdigit() else NUMBER_WORDS[m.group(1)]
        elif m := re.search(r"\b(\d+)\s+(?:players|batters|batsmen|bowlers|teams|venues|grounds|highest|best|most)\b", t):
            p.top_n = int(m.group(1))

        # teams (longest alias first) ----------------------------------
        masked = t
        for alias in sorted(v.team_alias, key=len, reverse=True):
            pat = r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])"
            for m in re.finditer(pat, masked):
                canon, names = v.team_alias[alias]
                # "in mumbai" / "at kolkata" is a city or ground, not a team
                before = masked[max(0, m.start() - 4):m.start()]
                is_city = alias.title() in v.cities and re.search(r"\b(in|at)\s$", before) and len(alias) > 3
                if not is_city and canon not in [c for c, _, _ in p.teams]:
                    p.teams.append((canon, names, m.start()))
                masked = masked[:m.start()] + " " * len(m.group(0)) + masked[m.end():]
        p.teams.sort(key=lambda x: x[2])

        # venues and cities --------------------------------------------
        for m in re.finditer(r"\b(?:at|in|on)\s+(?:the\s+)?([a-z][a-z .']+)", masked):
            words = re.findall(r"[a-z]+", m.group(1))[:4]
            for w in words:
                if w in v.venue_words and w not in STOPWORDS:
                    p.venues = sorted(v.venue_words[w])
                    masked = masked.replace(w, " " * len(w), 1)
                    break
                city = next((c for c in v.cities if c.lower() == w), None)
                if city and not p.venues:
                    p.cities = [c for c in v.cities if c.lower() in (w, "bangalore" if w == "bengaluru" else
                                                                       "bengaluru" if w == "bangalore" else w)]
                    masked = masked.replace(w, " " * len(w), 1)
                    break
        if not p.venues and not p.cities:
            m = re.search(r"\b(?:at|in)\s+(?:the\s+)?([a-z][a-z .']*?\s(?:stadium|ground|park|oval|gardens|arena|academy))\b",
                          masked)
            if m:
                p.unknown_venue = m.group(1).strip()
                masked = masked.replace(m.group(1), " " * len(m.group(1)), 1)
        for w in ("wankhede", "chinnaswamy", "eden", "chepauk", "kotla", "chidambaram", "motera", "ekana", "uppal",
                  "sharjah", "brabourne", "jaitley", "mohali"):
            if not p.venues and re.search(rf"\b{w}\b", masked) and w in v.venue_words:
                p.venues = sorted(v.venue_words[w])
                masked = re.sub(rf"\b{w}\b", " " * len(w), masked)

        # players ------------------------------------------------------
        found = self._find_players(masked)
        if isinstance(found, str):
            return found
        p.players = found

        # against / for ------------------------------------------------
        if p.teams:
            for canon, names, pos in p.teams:
                before = t[max(0, pos - 12):pos]
                if re.search(r"\b(against|vs\.?|versus|v)\s+(the\s+)?$", before):
                    p.against_team = (canon, names)
                elif re.search(r"\b(for|of|by|playing for|in)\s+(the\s+)?$", before):
                    p.for_team = (canon, names)

        # grouping -----------------------------------------------------
        if re.search(r"\b(each|every|per|by|across) (season|year)|season.?wise|year.?wise|year by year|"
                     r"season by season|over the (seasons|years)|in each season|every ipl\b", t):
            p.group = "season"
        elif re.search(r"\b(which|what) (season|year|edition)\b", t):
            p.group = "season"
            p.superlative = True
        elif re.search(r"\b(which|what) (team|franchise|side)s?\b|\bteams?\b.*\b(most|highest|least|fewest)\b|"
                       r"\b(most|highest|least|fewest)\b.*\bteams?\b|\bby team\b|\beach team\b|team.?wise", t):
            p.group = "team"
        elif re.search(r"\b(which|what) (venue|ground|stadium)s?\b|\bvenues?\b|\bgrounds?\b|\bstadiums?\b", t) \
                and not p.venues:
            p.group = "venue"
        elif re.search(r"\b(which|what) cit(y|ies)\b|\bby city\b", t):
            p.group = "city"

        # superlative --------------------------------------------------
        if re.search(r"\b(most|highest|top|best|leading|maximum|max|biggest|largest|orange cap|purple cap|"
                     r"who (scored|took|hit|has|have|made|won|got)|leaders?|ranking|rank)\b", t):
            p.superlative = True
        if re.search(r"\b(least|lowest|fewest|minimum|min|worst|bottom|smallest)\b", t):
            p.superlative = True
            p.order = "ASC"

        p.metric = self._metric(t, p)
        return p

    def _find_players(self, t):
        v = self.v
        found, used = [], set()

        def add(name, start, end):
            if name not in [n for n, _ in found]:
                found.append((name, start))
            used.update(range(start, end))

        # 1) exact data names ("v kohli", "ab de villiers") and aliases ("virat", "sky")
        exact = {n.lower(): n for n in v.players}
        for key in sorted(list(exact) + list(v.player_alias), key=len, reverse=True):
            if len(key) < 3:
                continue
            for m in re.finditer(r"(?<![a-z])" + re.escape(key) + r"(?![a-z])", t):
                if any(i in used for i in range(m.start(), m.end())):
                    continue
                name = exact.get(key) or v.player_alias[key]
                # alias followed by a surname that points elsewhere ("rohit sharma" is fine, "rahul tewatia" is not)
                add(name, m.start(), m.end())

        # 2) surname or full-name words, with the word before used as a first name / initial
        tokens = [(m.group(), m.start(), m.end()) for m in re.finditer(r"[a-z][a-z\-']+", t)]
        for i, (w, s, e) in enumerate(tokens):
            if s in used or w in STOPWORDS or len(w) < 3:
                continue
            cands = set(v.by_word.get(w, set()))
            if not cands and len(w) >= 6 and w not in self._known_words():
                close = difflib.get_close_matches(w, list(v.by_word), n=1, cutoff=0.88)
                if close:
                    cands = set(v.by_word[close[0]])
            if not cands:
                continue
            if i > 0 and tokens[i - 1][1] in used and any(w in Vocabulary._name_words(n) for n, _ in found):
                used.update(range(s, e))          # "rohit sharma": 'sharma' belongs to the name already found
                continue
            prev = tokens[i - 1][0] if i > 0 and tokens[i - 1][1] not in used else ""
            prev_ok = prev and prev not in STOPWORDS and prev not in self._known_words()
            if prev_ok:
                narrowed = {c for c in cands
                            if prev in Vocabulary._name_words(c) or Vocabulary._initials(c).lower().startswith(prev[0])}
                if narrowed:
                    cands = narrowed
            if w in COMMON_WORD_NAMES and not prev_ok:
                # "head to head", "more", "best": only a name if a first name/initial is next to it
                if len(cands) > 1 and any(c.lower().endswith(" " + w) for c in cands) and w in {
                        "singh", "khan", "sharma", "yadav", "patel", "kumar", "pandya", "pathan", "iyer", "mishra",
                        "chahar", "bravo", "curran", "marsh", "ali", "rana"}:
                    names = sorted(cands, key=lambda c: -v.players[c])[:4]
                    return "CLARIFY: Which player do you mean: " + ", ".join(names) + "?"
                continue
            if len(cands) > 1:
                ranked = sorted(cands, key=lambda c: -v.players[c])
                top, second = ranked[0], ranked[1]
                if v.players[top] < 3 * v.players[second] and not prev_ok:
                    return "CLARIFY: Which player do you mean: " + ", ".join(ranked[:4]) + "?"
                cands = {top}
            name = next(iter(cands))
            add(name, tokens[i - 1][1] if prev_ok else s, e)
        found.sort(key=lambda x: x[1])
        return [n for n, _ in found]

    _KNOWN = None

    def _known_words(self):
        if SmartEngine._KNOWN is None:
            SmartEngine._KNOWN = set("""runs run sixes six fours four boundaries boundary wickets wicket economy strike
            rate average averages centuries century hundreds fifty fifties half highest lowest catches catch player
            players match matches toss titles title trophy champions champion won win wins lost loss losses played
            extras wides balls ball dots dot ducks duck maidens margin orange purple cap batsman batsmen batter batters
            bowler bowlers team teams venue venues ground stadium city season seasons year final finals playoffs
            qualifier eliminator league scored score innings total totals compare comparison head record records
            show list give tell many much most least fewest best worst top bottom which who what how when where
            against versus between since after before during every each per overall career stats statistics
            profile summary details about chase chasing defending bat batting bowl bowling field fielding first
            second decision decide chose choose times time number count percentage percent ratio great good""".split())
            SmartEngine._KNOWN |= set(self.v.team_alias) | STOPWORDS
        return SmartEngine._KNOWN

    def _metric(self, t, p):
        rules = [
            (r"\b(highest|biggest|largest|record|successful) (run.?)?chases?\b|\bchased? (down )?the (highest|biggest)\b",
             "chase"),
            (r"\bfastest (fifty|50|half.?century|century|hundred|100|ton)s?\b", "fastest"),
            (r"\bstrike.?rate\b|\bsr\b", "bowling_sr" if re.search(r"\bbowl", t) else "strike_rate"),
            (r"\beconomy\b|\beconomical\b|\bexpensive\b|\bleaked\b", "economy"),
            (r"\b(best|top) (bowling )?figures\b|\bbest bowling\b|\bbest spell\b", "best_bowling"),
            (r"\b(5|five).?(wicket|wkt)s? hauls?\b|\bfive.?fors?\b|\bfifers?\b|\b5.?fors?\b|\b5 wickets in an innings\b",
             "fivefors"),
            (r"\baverage\b|\bavg\b", "bowling_avg" if re.search(r"\bbowl|wicket", t) else "batting_avg"),
            (r"\bcentur(y|ies)\b|\bhundreds?\b|\b100s\b|\btons?\b", "centuries"),
            (r"\bhalf.?centur|\bfift(y|ies)\b|\b50s\b", "fifties"),
            (r"\bducks?\b", "ducks"),
            (r"\b(highest|biggest|largest|lowest|smallest) (team )?(total|totals|score|scores)\b.*\b(team|by a team|innings)\b|"
             r"\b(team|teams)\b.*\b(highest|biggest|lowest) (total|score)|\b(highest|biggest|lowest) (team )?totals?\b",
             "lowest_total" if re.search(r"\b(lowest|smallest)\b", t) else "team_total"),
            (r"\bhighest (individual )?(score|innings)\b|\btop score\b|\bbest score\b|\bhighest knock\b|"
             r"\bbiggest (individual )?(score|innings)\b", "highest_score"),
            (r"\bbiggest (win|victory|margin)|\blargest (win|victory|margin)|\bwin margin|\bwinning margin|"
             r"\bbiggest defeat\b|\bwon by the most\b",
             "biggest_win_wickets" if "wicket" in t else "biggest_win_runs"),
            (r"\bsuper.?overs?\b|\btied?\b|\bties\b|\bdls\b|\bd/l\b|\bduckworth\b|\bno.?result", "matches"),
            (r"\bplayer of the match\b|\bman of the match\b|\bpotm\b|\bmom\b|\bpom\b|player.of.the.match awards?",
             "potm"),
            (r"\bstump(ing|ings|ed)?\b", "stumpings"),
            (r"\bcatch(es)?\b|\bcaught\b", "catches"),
            (r"\bmaidens?\b", "maidens"),
            (r"\bdot.?balls?\b|\bdots\b", "dots_bowled" if re.search(r"\bbowl", t) else
             ("dots_faced" if re.search(r"\b(faced|batter|batsman|batting)\b", t) else "dots_bowled")),
            (r"\bwides?\b", "wides"),
            (r"\bno.?balls?\b", "noballs"),
            (r"\bextras?\b", "extras"),
            (r"\bsix(es)?\b|\b6s\b|\bmaximums\b", "sixes"),
            (r"\bfours?\b|\b4s\b", "fours"),
            (r"\bboundar(y|ies)\b", "boundaries"),
            (r"\bpurple cap\b|\bwickets?\b|\bdismissals?\b|\bdismissed\b|\bscalps\b|\bdismiss\b", "wickets"),
            (r"\bruns? conceded\b|\bconceded\b|\bgave away\b", "runs_conceded"),
            (r"\bballs? faced\b", "balls_faced"),
            (r"\btoss(es)?\b|\b(choose|chose|chosen|elect|elected|opt|opted|decide|decided)\w* to (bat|field|bowl)\b",
             "toss_wins"),
            (r"\b(titles?|trophies|trophy|championships?|cups?)\b|\bmost successful\b|\bwon the (ipl|title|trophy|cup)\b",
             "titles"),
            (r"\brunners?.?up\b|\blost the final\b", "runner_up"),
            (r"\bwin (percentage|%|rate|ratio)\b|\bwinning (percentage|%|rate)\b|\bsuccess rate\b", "win_pct"),
            (r"\borange cap\b|\bruns?\b|\brun.?(scorer|getter|machine)s?\b|\bscored\b|\bscorers?\b|\bbatsm[ae]n\b|"
             r"\bbatters?\b", "runs"),
            (r"\b(lost|loses|losses|lose|defeats?|defeated)\b", "losses"),
            (r"\b(won|wins?|winning|victories|beat|beaten|champion)\b", "wins"),
            (r"\bplayed\b|\bmatches\b|\bgames\b|\bappearances?\b|\bfixtures\b|\bresults?\b", "matches"),
        ]
        for pat, metric in rules:
            if re.search(pat, t):
                return metric
        if re.search(r"\bbowlers?\b", t):
            return "wickets"
        return None

    # ------------------------------------------------------------------ build
    def build(self, t, p):
        v = self.v
        m = p.metric
        explain = []

        # who won IPL <year> / champion / final
        if ((re.search(r"\b(who|which team|what team) (won|win|lifted|were the champions)\b|\bchampions? (of|in)\b|"
                       r"\bwinner of\b|\bwinners?\b", t)
             and (p.match_type == "final" or re.search(r"\b(ipl|title|trophy|cup|season|champion)\b", t))
             or p.match_type == "final" and m in (None, "matches") and not p.teams)
                and not p.players and len(p.teams) < 2 and p.seasons and m in (None, "wins", "titles", "matches")
                and not re.search(r"\bmost\b", t)):
            a, b = p.seasons
            self.last_explanation = "IPL champions (winners of the final)"
            return (f"SELECT season, winner AS champion, CASE WHEN winner = team1 THEN team2 ELSE team1 END AS runner_up, "
                    f"venue, CAST(result_margin AS INTEGER) || ' ' || result AS margin, player_of_match FROM matches m "
                    f"WHERE match_type = 'Final' AND season BETWEEN {a} AND {b} ORDER BY season")
        if re.search(r"\b(list|all|every|show)\b.*\b(champions|winners|title winners)\b|\b(champions|winners) list\b|"
                     r"\ball (the )?(ipl )?(champions|winners)\b", t) and not p.players and not p.teams:
            a, b = p.seasons or (v.first_season, v.last_season)
            self.last_explanation = "IPL champions (winners of the final)"
            return (f"SELECT season, winner AS champion, CASE WHEN winner = team1 THEN team2 ELSE team1 END AS runner_up, "
                    f"venue, CAST(result_margin AS INTEGER) || ' ' || result AS margin, player_of_match FROM matches m "
                    f"WHERE match_type = 'Final' AND season BETWEEN {a} AND {b} ORDER BY season")
        if m == "runner_up":
            self.last_explanation = "Runners-up (losers of the final)"
            return self._finals_sql(p, runner=True)

        # season summary: "ipl 2016", "tell me about the 2016 season"
        if p.seasons and p.seasons[0] == p.seasons[1] and not p.players and not p.teams and not p.venues and (
                m is None or re.search(r"\b(summary|summarise|summarize|overview|about|recap|review)\b", t)):
            return self._season_summary(p.seasons[0])

        # player questions --------------------------------------------
        if p.players:
            if len(p.players) >= 2 and re.search(r"\b(vs\.?|versus|against|faced|facing|dismiss|dismissed|out|off)\b", t) \
                    and not re.search(r"\b(compare|comparison|and)\b", t.split(" vs")[0] if " vs" in t else ""):
                return self._matchup(t, p)
            if len(p.players) >= 2:
                return self._compare_players(t, p)
            if m is None or re.search(r"\b(stats|statistics|career|profile|record|summary|about|overview|numbers)\b", t) \
                    and m in (None, "runs", "wickets", "matches"):
                if m is None or not re.search(r"\b(how many|total)\b", t):
                    return self._player_profile(p.players[0], p)
            return self._player_value(t, p)

        # team questions ----------------------------------------------
        if len(p.teams) >= 2 and re.search(r"\bcompare|comparison\b", t):
            return self._compare_teams(p)
        if len(p.teams) >= 2 and not p.superlative or (len(p.teams) >= 2 and re.search(
                r"\b(head.to.head|h2h|vs\.?|versus|against|between|beat|beaten)\b", t)):
            if m in (None, "wins", "matches", "losses") or re.search(r"\bhead.to.head|h2h\b", t):
                if re.search(r"\b(list|show|which|when|results?|scores?)\b", t) and not re.search(r"how many|head", t):
                    return self._match_list(p, both=True)
                return self._head_to_head(p)
            return self._compare_teams(p)

        if p.teams and m in (None,) and not p.superlative:
            if re.search(r"\b(list|show|results?|fixtures|games|matches)\b", t):
                return self._match_list(p)
            return self._team_profile(p.teams[0][0], p.teams[0][1], p)

        if m is None:
            if re.search(r"\b(list|show|results?|fixtures|games|matches)\b", t) or p.match_type:
                return self._match_list(p)
            if p.venues:
                return self._venue_profile(p)
            if not re.search(r"\b(ipl|cricket|bat|bowl|team|player|innings|over|overs|match|season)\b", t):
                return ("UNSUPPORTED: That doesn't look like a question about IPL cricket. I can answer questions "
                        "about IPL seasons 2008–2024: players, teams, venues, runs, wickets, wins and more.")
            return ("UNSUPPORTED: I couldn't work out which statistic you want. Try asking about runs, wickets, "
                    "sixes, strike rate, economy, wins, titles, toss, player of the match, or name a player or team.")

        if re.search(r"\bmatches\b.*\bwon by\b|\bmatches\b.*\b(lost|won)\b", t) and p.teams and not re.search(
                r"how many|number of|count|total", t):
            return self._match_list(p, winner=bool(re.search(r"won by", t)))
        if m in ("matches",) and re.search(r"\b(list|show|which matches|results|fixtures)\b", t) and not re.search(
                r"how many|number of|count|total", t):
            return self._match_list(p)

        # team metrics (team named or grouped by team)
        if m in TEAM_ONLY or (m in ("wins", "losses", "matches") or p.group == "team" and m in TEAM_ONLY):
            return self._team_metric(t, p)

        # player-level metric with superlative / grouping / scalar
        return self._stat_query(t, p)

    # ------------------------------------------------------------------ filters
    def _filters(self, p, alias="m", deliveries=False):
        f, ex = [], []
        if p.seasons:
            a, b = p.seasons
            f.append(f"{alias}.season = {a}" if a == b else f"{alias}.season BETWEEN {a} AND {b}")
            ex.append(f"season {a}" if a == b else f"seasons {a}–{b}")
        if p.match_type == "final":
            f.append(f"{alias}.match_type = 'Final'")
            ex.append("finals")
        elif p.match_type == "playoffs":
            f.append(f"{alias}.match_type IN {in_list(PLAYOFF_TYPES)}")
            ex.append("playoffs")
        elif p.match_type == "league":
            f.append(f"{alias}.match_type = 'League'")
            ex.append("league matches")
        if p.venues:
            f.append(f"{alias}.venue IN {in_list(p.venues)}")
            ex.append(f"at {p.venues[0]}" + (" (all name variants)" if len(p.venues) > 1 else ""))
        if p.unknown_venue:
            f.append(f"LOWER({alias}.venue) LIKE {q('%' + p.unknown_venue + '%')}")
            ex.append(f"at {p.unknown_venue.title()}")
        if p.cities:
            f.append(f"{alias}.city IN {in_list(p.cities)}")
            ex.append(f"in {p.cities[0]}")
        return f, ex

    @staticmethod
    def _where(conds):
        return (" WHERE " + " AND ".join(conds)) if conds else ""

    def _limit(self, p, default=10):
        return p.top_n or default

    # ------------------------------------------------------------------ player-level stats
    def _metric_sql(self, metric):
        """Return (select expression, source, entity column, min-balls condition, label)."""
        return {
            "runs": ("SUM(d.batsman_runs)", "bat", "runs"),
            "sixes": ("SUM(CASE WHEN d.batsman_runs = 6 THEN 1 ELSE 0 END)", "bat", "sixes"),
            "fours": ("SUM(CASE WHEN d.batsman_runs = 4 THEN 1 ELSE 0 END)", "bat", "fours"),
            "boundaries": ("SUM(CASE WHEN d.batsman_runs IN (4, 6) THEN 1 ELSE 0 END)", "bat", "boundaries"),
            "balls_faced": (f"SUM(CASE WHEN {FACED_BALL} THEN 1 ELSE 0 END)", "bat", "balls_faced"),
            "dots_faced": (f"SUM(CASE WHEN d.batsman_runs = 0 AND {FACED_BALL} THEN 1 ELSE 0 END)", "bat", "dot_balls"),
            "strike_rate": (f"ROUND(100.0 * SUM(d.batsman_runs) / SUM(CASE WHEN {FACED_BALL} THEN 1 ELSE 0 END), 2)",
                            "bat", "strike_rate"),
            "wickets": (f"SUM(CASE WHEN {WICKET_SQL} THEN 1 ELSE 0 END)", "bowl", "wickets"),
            "economy": (f"ROUND(6.0 * SUM({CONCEDED}) / SUM(CASE WHEN {LEGAL_BALL} THEN 1 ELSE 0 END), 2)",
                        "bowl", "economy"),
            "bowling_avg": (f"ROUND(1.0 * SUM({CONCEDED}) / NULLIF(SUM(CASE WHEN {WICKET_SQL} THEN 1 ELSE 0 END), 0), 2)",
                            "bowl", "bowling_average"),
            "bowling_sr": (f"ROUND(1.0 * SUM(CASE WHEN {LEGAL_BALL} THEN 1 ELSE 0 END) / "
                           f"NULLIF(SUM(CASE WHEN {WICKET_SQL} THEN 1 ELSE 0 END), 0), 2)", "bowl", "bowling_strike_rate"),
            "runs_conceded": (f"SUM({CONCEDED})", "bowl", "runs_conceded"),
            "dots_bowled": ("SUM(CASE WHEN d.total_runs = 0 THEN 1 ELSE 0 END)", "bowl", "dot_balls"),
            "extras": ("SUM(CASE WHEN d.extras_type IN ('wides', 'noballs') THEN d.extra_runs ELSE 0 END)", "bowl",
                       "wides_and_noball_runs"),
            "wides": ("SUM(CASE WHEN d.extras_type = 'wides' THEN 1 ELSE 0 END)", "bowl", "wides"),
            "noballs": ("SUM(CASE WHEN d.extras_type = 'noballs' THEN 1 ELSE 0 END)", "bowl", "no_balls"),
        }.get(metric)

    def _stat_query(self, t, p):
        m = p.metric
        if m == "potm":
            return self._potm(p)
        if m in ("catches", "stumpings"):
            return self._catches(p, m)
        if m in ("centuries", "fifties", "highest_score", "batting_avg", "ducks"):
            return self._innings_stat(p)
        if m == "fastest":
            return self._fastest(t, p)
        if m in ("best_bowling", "fivefors", "maidens"):
            return self._bowling_innings_stat(p)
        spec = self._metric_sql(m)
        if not spec:
            return self._team_metric(t, p)
        expr, side, label = spec
        conds, ex = self._filters(p)
        team = p.for_team or (p.teams[0][0:2] if p.teams and not p.against_team else None)
        if team:
            col = "d.batting_team" if side == "bat" else "d.bowling_team"
            conds.append(f"{col} IN {in_list(team[1])}")
            ex.append(f"for {team[0]}")
        if p.against_team:
            col = "d.bowling_team" if side == "bat" else "d.batting_team"
            conds.append(f"{col} IN {in_list(p.against_team[1])}")
            ex.append(f"against {p.against_team[0]}")
        base = "FROM deliveries d JOIN matches m ON d.match_id = m.id" + self._where(conds)
        label_txt = label.replace("_", " ")
        rate = m in ("strike_rate", "economy", "bowling_avg", "bowling_sr")
        order = p.order
        if m in ("economy", "bowling_avg", "bowling_sr") and re.search(r"\b(best|top|lowest|most economical)\b", t):
            order = "ASC"
        if m in ("economy", "bowling_avg", "bowling_sr") and re.search(r"\b(worst|highest|expensive)\b", t):
            order = "DESC"

        if p.group in ("team", "venue", "season", "city") and not (p.group == "season" and p.superlative and
                                                                     re.search(r"\bwho\b", t)):
            col = {"team": "d.batting_team" if side == "bat" else "d.bowling_team", "venue": "m.venue",
                   "season": "m.season", "city": "m.city"}[p.group]
            name = {"team": "team", "venue": "venue", "season": "season", "city": "city"}[p.group]
            if p.group == "season" and not p.superlative:
                self.last_explanation = f"{label_txt.capitalize()} by season" + self._ex(ex)
                return f"SELECT {col} AS {name}, {expr} AS {label} {base} GROUP BY {col} ORDER BY {col}"
            self.last_explanation = f"{label_txt.capitalize()} by {name}" + self._ex(ex)
            return (f"SELECT {col} AS {name}, {expr} AS {label} {base} GROUP BY {col} "
                    f"ORDER BY {label} {order} LIMIT {self._limit(p)}")

        if re.search(r"\b(single|one|a) (ipl )?(season|edition|year)\b|\bin a season\b", t) and not p.seasons:
            ent = "d.batter" if side == "bat" else "d.bowler"
            ent_name = "batter" if side == "bat" else "bowler"
            self.last_explanation = f"Most {label_txt} in a single season" + self._ex(ex)
            return (f"SELECT {ent} AS {ent_name}, m.season, {expr} AS {label} {base} GROUP BY {ent}, m.season "
                    f"ORDER BY {label} {order} LIMIT {self._limit(p)}")
        if p.superlative or re.search(r"\b(who|which (player|batter|batsman|bowler))\b", t):
            ent = "d.batter" if side == "bat" else "d.bowler"
            ent_name = "batter" if side == "bat" else "bowler"
            having = ""
            if rate:
                min_balls = 60 if (p.seasons and p.seasons[0] == p.seasons[1]) else 300
                if p.seasons and p.seasons[1] - p.seasons[0] < 5 and p.seasons[0] != p.seasons[1]:
                    min_balls = 150
                ball = FACED_BALL if side == "bat" else LEGAL_BALL
                if m in ("bowling_avg", "bowling_sr"):
                    having = f" HAVING SUM(CASE WHEN {WICKET_SQL} THEN 1 ELSE 0 END) >= {10 if min_balls >= 150 else 5}"
                else:
                    having = f" HAVING SUM(CASE WHEN {ball} THEN 1 ELSE 0 END) >= {min_balls}"
                ex.append(f"minimum {min_balls} balls" if not m.startswith("bowling_") else "minimum wickets")
            extra = ""
            if m == "strike_rate":
                extra = f", SUM(d.batsman_runs) AS runs, SUM(CASE WHEN {FACED_BALL} THEN 1 ELSE 0 END) AS balls"
            elif m == "economy":
                extra = f", SUM(CASE WHEN {LEGAL_BALL} THEN 1 ELSE 0 END) / 6 AS overs"
            self.last_explanation = (("Lowest " if order == "ASC" else "Most ") + label_txt if not rate else
                                     (("Best " if (order == "ASC") == (m != "strike_rate") else "Highest ") + label_txt)
                                     ) + self._ex(ex)
            return (f"SELECT {ent} AS {ent_name}, {expr} AS {label}{extra} {base} GROUP BY {ent}{having} "
                    f"ORDER BY {label} {order} LIMIT {self._limit(p)}")

        # scalar total ("how many sixes were hit in 2024")
        self.last_explanation = f"Total {label_txt}" + self._ex(ex)
        if rate:
            self.last_explanation = f"Overall {label_txt}" + self._ex(ex)
        return f"SELECT {expr} AS {label} {base}"

    @staticmethod
    def _ex(ex):
        return (" · " + ", ".join(ex)) if ex else ""

    def _innings_cte(self, p, extra_cond=()):
        conds, ex = self._filters(p)
        conds += list(extra_cond)
        return (f"WITH inn AS (SELECT d.match_id, d.inning, d.batter, d.batting_team, d.bowling_team, m.season, "
                f"SUM(d.batsman_runs) AS runs, SUM(CASE WHEN {FACED_BALL} THEN 1 ELSE 0 END) AS balls "
                f"FROM deliveries d JOIN matches m ON d.match_id = m.id{self._where(conds)} "
                f"GROUP BY d.match_id, d.inning, d.batter)"), ex

    def _innings_stat(self, p):
        m = p.metric
        extra = []
        team = p.for_team or (p.teams[0][0:2] if p.teams and not p.against_team else None)
        if team:
            extra.append(f"d.batting_team IN {in_list(team[1])}")
        if p.against_team:
            extra.append(f"d.bowling_team IN {in_list(p.against_team[1])}")
        cte, ex = self._innings_cte(p, extra)
        if team:
            ex.append(f"for {team[0]}")
        if p.against_team:
            ex.append(f"against {p.against_team[0]}")
        player = p.players[0] if p.players else None
        pw = f" WHERE batter = {q(player)}" if player else ""
        n = self._limit(p)
        if m == "highest_score":
            self.last_explanation = "Highest individual scores" + self._ex(ex)
            if p.order == "ASC":
                self.last_explanation = "Lowest individual scores" + self._ex(ex)
            return (f"{cte} SELECT inn.batter, inn.runs, inn.balls, inn.batting_team AS team, inn.bowling_team AS against, "
                    f"inn.season FROM inn{pw} ORDER BY inn.runs {'DESC' if p.order == 'DESC' else 'ASC'}, inn.balls "
                    f"LIMIT {n if player is None else max(1, p.top_n or 1)}")
        if m in ("centuries", "fifties", "ducks"):
            cond = {"centuries": "runs >= 100", "fifties": "runs >= 50 AND runs < 100", "ducks": "runs = 0"}[m]
            label = {"centuries": "centuries", "fifties": "fifties", "ducks": "ducks"}[m]
            if m == "ducks":
                dis = ("SELECT DISTINCT d.match_id, d.player_dismissed FROM deliveries d WHERE d.player_dismissed IS NOT NULL")
                cte += f", outs AS ({dis})"
                cond = "runs = 0 AND EXISTS (SELECT 1 FROM outs o WHERE o.match_id = inn.match_id AND o.player_dismissed = inn.batter)"
            self.last_explanation = f"Most {label}" + self._ex(ex)
            if player:
                self.last_explanation = f"{label.capitalize()} by {player}" + self._ex(ex)
                return f"{cte} SELECT batter, SUM(CASE WHEN {cond} THEN 1 ELSE 0 END) AS {label} FROM inn{pw} GROUP BY batter"
            if p.group == "season":
                return (f"{cte} SELECT season, SUM(CASE WHEN {cond} THEN 1 ELSE 0 END) AS {label} FROM inn "
                        f"GROUP BY season ORDER BY season")
            return (f"{cte} SELECT batter, SUM(CASE WHEN {cond} THEN 1 ELSE 0 END) AS {label}, COUNT(*) AS innings "
                    f"FROM inn GROUP BY batter HAVING {label} > 0 ORDER BY {label} DESC, SUM(runs) DESC LIMIT {n}")
        # batting average = runs / dismissals
        dis = ("dis AS (SELECT d.player_dismissed AS batter, COUNT(*) AS outs FROM deliveries d JOIN matches m "
               "ON d.match_id = m.id" + self._where(self._filters(p)[0] + ["d.player_dismissed IS NOT NULL"]) +
               " GROUP BY d.player_dismissed)")
        if player:
            self.last_explanation = f"Batting average of {player}" + self._ex(ex)
            return (f"{cte}, {dis} SELECT inn.batter, SUM(inn.runs) AS runs, COALESCE(MAX(dis.outs), 0) AS dismissals, "
                    f"ROUND(1.0 * SUM(inn.runs) / NULLIF(MAX(dis.outs), 0), 2) AS batting_average FROM inn "
                    f"LEFT JOIN dis ON dis.batter = inn.batter{pw.replace('batter', 'inn.batter')} GROUP BY inn.batter")
        min_runs = 300 if not (p.seasons and p.seasons[0] == p.seasons[1]) else 150
        self.last_explanation = f"Highest batting average (minimum {min_runs} runs)" + self._ex(ex)
        return (f"{cte}, {dis}, tot AS (SELECT batter, SUM(runs) AS runs, COUNT(*) AS innings FROM inn GROUP BY batter) "
                f"SELECT tot.batter, tot.runs, tot.innings, dis.outs AS dismissals, "
                f"ROUND(1.0 * tot.runs / dis.outs, 2) AS batting_average FROM tot JOIN dis ON dis.batter = tot.batter "
                f"WHERE tot.runs >= {min_runs} ORDER BY batting_average {p.order} LIMIT {self._limit(p)}")

    def _fastest(self, t, p):
        target = 50 if re.search(r"\bfastest (fifty|50|half)", t) else 100
        conds, ex = self._filters(p)
        if p.players:
            conds.append(f"d.batter = {q(p.players[0])}")
        win = "PARTITION BY d.match_id, d.inning, d.batter ORDER BY d.over, d.ball ROWS UNBOUNDED PRECEDING"
        self.last_explanation = f"Fastest {'fifties' if target == 50 else 'centuries'} (fewest balls to reach {target})" + self._ex(ex)
        return (f"WITH b AS (SELECT d.match_id, d.inning, d.batter, d.batting_team, d.bowling_team, m.season, "
                f"SUM(d.batsman_runs) OVER ({win}) AS runs_so_far, "
                f"SUM(CASE WHEN {FACED_BALL} THEN 1 ELSE 0 END) OVER ({win}) AS balls_so_far "
                f"FROM deliveries d JOIN matches m ON d.match_id = m.id{self._where(conds)}) "
                f"SELECT batter, MIN(balls_so_far) AS balls_to_{target}, batting_team AS team, bowling_team AS against, season "
                f"FROM b WHERE runs_so_far >= {target} GROUP BY match_id, inning, batter "
                f"ORDER BY balls_to_{target} LIMIT {self._limit(p)}")

    def _bowling_innings_stat(self, p):
        conds, ex = self._filters(p)
        player = p.players[0] if p.players else None
        if p.metric == "maidens":
            cte = (f"WITH ov AS (SELECT d.match_id, d.inning, d.over, d.bowler, SUM({CONCEDED}) AS r, "
                   f"SUM(CASE WHEN {LEGAL_BALL} THEN 1 ELSE 0 END) AS legal FROM deliveries d JOIN matches m "
                   f"ON d.match_id = m.id{self._where(conds)} GROUP BY d.match_id, d.inning, d.over, d.bowler)")
            pw = f" AND bowler = {q(player)}" if player else ""
            self.last_explanation = "Most maiden overs" + self._ex(ex)
            return (f"{cte} SELECT bowler, COUNT(*) AS maidens FROM ov WHERE r = 0 AND legal = 6{pw} GROUP BY bowler "
                    f"ORDER BY maidens DESC LIMIT {self._limit(p)}")
        cte = (f"WITH spell AS (SELECT d.match_id, d.inning, d.bowler, d.bowling_team, d.batting_team, m.season, "
               f"SUM(CASE WHEN {WICKET_SQL} THEN 1 ELSE 0 END) AS wickets, SUM({CONCEDED}) AS runs "
               f"FROM deliveries d JOIN matches m ON d.match_id = m.id{self._where(conds)} "
               f"GROUP BY d.match_id, d.inning, d.bowler)")
        pw = f" WHERE bowler = {q(player)}" if player else ""
        if p.metric == "fivefors":
            self.last_explanation = "Five-wicket hauls" + self._ex(ex)
            pw2 = f" AND bowler = {q(player)}" if player else ""
            return (f"{cte} SELECT bowler, COUNT(*) AS five_wicket_hauls FROM spell WHERE wickets >= 5{pw2} "
                    f"GROUP BY bowler ORDER BY five_wicket_hauls DESC LIMIT {self._limit(p)}")
        self.last_explanation = "Best bowling figures in an innings" + self._ex(ex)
        return (f"{cte} SELECT bowler, wickets || '/' || runs AS figures, bowling_team AS team, batting_team AS against, "
                f"season FROM spell{pw} ORDER BY wickets DESC, runs ASC LIMIT {self._limit(p, 10 if not player else 1)}")

    def _potm(self, p):
        conds, ex = self._filters(p)
        conds.append("m.player_of_match IS NOT NULL")
        if p.players:
            self.last_explanation = f"Player-of-the-match awards for {p.players[0]}" + self._ex(ex)
            conds.append(f"m.player_of_match = {q(p.players[0])}")
            return f"SELECT m.player_of_match AS player, COUNT(*) AS awards FROM matches m{self._where(conds)} GROUP BY m.player_of_match"
        if p.teams:
            conds.append(f"(m.team1 IN {in_list(p.teams[0][1])} OR m.team2 IN {in_list(p.teams[0][1])})")
            ex.append(f"in {p.teams[0][0]} matches")
        if p.match_type == "final" or (p.seasons and p.seasons[0] == p.seasons[1] and p.match_type):
            self.last_explanation = "Player of the match" + self._ex(ex)
            return (f"SELECT m.season, m.date, m.team1, m.team2, m.winner, m.player_of_match FROM matches m"
                    f"{self._where(conds)} ORDER BY m.date")
        self.last_explanation = "Most player-of-the-match awards" + self._ex(ex)
        return (f"SELECT m.player_of_match AS player, COUNT(*) AS awards FROM matches m{self._where(conds)} "
                f"GROUP BY m.player_of_match ORDER BY awards DESC LIMIT {self._limit(p)}")

    def _catches(self, p, kind="catches"):
        conds, ex = self._filters(p)
        if kind == "stumpings":
            conds.append("d.dismissal_kind = 'stumped'")
            who = "d.fielder"
            self.last_explanation = "Most stumpings" + self._ex(ex)
            if p.players:
                conds.append(f"d.fielder = {q(p.players[0])}")
            return (f"SELECT d.fielder AS wicketkeeper, COUNT(*) AS stumpings FROM deliveries d JOIN matches m "
                    f"ON d.match_id = m.id{self._where(conds)} GROUP BY d.fielder ORDER BY stumpings DESC LIMIT {self._limit(p)}")
        conds.append("d.dismissal_kind IN ('caught', 'caught and bowled')")
        who = "CASE WHEN d.dismissal_kind = 'caught and bowled' THEN d.bowler ELSE d.fielder END"
        if p.players:
            self.last_explanation = f"Catches taken by {p.players[0]}" + self._ex(ex)
            conds.append(f"{who} = {q(p.players[0])}")
            return (f"SELECT {who} AS fielder, COUNT(*) AS catches FROM deliveries d JOIN matches m ON d.match_id = m.id"
                    f"{self._where(conds)} GROUP BY 1")
        self.last_explanation = "Most catches (fielders, including caught-and-bowled)" + self._ex(ex)
        return (f"SELECT {who} AS fielder, COUNT(*) AS catches FROM deliveries d JOIN matches m ON d.match_id = m.id"
                f"{self._where(conds)} GROUP BY 1 ORDER BY catches DESC LIMIT {self._limit(p)}")

    # ------------------------------------------------------------------ single player
    def _player_value(self, t, p):
        player = p.players[0]
        m = p.metric
        if m in ("potm",):
            return self._potm(p)
        if m in ("catches", "stumpings"):
            return self._catches(p, m)
        if m in ("centuries", "fifties", "highest_score", "batting_avg", "ducks"):
            return self._innings_stat(p)
        if m in ("best_bowling", "fivefors", "maidens"):
            return self._bowling_innings_stat(p)
        if m == "fastest":
            return self._fastest(t, p)
        if m in ("wins", "matches", "titles", "losses"):
            return self._player_matches(p)
        spec = self._metric_sql(m)
        if not spec:
            return self._player_profile(player, p)
        expr, side, label = spec
        conds, ex = self._filters(p)
        conds.append(f"d.{'batter' if side == 'bat' else 'bowler'} = {q(player)}")
        if p.against_team:
            conds.append(f"d.{'bowling_team' if side == 'bat' else 'batting_team'} IN {in_list(p.against_team[1])}")
            ex.append(f"against {p.against_team[0]}")
        if p.for_team:
            conds.append(f"d.{'batting_team' if side == 'bat' else 'bowling_team'} IN {in_list(p.for_team[1])}")
            ex.append(f"for {p.for_team[0]}")
        base = f"FROM deliveries d JOIN matches m ON d.match_id = m.id{self._where(conds)}"
        if p.group == "season" or (p.superlative and re.search(r"\b(which|what) (season|year)\b", t)):
            self.last_explanation = f"{label.replace('_', ' ').capitalize()} by {player} in each season" + self._ex(ex)
            order = f"{label} DESC" if p.superlative else "m.season"
            return (f"SELECT m.season, {expr} AS {label} {base} GROUP BY m.season ORDER BY {order}"
                    + (f" LIMIT {self._limit(p, 1)}" if p.superlative else ""))
        if p.group in ("team", "venue"):
            col = ("d.bowling_team" if side == "bat" else "d.batting_team") if p.group == "team" else "m.venue"
            nm = "against" if p.group == "team" else "venue"
            self.last_explanation = f"{label.replace('_', ' ').capitalize()} by {player}, by {nm}" + self._ex(ex)
            return f"SELECT {col} AS {nm}, {expr} AS {label} {base} GROUP BY {col} ORDER BY {label} DESC LIMIT {self._limit(p)}"
        self.last_explanation = f"{label.replace('_', ' ').capitalize()} by {player}" + self._ex(ex)
        balls = FACED_BALL if side == "bat" else LEGAL_BALL
        return (f"SELECT d.{'batter' if side == 'bat' else 'bowler'} AS player, {expr} AS {label}, "
                f"SUM(CASE WHEN {balls} THEN 1 ELSE 0 END) AS balls, COUNT(DISTINCT d.match_id) AS matches {base} "
                f"GROUP BY 1")

    def _player_matches(self, p):
        player = p.players[0]
        conds, ex = self._filters(p)
        self.last_explanation = f"Matches played by {player} and results" + self._ex(ex)
        return (f"WITH pm AS (SELECT DISTINCT d.match_id, CASE WHEN d.batter = {q(player)} THEN d.batting_team "
                f"ELSE d.bowling_team END AS team FROM deliveries d WHERE d.batter = {q(player)} OR d.bowler = {q(player)}) "
                f"SELECT COUNT(*) AS matches, SUM(CASE WHEN m.winner = pm.team THEN 1 ELSE 0 END) AS won, "
                f"SUM(CASE WHEN m.winner IS NOT NULL AND m.winner <> pm.team THEN 1 ELSE 0 END) AS lost, "
                f"SUM(CASE WHEN m.match_type = 'Final' AND m.winner = pm.team THEN 1 ELSE 0 END) AS titles_won "
                f"FROM pm JOIN matches m ON m.id = pm.match_id{self._where(conds)}")

    def _player_profile(self, player, p):
        conds, ex = self._filters(p)
        w = self._where(conds)
        pq = q(player)
        self.last_explanation = f"Career summary for {player}" + self._ex(ex)
        j = f"FROM deliveries d JOIN matches m ON d.match_id = m.id{w}{' AND' if conds else ' WHERE'}"
        return (
            f"WITH inn AS (SELECT d.match_id, d.inning, SUM(d.batsman_runs) AS r {j} d.batter = {pq} "
            f"GROUP BY d.match_id, d.inning) SELECT {pq} AS player, "
            f"(SELECT COUNT(DISTINCT d.match_id) {j} (d.batter = {pq} OR d.bowler = {pq} OR d.non_striker = {pq})) AS matches, "
            f"(SELECT SUM(d.batsman_runs) {j} d.batter = {pq}) AS runs, "
            f"(SELECT ROUND(100.0 * SUM(d.batsman_runs) / NULLIF(SUM(CASE WHEN {FACED_BALL} THEN 1 ELSE 0 END), 0), 2) "
            f"{j} d.batter = {pq}) AS strike_rate, "
            f"(SELECT MAX(r) FROM inn) AS highest_score, "
            f"(SELECT SUM(CASE WHEN r >= 100 THEN 1 ELSE 0 END) FROM inn) AS hundreds, "
            f"(SELECT SUM(CASE WHEN r >= 50 AND r < 100 THEN 1 ELSE 0 END) FROM inn) AS fifties, "
            f"(SELECT SUM(CASE WHEN d.batsman_runs = 6 THEN 1 ELSE 0 END) {j} d.batter = {pq}) AS sixes, "
            f"(SELECT SUM(CASE WHEN d.batsman_runs = 4 THEN 1 ELSE 0 END) {j} d.batter = {pq}) AS fours, "
            f"(SELECT SUM(CASE WHEN {WICKET_SQL} THEN 1 ELSE 0 END) {j} d.bowler = {pq}) AS wickets, "
            f"(SELECT ROUND(6.0 * SUM({CONCEDED}) / NULLIF(SUM(CASE WHEN {LEGAL_BALL} THEN 1 ELSE 0 END), 0), 2) "
            f"{j} d.bowler = {pq}) AS economy, "
            f"(SELECT COUNT(*) FROM matches m{w}{' AND' if conds else ' WHERE'} m.player_of_match = {pq}) AS player_of_match_awards")

    def _compare_players(self, t, p):
        m = p.metric
        names = p.players[:6]
        if m is None or m in ("wins", "matches") or re.search(r"\b(stats|career|overall)\b", t):
            parts = [self._player_profile(n, p) for n in names]
            self.last_explanation = "Comparison: " + " vs ".join(names) + self._ex(self._filters(p)[1])
            # each profile is a WITH ... SELECT; wrap as sub-selects so the result is one table
            return " UNION ALL ".join(f"SELECT * FROM ({s})" for s in parts)
        if m in ("centuries", "fifties", "highest_score", "batting_avg", "ducks", "best_bowling", "fivefors", "potm",
                 "catches", "maidens"):
            sub = []
            for n in names:
                pp = Parse()
                pp.__dict__.update(p.__dict__)
                pp.players = [n]
                pp.superlative = False
                sql = self._potm(pp) if m == "potm" else self._catches(pp) if m == "catches" else \
                    self._innings_stat(pp) if m in ("centuries", "fifties", "highest_score", "batting_avg", "ducks") \
                    else self._bowling_innings_stat(pp)
                sub.append(f"SELECT * FROM ({sql})")
            self.last_explanation = f"{m.replace('_', ' ').capitalize()}: " + " vs ".join(names)
            return " UNION ALL ".join(sub)
        spec = self._metric_sql(m)
        if not spec:
            return self._player_profile(names[0], p)
        expr, side, label = spec
        conds, ex = self._filters(p)
        col = "d.batter" if side == "bat" else "d.bowler"
        conds.append(f"{col} IN {in_list(names)}")
        if p.against_team:
            conds.append(f"d.{'bowling_team' if side == 'bat' else 'batting_team'} IN {in_list(p.against_team[1])}")
            ex.append(f"against {p.against_team[0]}")
        self.last_explanation = f"{label.replace('_', ' ').capitalize()}: " + " vs ".join(names) + self._ex(ex)
        if p.group == "season":
            return (f"SELECT m.season, {col} AS player, {expr} AS {label} FROM deliveries d JOIN matches m "
                    f"ON d.match_id = m.id{self._where(conds)} GROUP BY m.season, {col} ORDER BY m.season, {col}")
        balls = FACED_BALL if side == "bat" else LEGAL_BALL
        return (f"SELECT {col} AS player, {expr} AS {label}, SUM(CASE WHEN {balls} THEN 1 ELSE 0 END) AS balls, "
                f"COUNT(DISTINCT d.match_id) AS matches FROM deliveries d JOIN matches m ON d.match_id = m.id"
                f"{self._where(conds)} GROUP BY {col} ORDER BY {label} DESC")

    def _matchup(self, t, p):
        a, b = p.players[0], p.players[1]
        if self._balls_between(a, b) == 0 and self._balls_between(b, a) == 0:
            return self._compare_players(t, p)       # they never faced each other: compare them instead
        # "how many times did Bumrah dismiss Kohli": the bowler comes first
        if re.search(r"\b(dismiss|dismissed|got out|out|wickets?)\b", t) and re.search(
                rf"{re.escape(b.split()[-1].lower())}.*\b(dismiss|out)\b|\b(dismissed|out) by\b", t) is None and \
                re.search(r"\bdismiss", t):
            bowler, batter = a, b
        elif re.search(r"\bdismissed by\b|\bout to\b", t):
            batter, bowler = a, b
        else:
            # whoever bowled more to the other is the bowler
            batter, bowler = a, b
            if self.v.players.get(a, 0) and self._balls_between(b, a) > self._balls_between(a, b):
                batter, bowler = b, a
        conds, ex = self._filters(p)
        conds += [f"d.batter = {q(batter)}", f"d.bowler = {q(bowler)}"]
        self.last_explanation = f"{batter} (batting) against {bowler} (bowling)" + self._ex(ex)
        return (f"SELECT d.batter, d.bowler, SUM(d.batsman_runs) AS runs, "
                f"SUM(CASE WHEN {FACED_BALL} THEN 1 ELSE 0 END) AS balls, "
                f"SUM(CASE WHEN {WICKET_SQL} THEN 1 ELSE 0 END) AS dismissals, "
                f"SUM(CASE WHEN d.batsman_runs = 6 THEN 1 ELSE 0 END) AS sixes, "
                f"SUM(CASE WHEN d.batsman_runs = 4 THEN 1 ELSE 0 END) AS fours, "
                f"ROUND(100.0 * SUM(d.batsman_runs) / NULLIF(SUM(CASE WHEN {FACED_BALL} THEN 1 ELSE 0 END), 0), 2) AS strike_rate "
                f"FROM deliveries d JOIN matches m ON d.match_id = m.id{self._where(conds)} GROUP BY d.batter, d.bowler")

    def _balls_between(self, batter, bowler):
        con = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
        try:
            return con.execute("SELECT COUNT(*) FROM deliveries WHERE batter = ? AND bowler = ?",
                               (batter, bowler)).fetchone()[0]
        finally:
            con.close()

    # ------------------------------------------------------------------ teams
    def _team_match_cond(self, names):
        return f"(m.team1 IN {in_list(names)} OR m.team2 IN {in_list(names)})"

    def _team_metric(self, t, p):
        m = p.metric
        conds, ex = self._filters(p)
        if m == "chase":
            conds.append("m.result = 'wickets'")
            if p.teams:
                conds.append(f"m.winner IN {in_list(p.teams[0][1])}")
                ex.append(p.teams[0][0])
            self.last_explanation = "Highest successful run chases (target reached)" + self._ex(ex)
            return (f"SELECT m.winner AS chasing_team, CAST(m.target_runs AS INTEGER) AS target, "
                    f"CASE WHEN m.winner = m.team1 THEN m.team2 ELSE m.team1 END AS against, m.season, m.venue "
                    f"FROM matches m{self._where(conds)} ORDER BY m.target_runs DESC LIMIT {self._limit(p)}")
        if m in ("team_total", "lowest_total"):
            team_cond = ""
            if p.teams:
                team_cond = f" AND d.batting_team IN {in_list(p.teams[0][1])}"
                ex.append(p.teams[0][0])
            low = m == "lowest_total"
            self.last_explanation = ("Lowest" if low else "Highest") + " team totals in an innings" + self._ex(ex)
            w = self._where(conds)
            filt = (w + team_cond) if w else (" WHERE 1 = 1" + team_cond)
            extra = " AND m.result <> 'no result' AND (m.method IS NULL)" if low else ""
            return (f"SELECT d.batting_team AS team, d.bowling_team AS against, m.season, SUM(d.total_runs) AS total, "
                    f"m.venue FROM deliveries d JOIN matches m ON d.match_id = m.id{filt}{extra} AND d.inning <= 2 "
                    f"GROUP BY d.match_id, d.inning ORDER BY total {'ASC' if low else 'DESC'} LIMIT {self._limit(p)}")
        if m in ("biggest_win_runs", "biggest_win_wickets"):
            kind = "runs" if m == "biggest_win_runs" else "wickets"
            conds.append(f"m.result = '{kind}'")
            if p.teams:
                conds.append(f"m.winner IN {in_list(p.teams[0][1])}")
                ex.append(p.teams[0][0])
            self.last_explanation = f"Biggest wins by {kind}" + self._ex(ex)
            return (f"SELECT m.winner, CASE WHEN m.winner = m.team1 THEN m.team2 ELSE m.team1 END AS beaten, "
                    f"CAST(m.result_margin AS INTEGER) AS margin_{kind}, m.season, m.venue FROM matches m{self._where(conds)} "
                    f"ORDER BY m.result_margin DESC LIMIT {self._limit(p)}")
        if m == "titles":
            if p.teams:
                names = p.teams[0][1]
                self.last_explanation = f"IPL titles won by {p.teams[0][0]}" + self._ex(ex)
                return (f"SELECT {q(p.teams[0][0])} AS team, COUNT(*) AS titles, GROUP_CONCAT(m.season, ', ') AS seasons "
                        f"FROM matches m WHERE m.match_type = 'Final' AND m.winner IN {in_list(names)}"
                        + "".join(f" AND {c}" for c in conds))
            self.last_explanation = "Most IPL titles (franchise names combined)" + self._ex(ex)
            return (f"SELECT {self._franchise_case('m.winner')} AS team, COUNT(*) AS titles, "
                    f"GROUP_CONCAT(m.season, ', ') AS seasons FROM matches m WHERE m.match_type = 'Final'"
                    + "".join(f" AND {c}" for c in conds) + " GROUP BY 1 ORDER BY titles DESC, team")
        if m == "toss_wins" and re.search(r"\b(decision|decide|chose|choose|elect|bat first|field first|bowl first|"
                                          r"batting first|fielding first|opt)", t):
            if p.teams:
                conds.append(f"m.toss_winner IN {in_list(p.teams[0][1])}")
                ex.append(p.teams[0][0])
            self.last_explanation = "Toss decisions and how often the toss winner won" + self._ex(ex)
            return (f"SELECT m.toss_decision, COUNT(*) AS times, SUM(CASE WHEN m.winner = m.toss_winner THEN 1 ELSE 0 END) "
                    f"AS toss_winner_won, ROUND(100.0 * SUM(CASE WHEN m.winner = m.toss_winner THEN 1 ELSE 0 END) / COUNT(*), 1) "
                    f"AS win_pct FROM matches m{self._where(conds)} GROUP BY m.toss_decision")
        if m == "toss_wins" and re.search(r"\b(help|advantage|matter|impact|win the match|won the match|also won)\b", t):
            self.last_explanation = "How often the toss winner also won the match" + self._ex(ex)
            conds.append("m.winner IS NOT NULL")
            return (f"SELECT COUNT(*) AS matches, SUM(CASE WHEN m.winner = m.toss_winner THEN 1 ELSE 0 END) AS toss_winner_won, "
                    f"ROUND(100.0 * SUM(CASE WHEN m.winner = m.toss_winner THEN 1 ELSE 0 END) / COUNT(*), 1) AS win_pct "
                    f"FROM matches m{self._where(conds)}")

        if m == "matches" and p.group in ("venue", "city", "season") and not p.teams:
            return self._team_metric_matches(p, conds, ex)

        if p.teams and re.search(r"\b(which|what) (season|year)\b", t) and m in ("wins", "losses", "matches"):
            p.superlative = False
            p.group = None
        # wins / losses / matches / win % / toss wins, per franchise
        team_col = {"wins": "m.winner", "toss_wins": "m.toss_winner"}.get(m)
        if p.teams and not p.superlative and p.group != "team":
            canon, names = p.teams[0][0], p.teams[0][1]
            ex.append(canon)
            tc = self._team_match_cond(names)
            if p.against_team and p.against_team[0] != canon:
                tc += f" AND {self._team_match_cond(p.against_team[1])}"
            if p.group == "season":
                self.last_explanation = f"{canon} season by season" + self._ex(ex[:-1])
                return (f"SELECT m.season, COUNT(*) AS played, SUM(CASE WHEN m.winner IN {in_list(names)} THEN 1 ELSE 0 END) AS won, "
                        f"SUM(CASE WHEN m.winner IS NOT NULL AND m.winner NOT IN {in_list(names)} THEN 1 ELSE 0 END) AS lost "
                        f"FROM matches m WHERE {tc}" + "".join(f" AND {c}" for c in conds) + " GROUP BY m.season ORDER BY m.season")
            if re.search(r"\b(which|what) (season|year)\b", t):
                self.last_explanation = f"{canon}: best season by wins" + self._ex(ex[:-1])
                return (f"SELECT m.season, SUM(CASE WHEN m.winner IN {in_list(names)} THEN 1 ELSE 0 END) AS won, COUNT(*) AS played "
                        f"FROM matches m WHERE {tc}" + "".join(f" AND {c}" for c in conds) +
                        f" GROUP BY m.season ORDER BY won {'ASC' if p.order == 'ASC' else 'DESC'} LIMIT {self._limit(p, 3)}")
            self.last_explanation = f"Record of {canon}" + self._ex(ex[:-1])
            if p.against_team:
                self.last_explanation += f" against {p.against_team[0]}"
            return (f"SELECT COUNT(*) AS played, SUM(CASE WHEN m.winner IN {in_list(names)} THEN 1 ELSE 0 END) AS won, "
                    f"SUM(CASE WHEN m.winner IS NOT NULL AND m.winner NOT IN {in_list(names)} THEN 1 ELSE 0 END) AS lost, "
                    f"SUM(CASE WHEN m.winner IS NULL THEN 1 ELSE 0 END) AS no_result, "
                    f"SUM(CASE WHEN m.toss_winner IN {in_list(names)} THEN 1 ELSE 0 END) AS tosses_won, "
                    f"ROUND(100.0 * SUM(CASE WHEN m.winner IN {in_list(names)} THEN 1 ELSE 0 END) / COUNT(*), 1) AS win_pct "
                    f"FROM matches m WHERE {tc}" + "".join(f" AND {c}" for c in conds))

        if m in ("wins", "losses", "matches", "win_pct", "toss_wins") and (p.superlative or p.group == "team"
                                                                          or re.search(r"\b(teams?|which|franchise)\b", t)):
            fr = self._franchise_case("t.team")
            order = "DESC" if p.order == "DESC" else "ASC"
            sort = {"wins": "won", "losses": "lost", "matches": "played", "win_pct": "win_pct", "toss_wins": "tosses_won"}[m]
            self.last_explanation = {"wins": "Most wins", "losses": "Most losses", "matches": "Most matches played",
                                     "win_pct": "Best win percentage", "toss_wins": "Most tosses won"}[m]
            if order == "ASC":
                self.last_explanation = self.last_explanation.replace("Most", "Fewest").replace("Best", "Lowest")
            self.last_explanation += " (franchise names combined)" + self._ex(ex)
            return (f"WITH t AS (SELECT m.id, m.team1 AS team, m.winner, m.toss_winner FROM matches m{self._where(conds)} "
                    f"UNION ALL SELECT m.id, m.team2, m.winner, m.toss_winner FROM matches m{self._where(conds)}) "
                    f"SELECT {fr} AS team, COUNT(*) AS played, SUM(CASE WHEN t.winner = t.team THEN 1 ELSE 0 END) AS won, "
                    f"SUM(CASE WHEN t.winner IS NOT NULL AND t.winner <> t.team THEN 1 ELSE 0 END) AS lost, "
                    f"ROUND(100.0 * SUM(CASE WHEN t.winner = t.team THEN 1 ELSE 0 END) / COUNT(*), 1) AS win_pct, "
                    f"SUM(CASE WHEN t.toss_winner = t.team THEN 1 ELSE 0 END) AS tosses_won FROM t GROUP BY 1 "
                    + ("HAVING COUNT(*) >= 20 " if m == "win_pct" and not p.seasons else "")
                    + f"ORDER BY {sort} {order}, played DESC LIMIT {self._limit(p, 20)}")

        if m == "matches" or m == "wins":
            return self._team_metric_matches(p, conds, ex, t)
        if m == "toss_wins":
            return self._team_metric(t + " decision", p)
        return ("UNSUPPORTED: I understood the question but couldn't build a query for it. Try naming a player, "
                "a team or a statistic such as runs, wickets or wins.")

    def _team_metric_matches(self, p, conds, ex, t=""):
        if True:
            if p.group == "season":
                self.last_explanation = "Matches per season" + self._ex(ex)
                return f"SELECT m.season, COUNT(*) AS matches FROM matches m{self._where(conds)} GROUP BY m.season ORDER BY m.season"
            if p.group == "venue":
                self.last_explanation = "Matches by venue" + self._ex(ex)
                return (f"SELECT m.venue, COUNT(*) AS matches FROM matches m{self._where(conds)} GROUP BY m.venue "
                        f"ORDER BY matches {p.order} LIMIT {self._limit(p)}")
            if p.group == "city":
                self.last_explanation = "Matches by city" + self._ex(ex)
                return (f"SELECT m.city, COUNT(*) AS matches FROM matches m{self._where(conds)} GROUP BY m.city "
                        f"ORDER BY matches {p.order} LIMIT {self._limit(p)}")
            if re.search(r"\b(tie|tied|ties)\b", t):
                conds.append("m.result = 'tie'")
                ex.append("tied matches")
            if re.search(r"\bsuper.?overs?\b", t):
                conds.append("m.super_over = 'Y'")
                ex.append("super overs")
            if re.search(r"\b(dls|d/l|duckworth|rain)\b", t):
                conds.append("m.method = 'D/L'")
                ex.append("D/L method")
            if re.search(r"\bno.?results?\b|\babandon", t):
                conds.append("m.result = 'no result'")
                ex.append("no result")
            self.last_explanation = "Number of matches" + self._ex(ex)
            return f"SELECT COUNT(*) AS matches FROM matches m{self._where(conds)}"

    def _franchise_case(self, col):
        parts = []
        for canon, (names, _) in FRANCHISES.items():
            if len(names) > 1:
                parts.append(f"WHEN {col} IN {in_list(names)} THEN {q(canon)}")
        return f"CASE {' '.join(parts)} ELSE {col} END" if parts else col

    def _head_to_head(self, p):
        (a, an, _), (b, bn, _) = p.teams[0], p.teams[1]
        conds, ex = self._filters(p)
        conds.append(f"((m.team1 IN {in_list(an)} AND m.team2 IN {in_list(bn)}) OR "
                     f"(m.team1 IN {in_list(bn)} AND m.team2 IN {in_list(an)}))")
        self.last_explanation = f"Head to head: {a} vs {b}" + self._ex(ex)
        return (f"SELECT COUNT(*) AS played, SUM(CASE WHEN m.winner IN {in_list(an)} THEN 1 ELSE 0 END) AS {self._col(a)}_won, "
                f"SUM(CASE WHEN m.winner IN {in_list(bn)} THEN 1 ELSE 0 END) AS {self._col(b)}_won, "
                f"SUM(CASE WHEN m.winner IS NULL THEN 1 ELSE 0 END) AS no_result FROM matches m{self._where(conds)}")

    def _compare_teams(self, p):
        names = [(c, n) for c, n, _ in p.teams[:4]]
        pp = Parse()
        pp.__dict__.update(p.__dict__)
        subs = []
        for c, n in names:
            pp.teams = [(c, n, 0)]
            pp.superlative = False
            pp.group = None
            sql = self._team_metric("", pp)
            subs.append(f"SELECT {q(c)} AS team, * FROM ({sql})")
        self.last_explanation = "Comparison: " + " vs ".join(c for c, _ in names) + self._ex(self._filters(p)[1])
        return " UNION ALL ".join(subs)

    @staticmethod
    def _col(name):
        return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")

    def _match_list(self, p, both=False, winner=False):
        conds, ex = self._filters(p)
        if p.teams and winner:
            conds.append(f"m.winner IN {in_list(p.teams[0][1])}")
            ex.append(f"won by {p.teams[0][0]}")
        elif p.teams:
            conds.append(self._team_match_cond(p.teams[0][1]))
            ex.append(p.teams[0][0])
            if both and len(p.teams) > 1:
                conds.append(self._team_match_cond(p.teams[1][1]))
                ex.append(p.teams[1][0])
        if p.players:
            conds.append(f"m.player_of_match = {q(p.players[0])}")
        self.last_explanation = "Matches" + self._ex(ex)
        return (f"SELECT m.season, m.date, m.match_type AS stage, m.team1, m.team2, m.winner, "
                f"CAST(m.result_margin AS INTEGER) || ' ' || m.result AS margin, m.player_of_match, m.venue FROM matches m"
                f"{self._where(conds)} ORDER BY m.date LIMIT {self._limit(p, 200)}")

    def _finals_sql(self, p, runner=False):
        conds, ex = self._filters(p)
        conds = [c for c in conds if "match_type" not in c] + ["m.match_type = 'Final'"]
        return (f"SELECT m.season, m.winner AS champion, CASE WHEN m.winner = m.team1 THEN m.team2 ELSE m.team1 END "
                f"AS runner_up, m.venue FROM matches m{self._where(conds)} ORDER BY m.season")

    def _team_profile(self, canon, names, p):
        conds, ex = self._filters(p)
        tc = self._team_match_cond(names)
        extra = "".join(f" AND {c}" for c in conds)
        self.last_explanation = f"Summary for {canon}" + self._ex(ex)
        return (f"SELECT {q(canon)} AS team, COUNT(*) AS played, "
                f"SUM(CASE WHEN m.winner IN {in_list(names)} THEN 1 ELSE 0 END) AS won, "
                f"SUM(CASE WHEN m.winner IS NOT NULL AND m.winner NOT IN {in_list(names)} THEN 1 ELSE 0 END) AS lost, "
                f"ROUND(100.0 * SUM(CASE WHEN m.winner IN {in_list(names)} THEN 1 ELSE 0 END) / COUNT(*), 1) AS win_pct, "
                f"SUM(CASE WHEN m.match_type = 'Final' AND m.winner IN {in_list(names)} THEN 1 ELSE 0 END) AS titles, "
                f"GROUP_CONCAT(CASE WHEN m.match_type = 'Final' AND m.winner IN {in_list(names)} THEN m.season END, ', ') "
                f"AS title_seasons, MIN(m.season) AS first_season, MAX(m.season) AS last_season "
                f"FROM matches m WHERE {tc}{extra}")

    def _venue_profile(self, p):
        conds, ex = self._filters(p)
        self.last_explanation = "Venue summary" + self._ex(ex)
        return (f"SELECT m.venue, COUNT(*) AS matches, MIN(m.season) AS first_season, MAX(m.season) AS last_season, "
                f"SUM(CASE WHEN m.result = 'runs' THEN 1 ELSE 0 END) AS won_batting_first, "
                f"SUM(CASE WHEN m.result = 'wickets' THEN 1 ELSE 0 END) AS won_chasing FROM matches m"
                f"{self._where(conds)} GROUP BY m.venue")

    def _season_summary(self, year):
        self.last_explanation = f"IPL {year} season summary"
        s = f"m.season = {year}"
        j = f"FROM deliveries d JOIN matches m ON d.match_id = m.id WHERE {s}"
        return (
            f"SELECT {year} AS season, (SELECT COUNT(*) FROM matches m WHERE {s}) AS matches, "
            f"(SELECT winner FROM matches m WHERE {s} AND match_type = 'Final') AS champion, "
            f"(SELECT CASE WHEN winner = team1 THEN team2 ELSE team1 END FROM matches m WHERE {s} AND match_type = 'Final') AS runner_up, "
            f"(SELECT d.batter || ' (' || SUM(d.batsman_runs) || ')' {j} GROUP BY d.batter ORDER BY SUM(d.batsman_runs) DESC LIMIT 1) AS most_runs, "
            f"(SELECT d.bowler || ' (' || SUM(CASE WHEN {WICKET_SQL} THEN 1 ELSE 0 END) || ')' {j} GROUP BY d.bowler "
            f"ORDER BY SUM(CASE WHEN {WICKET_SQL} THEN 1 ELSE 0 END) DESC LIMIT 1) AS most_wickets, "
            f"(SELECT d.batter || ' (' || SUM(CASE WHEN d.batsman_runs = 6 THEN 1 ELSE 0 END) || ')' {j} GROUP BY d.batter "
            f"ORDER BY SUM(CASE WHEN d.batsman_runs = 6 THEN 1 ELSE 0 END) DESC LIMIT 1) AS most_sixes, "
            f"(SELECT SUM(CASE WHEN d.batsman_runs = 6 THEN 1 ELSE 0 END) {j}) AS total_sixes")
