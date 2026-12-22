"""Exact script text + whisper timings -> [[word, start, end], ...]. align(script_words, whisper_json)"""
import difflib, json, re


def align(script, path):
    ws = [(w["word"].strip(), w["start"], w["end"]) for s in json.load(open(path))["segments"] for w in s["words"]]
    n = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    a, b = [n(x) for x in script], [n(w[0]) for w in ws]
    out = [None] * len(script)
    for op, i0, i1, j0, j1 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            for i in range(i0, i1):
                out[i] = [script[i], ws[j0 + i - i0][1], ws[j0 + i - i0][2]]
        elif i1 > i0:                                                    # misheard names: share the time span
            assert j1 > j0, script[i0:i1]
            t0, t1, k = ws[j0][1], ws[j1 - 1][2], i1 - i0
            for i in range(i0, i1):
                q = i - i0
                out[i] = [script[i], ws[j0 + q][1], ws[j0 + q][2]] if j1 - j0 == k else [script[i], t0 + (t1 - t0) * q / k, t0 + (t1 - t0) * (q + 1) / k]
    return [[w, round(s, 2), round(e, 2)] for w, s, e in out]
