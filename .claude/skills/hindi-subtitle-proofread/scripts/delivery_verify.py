"""核对交付副本与项目工作稿、核验报告、校对单是否一致，写 reviews/delivery-verification.json。

交付目录根下必须恰好有一个 .srt：初稿 hi-zh.srt，或校对修订后的 <原文件名>_hi-zh_v<N>.srt。
交付目录中若有 proofreading-report-v*.md，必须与项目 reviews/ 中的同名正本逐字相同；
已校对/ 下的项目必须至少有一份校对报告副本。

用法：python delivery_verify.py <项目目录> <交付目录> <reviews/review-vN.json> [--note 说明] [--stdout]
任一项为 false 时退出码为 1，此时不得推送。
"""
import datetime, glob, hashlib, json, os, re, subprocess, sys

project, delivery, review = sys.argv[1], sys.argv[2], sys.argv[3]
note = sys.argv[sys.argv.index("--note") + 1] if "--note" in sys.argv else ""
P = lambda p: os.path.join(project, p)
D = lambda p: os.path.join(delivery, p)
h = lambda f: hashlib.sha256(open(f, "rb").read()).hexdigest()
v = json.load(open(P("reviews/verification.json"), encoding="utf-8"))
m = json.load(open(P("manifest.json"), encoding="utf-8"))
r = json.load(open(P(review), encoding="utf-8"))
cand = h(P("drafts/hi-zh.srt"))
srts = sorted(os.path.basename(f) for f in glob.glob(D("*.srt")))
if len(srts) != 1:
    print(f"交付目录根下应恰好有一个 .srt，实际：{srts}")
    sys.exit(1)
delivered = srts[0]
name_ok = delivered == "hi-zh.srt" or re.fullmatch(r".+_hi-zh_v\d+\.srt", delivered) is not None
out = {
    "passed": None,
    "checked_at": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).replace(microsecond=0).isoformat(),
    "output": delivery, "candidate_sha256": cand,
    "source_cues": v["source_cues"], "candidate_cues": v["candidate_cues"],
    "delivered_file": delivered,
    "delivered_file_name_valid": name_ok,
    "draft_and_delivery_identical": cand == h(D(delivered)),
    "report_candidate_matches": bool(v["passed"]) and v["candidate_sha256"] == cand,
    "report_and_notes_copies_identical": h(P("reviews/verification.json")) == h(D("verification.json"))
        and h(P("reviews/translation-notes.md")) == h(D("translation-notes.md")),
    "preprocessed_source_unchanged": h(P("source/zh.srt")) == m["source_sha256"],
    "current_review_bound": r["candidate_sha256"] == cand,
}
if os.path.exists(P("source/original.srt")):
    out["raw_input_unchanged"] = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", P("source/original.srt")]).returncode == 0
if os.path.exists(P("reviews/readability.json")):
    out["current_readability_report_bound"] = json.load(open(P("reviews/readability.json"), encoding="utf-8")).get("candidate_sha256") == cand
reports = sorted(os.path.basename(f) for f in glob.glob(D("proofreading-report-v*.md")))
if reports or os.path.basename(os.path.dirname(os.path.abspath(delivery))) == "已校对":
    out["proofreading_reports"] = reports
    out["proofreading_report_copies_identical"] = bool(reports) and all(
        os.path.exists(P(f"reviews/{f}")) and h(P(f"reviews/{f}")) == h(D(f)) for f in reports)
if note:
    out["note"] = note
out["passed"] = all(val for val in out.values() if isinstance(val, bool))
print(json.dumps(out, ensure_ascii=False, indent=2))
if "--stdout" not in sys.argv:
    json.dump(out, open(P("reviews/delivery-verification.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
sys.exit(0 if out["passed"] else 1)
