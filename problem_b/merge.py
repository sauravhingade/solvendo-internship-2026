import json
answers = []
for f in ("batch1_answers.json", "batch2_answers.json", "batch3_answers.json"):
    answers += json.load(open(f, encoding="utf-8"))

# keep one entry per claim_id (last one wins), sorted
by_id = {a["claim_id"]: a for a in answers}
final = [by_id[k] for k in sorted(by_id)]
json.dump(final, open("answers.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)

cs = [a["confidence"] for a in final]
out = {
    "expected_correct": round(sum(cs)),
    "expected_brier": round(sum(c*1.5*(1-c)**2 + (1-c)*(0.5+1.5*c*c) for c in cs)/len(cs), 3),
    "how_you_measured": ("I checked each claim against the official document it names (UN Treaty "
        "Collection status pages, treaty texts, WTO and NATO pages) and gave a verdict plus a confidence. "
        "Expected correct is the sum of my stated confidences; expected Brier is computed from those "
        "confidences with the task formula, assuming they are calibrated. Claims resting only on "
        "anonymous or confidential sources are marked unverifiable."),
}
json.dump(out, open("claims_check.json", "w"), indent=2)
print(len(final), "answers;", out["expected_correct"], "expected correct; brier", out["expected_brier"])