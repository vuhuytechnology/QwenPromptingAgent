"""Build paired, unapproved DomainPrompt records from pinned metadata and authored prompts."""

import json
import random
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path

from .phase2 import (
    LANGUAGES,
    MARKETING,
    NEGATION,
    PII,
    ROOT,
    digest,
    normalized,
    read_config,
    require,
)

REV = "dp25-v1"
SEED = 42
CONFIG = ROOT / "configs/datasets"
CACHE = ROOT / "data/external" / REV
DEST = ROOT / "data/processed" / REV
DOMAINS = {
    "general": ("G", "city", "geo"),
    "cybersecurity": ("C", "control", "registry"),
    "software_engineering": ("S", "python", "stdlib"),
    "machine_learning": ("M", "sklearn", "api"),
}
AUDIENCES = [
    ("sinh viên năm nhất", "first-year students"),
    ("người mới", "beginners"),
    ("học viên cao học", "graduate students"),
    ("giáo viên", "teachers"),
    ("người tự học", "independent learners"),
    ("thực tập sinh", "interns"),
    ("học sinh cấp ba", "high school students"),
    ("tình nguyện viên", "volunteers"),
    ("nhân viên mới", "new employees"),
    ("trợ giảng", "teaching assistants"),
    ("thành viên câu lạc bộ", "club members"),
    ("người hướng dẫn", "mentors"),
]


def source_lock() -> dict:
    lock = json.loads((CONFIG / "dp25_sources.json").read_bytes())
    for meta in lock.values():
        for key in ("source", "license_file"):
            item = meta[key]
            require(digest(CACHE / item["file"]) == item["sha256"], item["file"])
    return lock


def public_topics(key: str, path: Path) -> Iterator[tuple]:
    text = path.read_text(encoding="utf-8")
    if key == "city":
        for feature in json.loads(text)["features"]:
            p = feature["properties"]
            if p["NAME_VI"] and p["NAME_EN"]:
                coords = {"lat": f"{p['LATITUDE']:.2f}", "lon": f"{p['LONGITUDE']:.2f}"}
                yield "places", p["NAME_VI"], p["NAME_EN"], str(p["NE_ID"]), coords
    elif key == "control":
        scope = "ac at au ca cm cp ia ir ma mp pe pl pm ps pt sr".split()
        excluded = "ca-8 ia-7 pe-21 pm-12 ac-7 pm-25 ac-14 ia-5 ia-6 ia-10 ia-13".split()
        for g in json.loads(text)["catalog"]["groups"]:
            if g["id"] not in scope:
                continue
            for c in g["controls"]:
                if c["id"].endswith("-1") or c["id"] in excluded:
                    continue
                if any(p["name"] == "status" and p["value"] == "withdrawn" for p in c["props"]):
                    continue
                name = f"{c['id'].upper()} ({c['title']})"
                yield (
                    "policy_" + g["id"],
                    "kiểm soát NIST " + name,
                    "NIST control " + name,
                    c["id"],
                    {},
                )
    elif key == "python":
        skip = set(
            """aifc antigravity asynchat asyncore audioop cgi cgitb chunk crypt
        distutils genericpath getpass hashlib hmac imghdr imp lib2to3 mailcap msilib
        netrc nis nntplib nt nturl2path opcode ossaudiodev pipes pickle pickletools pwd
        secrets smtpd sndhdr spwd sre_compile sre_constants sre_parse ssl sunau telnetlib
        this turtledemo uu xdrlib winreg pydoc_data""".split()
        )
        for name in re.findall(r'^"([a-z]\w*)"', text, re.M):
            if name not in skip:
                yield "stdlib", f"mô-đun Python «{name}»", f"the Python module «{name}»", name, {}
    else:
        module = ""
        for line in text.splitlines():
            if section := re.match(r'^    "(sklearn[\w.]*)":', line):
                module = section[1]
            elif item := re.fullmatch(r' +"([a-zA-Z]\w*)",', line):
                if not module or module in {
                    "sklearn.utils",
                    "sklearn.datasets",
                    "sklearn.exceptions",
                }:
                    continue
                name = module + "." + item[1]
                yield module, name, name, name, {}


def table(name: str) -> list[list[str]]:
    path = CONFIG / f"dp25_{name}.tsv"
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()]


def check_pair(uid: str, prompt: str, target: str, clarify: bool) -> None:
    for s in (prompt, target):
        require(s.strip() == unicodedata.normalize("NFC", s) == s and bool(s), uid + " Unicode")
        require(not PII.search(s) and not MARKETING.search(s), uid + " content")
        require("{" not in s and "}" not in s and "<|" not in s, uid + " marker")
    require(normalized(prompt) != normalized(target), uid + " unchanged")
    if clarify:
        require(target.count("?") == 1 and target.endswith("?"), uid + " question")
    else:
        require(not target.endswith("?"), uid + " action")
        nums = r"-?\d+(?:[.,]\d+)?"
        require(
            Counter(re.findall(nums, prompt)) == Counter(re.findall(nums, target)), uid + " numbers"
        )
        require(not NEGATION.search(prompt) or bool(NEGATION.search(target)), uid + " negation")


def patterns() -> dict:
    groups = defaultdict(list)
    for i, (kind, *forms) in enumerate(table("rewrite"), 1):
        groups[kind].append((f"R{i:03}", None, forms))
    for i, (kind, missing, *forms) in enumerate(table("clarify"), 1):
        groups["ask_" + kind].append((f"C{i:03}", missing, forms))
    return groups


def generate(lock: dict) -> Iterator[tuple[dict, dict, dict]]:
    rng = random.Random(SEED)
    system = read_config("experiments/e00_pilot.yaml")["system_prompt"]
    frames = patterns()
    seen, labels = set(), set()
    for domain, (short, key, specific) in DOMAINS.items():
        meta = lock[key]
        pool = list(public_topics(key, CACHE / meta["source"]["file"]))
        require(len({row[3] for row in pool}) == len(pool) >= 160, key + " pool")
        topics = rng.sample(pool, 160)
        topics += [
            (s, vi, en, f"topics:{i}", {})
            for i, (d, s, vi, en) in enumerate(table("topics"), 1)
            if d == domain
        ]
        require(len(topics) == 250, domain + " count")
        for i, (sub, vi, en, locator, extra) in enumerate(topics, 1):
            public = i <= 160
            family = f"DP25-{short}{i:03}"
            bucket = "city" if public and key == "city" else domain
            choices = [rng.choice(frames[k]) for k in ["learn", "edit", "facts"]]
            choices += rng.sample(frames[bucket], 2)
            choices += rng.sample(frames["applied"], 1 if public else 2)
            if public:
                choices.append(rng.choice(frames[specific]))
            choices += [rng.choice(frames["ask_" + k]) for k in ("source", "constraint", domain)]
            for j, (pattern, missing, forms) in enumerate(choices, 1):
                group = f"{family}-{j:02}"
                action = "clarify" if missing else "rewrite"
                audience = rng.choice(AUDIENCES)
                params = dict(
                    k=rng.randint(2, 6),
                    n=rng.randrange(70, 161, 10),
                    t=rng.randrange(10, 31, 5),
                    u=rng.randint(65, 120),
                    v=rng.randint(10, 60),
                    time=f"{rng.choice([8, 9, 10, 13, 14, 15]):02}:"
                    f"{rng.choice(['00', '15', '30', '45'])}",
                    room=f"B{rng.randint(10, 39)}",
                    other=f"A{rng.randint(10, 39)}",
                    **extra,
                )
                for idx, lang in enumerate(LANGUAGES):
                    uid = f"{group}-{lang}"
                    topic = (vi, en)[idx]
                    fields = dict(params, x=topic, a=audience[idx])
                    prompt, target = [s.format(**fields) for s in forms[2 * idx : 2 * idx + 2]]
                    check_pair(uid, prompt, target, bool(missing))
                    require(normalized(prompt) not in seen, uid + " duplicate input")
                    require(normalized(target) not in labels, uid + " duplicate output")
                    seen.add(normalized(prompt))
                    labels.add(normalized(target))
                    level = "medium"
                    if j in (1, 2, 8):
                        level = "easy"
                    if pattern in ("C009", "C010", "C029", "R024", "R063", "R065", "R067", "R068"):
                        level = "hard"
                    row = dict(
                        id=uid,
                        domain=domain,
                        subdomain=sub,
                        language=lang,
                        difficulty=level,
                        original_prompt=prompt,
                        source="original_synthetic" + ("+" + meta["name"] if public else ""),
                        source_revision=REV + ("+" + meta["revision"] if public else ""),
                        license="internal_review_only"
                        + (" / metadata: " + meta["license"] if public else ""),
                        created_at="2026-12-21T14:02:00+07:00",
                        user_intent=prompt if missing else target,
                        missing_information=[missing] if missing else [],
                        retrieved_context=[],
                        domain_knowledge=[],
                        prompt_techniques=[
                            "clarify_missing_constraint" if missing else "constraint_preservation"
                        ],
                        optimized_prompt=None if missing else target,
                        clarification_required=bool(missing),
                        clarification_questions=[target] if missing else [],
                        quality_score=None,
                        teacher_model="OpenAI Codex",
                        human_verified=False,
                    )
                    preview = dict(
                        parent_id=uid,
                        target=action,
                        approved_for_training=False,
                        messages=[
                            dict(role=r, content=s)
                            for r, s in (
                                ("system", system),
                                ("user", prompt),
                                ("assistant", target),
                            )
                        ],
                    )
                    trace = dict(
                        id=uid,
                        group_id=group,
                        family_id=family,
                        pattern=pattern,
                        origin=key if public else "authored",
                        locator=locator,
                    )
                    yield row, preview, trace
