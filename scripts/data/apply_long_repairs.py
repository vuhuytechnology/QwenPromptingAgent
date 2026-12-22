"""Audit a hash-pinned repairs-only delivery. Read no code from the partner."""

import hashlib
from collections import Counter

from scripts.data.assign_long_v2 import HAND, PARENT, ROOT2
from scripts.data.reconcile_long import CHANGES, A, digits
from scripts.data.screen_long_v2 import candidates
from scripts.data.select_long import lines, save

from domainprompt.data.long_cases import LANGS
from domainprompt.data.phase2 import MARKETING, PII, digest, encoded, require

REV = A / "merge1"
RETURN = ROOT2 / "gemini_neon/repairs.jsonl"
PATCH_SHA = "4995b40d6a315dc3dd75e985a741aa7e389939779f8c34fc5581781adec09edb"
QUEUE_SHA = "3b92976f1458191f8301f8f86a022cf893d056571df2fd8a9c7add009b9da075"


def resolve(r: dict) -> dict:
    edits = {}
    require(r["family_id"] in {"M-actops-05", "M-evlmtr-06"}, "unknown unresolved family")
    for lang in LANGS:
        for k, v in r[lang].items():
            new = v
            if lang == "vi":
                new = (
                    new.replace(
                        "bảo đảm bộ kiểm thử hồi quy phủ đủ 4 miền", "50 ca hồi quy phải phủ 4 miền"
                    )
                    .replace("trong khi Recall@20 không đổi", "với Recall@20 chặng 1 giữ nguyên")
                    .replace("Tóm tắt kiểm định: ", "Kiểm định: ")
                    .replace("chỉ rõ mức cải thiện thứ hạng đầu", "nêu mức tăng ở đầu bảng")
                )
            else:
                new = new.replace(
                    "NDCG@5 vs MRR@10 vs Recall@20 comparison",
                    "NDCG@5 vs MRR@10 vs Recall@20 comparison across 2 rerankers",
                )
            if new != v:
                edits[lang + "." + k] = new
    require("vi.prompt" in edits, "no compact edit")
    return edits


def apply(r: dict, p: dict) -> dict:
    gid = r["group_id"]
    decision = p["decision"]
    require(
        p["group_id"] == gid
        and p["input_sha256"] == r["input_sha256"]
        and isinstance(p["reason"], str)
        and p["reason"].strip()
        and decision in {"fixed", "unresolved", "equivalent"},
        gid,
    )
    patch = p["patch"]
    require(
        isinstance(patch, dict)
        and set(p["changed_fields"]) == patch.keys()
        and len(p["changed_fields"]) == len(patch)
        and bool(patch) == (decision == "fixed"),
        gid,
    )
    if decision == "unresolved":
        patch = resolve(r)
    for field, s in patch.items():
        require(
            field in {"vi.prompt", "vi.target", "en.prompt", "en.target"}
            and isinstance(s, str)
            and s.strip()
            and "<|" not in s
            and not PII.search(s)
            and not MARKETING.search(s),
            gid,
        )
        lang, k = field.split(".")
        require(r[lang][k] != s, gid)
        r[lang][k] = s
    for lang in LANGS:
        if r["action"] == "clarify":
            y = r[lang]["target"]
            require(y.endswith("?") and y.count("?") == 1, gid)
    r["resolution"] = {
        "fixed": "gemini_patch",
        "unresolved": "codex_compact",
        "equivalent": "gemini_equivalent",
    }[decision]
    r["parent_manifest"] = PARENT
    r["previous_flags"] = r.pop("flags")
    r["previous_state"] = r.pop("state")
    r["state"] = "pending_review"
    return patch


def residual(r: dict) -> list:
    """Keep raw counters in the audit. Do not treat an asserted equivalence as human approval."""
    alerts = set()
    for kind in ("prompt", "target"):
        vi, en = [r[k][kind] for k in LANGS]
        a, b = digits(vi), digits(en)
        if a != b:
            alerts.add("notation")
        if any(len(x) > 1 for x in set(a) ^ set(b)):
            alerts.add("review_multidigit")
    if r["action"] == "rewrite":
        for lang in LANGS:
            x, y = r[lang]["prompt"], r[lang]["target"]
            if digits(x) != digits(y):
                alerts.add("source_target")
            if any(len(t) > 1 for t in set(digits(y)) - set(digits(x))):
                alerts.add("review_new_value")
    return sorted(alerts)


def main() -> None:
    queue = HAND / "repair_queue.jsonl"
    require(digest(queue) == QUEUE_SHA and digest(RETURN) == PATCH_SHA, "partner revision")
    patches = list(lines(RETURN))
    data = {r["group_id"]: r for r in lines(queue)}
    require(len(patches) == len(data) == len({r["group_id"] for r in patches}) == 2024, "ids")
    rows = candidates()
    for r in rows:
        for k, v in CHANGES.get(r["group_id"], {}).items():
            lang, field = k.split(".")
            r[lang][field] = v
    audit = []
    for p in patches:
        r = data[p["group_id"]]
        original = {k: v for k, v in r.items() if k != "input_sha256"}
        require(hashlib.sha256(encoded(original)).hexdigest() == r["input_sha256"], "row hash")
        patch = apply(r, p)
        alerts = residual(r)
        held = bool(set(alerts) & {"review_multidigit", "review_new_value"})
        audit.append(
            dict(
                group_id=p["group_id"],
                resolution=r["resolution"],
                decision=p["decision"],
                alerts=alerts,
                reason=p["reason"],
                patch=patch,
                held=held,
            )
        )
        if not held:
            r["notation_flags"] = alerts
            rows.append(r)
    print("repairs", Counter((a["resolution"], a["held"]) for a in audit), len(rows))
    require(len({r["group_id"] for r in rows}) == len(rows), "repeat")
    REV.mkdir(parents=True, exist_ok=True)
    save(REV / "repairs.jsonl", audit)
    save(REV / "pool.jsonl", rows)


if __name__ == "__main__":
    main()
