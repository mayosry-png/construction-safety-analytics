"""activity_rules.py - one rule set, shared by the notebook and the dashboard build.

Ordered, first-match-wins buckets over the employer's free-text "what was the employee
doing before the incident" field (NEW_NAR_BEFORE_INCIDENT). This is a screening device,
not a validated taxonomy: 31% of narratives match nothing, and a different rule set would
move cases between buckets.
"""
import re

RULES = [
    ("Climbing / ladder, scaffold, roof",
     r"\bladders?\b|\bscaffold|\broof(ing|top)?\b|\bstaging\b|\bman ?lift\b|\bscissor lift\b|\bbucket truck\b"),
    ("Working at height or elevated",
     r"\belevat|\bplatform\b|\bmezzanine\b|\bopen(ing)? in (the )?floor|\bedge\b|\bbeam\b|"
     r"\bstructural steel\b|\biron ?work|\bjoist|\bdeck(ing)?\b|\bcatwalk\b|\bfloor opening\b"),
    ("Trenching, excavation, groundworks",
     r"\btrench|\bexcavat|\bdig(ging)?\b|\bbackfill|\bgrading\b|\bdirt\b|\bsoil\b|\bshovel|\bculvert|\bmanhole\b"),
    ("Powered tools and equipment",
     r"\bsaw\b|\bdrill\b|\bgrind|\bnail ?gun\b|\bcompactor\b|\bexcavator\b|\bbackhoe\b|\bskid ?steer\b|"
     r"\bforklift\b|\bcrane\b|\bhoist\b|\bmachin(e|ery)\b|\bsawzall\b|\bjackhammer\b|\bchop saw\b|\btorch\b|\bweld"),
    ("Driving, hauling, traffic",
     r"\bdriv(ing|er)\b|\btruck\b|\bvehicle\b|\broadway\b|\btraffic\b|\bhighway\b|\bhaul|\bdump truck\b|"
     r"\btravel(l)?ing\b|\bbacking\b"),
    ("Handling, lifting, carrying materials",
     r"\blift(ing)?\b|\bcarry(ing)?\b|\bcarried\b|\bload(ing)?\b|\bunload|\bstack|\bwheelbarrow\b|"
     r"\bmaterials?\b|\bpanel|\bpipe\b|\bbucket\b|\bbag\b|\bbox(es)?\b|\bdebris\b|\bsheet\b"),
    ("Installing, erecting, dismantling",
     r"\binstall|\berect|\bassembl|\bdismantl|\bfram(e|ing)\b|\bpour|\brebar\b|\bform ?work\b|"
     r"\bbolt|\bhang(ing)?\b|\bset(ting)? (a |the )?(steel|beam|panel|door|window)\b|\battach"),
    ("Finishing, coating, cleaning",
     r"\bpaint|\bfinish|\bdrywall\b|\bsand(ing)?\b|\bclean|\bsweep|\bcaulk|\binsulat|\bmud(ding)?\b|\btile\b"),
    ("Demolition or removal",
     r"\bdemoli|\btear ?(out|down)\b|\bremov(e|ing)\b|\bsalvage\b|\bwrecking\b"),
    ("Walking, standing, moving",
     r"\bwalk(ing)?\b|\bstand(ing)?\b|\bstep(ping)?\b|\bstairs\b|\bclimb(ing)? (the )?stairs\b|\bmoving\b"),
]

OTHER = "Not described"


def classify(text):
    t = str(text).lower()
    for name, pat in RULES:
        if re.search(pat, t):
            return name
    return OTHER
