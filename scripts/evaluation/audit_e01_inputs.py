"""Check pilot inputs against permitted E01 demos and E00 development only."""

import json

import yaml
from scripts.inference.e00 import digest, read_json, write_json

from domainprompt.data.leakage import check_encoder, compare, embed
from domainprompt.prompting.e01 import AREA, CONFIG, ROOT, train_examples, validate_cases


def main() -> None:
    policy = yaml.safe_load(CONFIG.read_text(encoding="utf8"))
    development = ROOT / "experiments/E00_original_model/development.json"
    source = AREA / "pilot_validation.json"
    permission = AREA / "demo_review.json"
    cases = read_json(source)["cases"]
    validate_cases(cases)
    demos = train_examples(policy, read_json(permission))
    if len(demos) != 4:
        raise ValueError("Need both approved demo groups")
    texts = [(c["group"], "pilot", c["prompt"]) for c in cases]
    refs = [(key.split("-")[0], "demo", value[0]) for key, value in sorted(demos.items())]
    refs.extend(("E00-" + r["id"], "E00", r["prompt"]) for r in read_json(development)["cases"])
    config = yaml.safe_load((ROOT / "configs/datasets/phase02.yaml").read_text(encoding="utf8"))
    params = config["audit"]
    check_encoder(config["encoder_revision"])
    vectors, truncated = embed(texts + refs, params)
    if truncated:
        raise ValueError("Input unexpectedly truncated")
    result = compare(texts, refs, vectors, params)
    report = {k: result[k] for k in ("comparisons", "maximum", "exact_matches", "review")}
    report.update(
        encoder=config["encoder_revision"],
        precision="cpu-fp32",
        params=params,
        data_sha256=digest(source),
        e00_sha256=digest(development),
        permission_sha256=digest(permission),
        train_manifest_sha256=policy["train_manifest_sha256"],
    )
    target = AREA / "input_audit.json"
    if target.exists():
        if read_json(target) != report:
            raise ValueError("Audit differs")
    else:
        write_json(target, report)
    print(json.dumps(report["comparisons"]), len(report["review"]))


if __name__ == "__main__":
    main()
