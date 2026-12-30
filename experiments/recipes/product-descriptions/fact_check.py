"""Offline measurement for this catalogue. Run with the two saved JSONL paths."""
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from ekido_core.recipes import COLOURS, passes, rouge_l

HERE = Path(__file__).resolve().parent
FIELDS = ("name", "material", "colour", "size", "feature")
ALL, MISSING, FALSE, UNCLEAR = (
    "all facts, nothing false", "facts missing", "false or contradicted", "unclear"
)


def rows(split):
    with (HERE / f"{split}.csv").open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def normal(text):
    return re.sub(r"[\s‐‑–—-]+", " ", text.lower().replace("×", "x").replace("’", "'")).strip()


def parse(attributes):
    pairs = [part.partition(":") for part in attributes.split(";")]
    values = {normal(k): normal(v) for k, _, v in pairs}
    if "color" in values:
        values["colour"] = values.pop("color")
    if len(pairs) != 5 or set(values) != set(FIELDS) or not all(values.values()):
        raise ValueError("Expected five product attributes")
    return values


# Extend the catalogue vocabulary here. The first spelling is the catalogue value.
ALIASES = {
    "t shirt": ["tee", "tshirt"], "scarf": ["scarves"], "water bottle": ["waterbottle"],
    "crew neck": ["crewneck", "crew neckline"], "zip closure": ["zipper closure", "zip fastening"],
    "ruled pages": ["lined pages", "ruled paper", "lined paper"], "grid pages": ["grid paper"],
    "oak wood": ["oakwood"], "aluminium": ["aluminum"], "coconut fibre": ["coconut fiber"],
    "navy": ["navy blue"], "grey": ["gray"], "round neck": ["round neckline"],
}
EXTRA = {
    "material": "silk wool leather plastic metal steel rubber wood glass nylon acrylic denim rayon suede velvet satin fleece spandex lycra jute silicone copper brass",
    "colour": "ultraviolet crimson indigo lime turquoise lilac plum mauve violet",
    "feature": "v neck|long sleeves|sleeveless|button closure|square base|straight handle|narrow opening",
}
UNITS = {
    "ml": "ml|millilitres?|milliliters?", "l": "l|litres?|liters?", "cm": "cm|centimetres?|centimeters?",
    "mm": "mm|millimetres?|millimeters?", "m": "m|metres?|meters?", "inch": "inch|inches",
    "g": "g|grams?", "kg": "kg|kilograms?", "oz": "oz|ounces?", "lb": "lbs?|pounds?",
}
NUMBER = r"\d+(?:\.\d+)?"
SIZE = re.compile(rf"(?<![\w.])({NUMBER}(?: *x *{NUMBER})*) *({'|'.join(UNITS.values())})\b"
                  r"|(?<![\w'])\b(extra large|extra small|small|medium|large|x{0,3}[sl]|m|[ab]\d|single|double|queen|king|mini)\b")
HARD = re.compile(
    rf"[$₹£€] *{NUMBER}|\b(?:rs\.?|inr|usd|eur|gbp) *{NUMBER}|\b{NUMBER} *(?:%|percent\b|per cent\b|"
    r"(?:dollars?|rupees?|usd|inr|hours?|hrs?|minutes?|days?|years?|watts?|w|mah|pages?|pieces?|packs?|oz|ft|feet|volts?|v|amps?|mg|km|gsm|gb|mb|fl oz)\b)"
    r"|\b(?:water ?proof|water resistant|leak ?(?:proof|free)|prevents? (?:any )?(?:\w+ )?leaks?"
    r"|guarantee[ds]?|warrant(?:y|ies)|awards?(?: winning)?|organic|certified|eco friendly|bpa free"
    r"|machine washable|dishwasher safe|breathable(?! weave)|relaxed fit|hidden zip(?:per)?"
    r"|(?:keeps?|holds?) (?:its |their )?shape|not included|battery pack|usb port)\b"
)
NEGATIVE = re.compile(r"\b(?:not|no|never|without|non|lacks|lacking|isn't|aren't|doesn't|don't) "
                      r"(?:(?:made|of|from|in|a|an|the|size|have|has|with|feature|come|comes|pure|contain|include|use|any) )*$")


def vocabulary():
    words = {key: set() for key in FIELDS if key != "size"}
    for row in rows("train") + rows("test"):
        values = parse(row["attributes"])
        for key in words:
            words[key].add(values[key])
    words["colour"].update(COLOURS - {"gray"})
    for key, extra in EXTRA.items():
        words[key].update(extra.split("|") if "|" in extra else extra.split())
    patterns = {}
    for key, values in words.items():
        options = []
        for value in sorted(values, key=lambda word: (-len(word), word)):
            for form in [*ALIASES.get(value, []), value]:
                if key in ("name", "feature"):
                    form = form.removesuffix("s") + ("(?:es)?" if form.endswith(("box", "ch")) else "s?")
                if key == "feature":
                    form = form.replace(" ", r"(?:,? (?!(?:not|no|without|but|and) )\w+){0,2} ")
                options.append((value, form))
        regex = re.compile(r"\b(?:" + "|".join(f"({p})" for _, p in options) + r")\b")
        patterns[key] = regex, [value for value, _ in options]
    return patterns


PATTERNS = vocabulary()


def size(match):
    number, unit, label = match.groups()
    if label:
        return {"small": "s", "medium": "m", "large": "l",
                "extra large": "xl", "extra small": "xs"}.get(label, label)
    return number.replace(" ", "") + next(k for k, p in UNITS.items() if re.fullmatch(p, unit))


def check(attributes, answer):
    want = parse(attributes)
    text = normal(answer)
    fields = {}
    added = set()
    unsure = bool(re.search(r"\b(?:maybe|perhaps|possibly|might|uncertain|probably|either|"
                            r"not sure|could be|may be|unknown|unsure|not necessarily)\b", text))
    # A labelled value outside the vocabulary needs review, even if a known value also occurs.
    for label in re.finditer(r"\b(colou?r|material|size)\s*:\s*", text):
        key = label[1].replace("color", "colour")
        pattern = SIZE if key == "size" else PATTERNS[key][0]
        if not pattern.match(text, label.end()):
            unsure = True
    for key, expected in want.items():
        if key == "size":
            match = SIZE.fullmatch(expected)
            if not match:
                unsure = True
            expected = size(match) if match else expected
            hits = ((m, size(m)) for m in SIZE.finditer(text))
        else:
            regex, values = PATTERNS[key]
            if expected not in values:
                unsure = True
            hits = ((m, values[m.lastindex - 1]) for m in regex.finditer(text))
        state = "missing"
        first_end = None
        for m, value in hits:
            before = text[max(0, m.start() - 60):m.start()]
            after = text[m.end():m.end() + 30]
            # A general colour can refer back to a more specific shade.
            if key == "colour" and value == "blue" and expected == "navy" and state == "stated":
                if re.match(" " + re.escape(want["name"]) + r"\b", after) and re.search(
                        r"[.!?]", text[first_end:m.start()]):
                    continue
            if key == "material" and value == "canvas" and expected != value and after.startswith(" for "):
                if re.search(r"\b(?:a|the) (?:\w+ ){0,2}$", before):
                    continue
            if key == "colour" and re.search(r"\b(?:made|crafted) (?:of|from) $", before):
                if not PATTERNS["material"][0].match(after.lstrip()):
                    unsure = True
            if NEGATIVE.search(before) or re.match(r" free\b", after):
                if value == expected:
                    state = "contradicted"
                continue
            if value == expected:
                if state == "missing":
                    state = "stated"
                    first_end = m.end()
            else:
                state = "contradicted"
                added.add(f"{key}: {value}")
        fields[key] = state
    added.update(m.group() for m in HARD.finditer(text))
    # A less direct negative may have wider scope than the phrase matcher can resolve.
    if re.search(r"\b(?:not(?! only)|never|without|isn't|doesn't|aren't)\b", text):
        unsure = True
    if added or "contradicted" in fields.values():
        result = FALSE
    elif unsure:
        result = UNCLEAR
    elif "missing" in fields.values():
        result = MISSING
    else:
        result = ALL
    return {"result": result, "fields": fields, "added": sorted(added)}


def measure(path, ours):
    data = rows("train")[4::5]
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    if len(lines) != (60 if ours else 50):
        raise ValueError("Wrong answer count")
    output = []
    for i, line in enumerate(lines):
        saved = json.loads(line)
        attributes, ref = data[i]["attributes"], data[i]["description"]
        if ours:
            aligned = saved["index"] == i and attributes in saved["prompt"]
        else:
            aligned = saved["input_sha256"] == hashlib.sha256(attributes.encode()).hexdigest()
        if not aligned or saved["reference"] != ref:
            raise ValueError(f"Wrong row at {i}")
        answer = saved["answer"]
        output.append(dict(index=i, **check(attributes, answer),
                           passed=passes("product-descriptions", answer, ref),
                           overlap=rouge_l(answer, ref) >= 0.60))
    return output


def main(ours_path, hosted_path):
    ours, hosted = measure(ours_path, True), measure(hosted_path, False)
    print("set | all | missing | false | unclear | missing fields | today | overlap >= .60")
    for label, group in [("ours 60", ours), ("ours 50", ours[:50]), ("hosted 50", hosted)]:
        counts = Counter(r["result"] for r in group)
        missing = Counter(k for r in group for k, v in r["fields"].items() if v == "missing")
        print(label, *(counts[s] for s in (ALL, MISSING, FALSE, UNCLEAR)), dict(missing),
              sum(r["passed"] for r in group), sum(r["overlap"] for r in group), sep=" | ")
    folder = HERE.parents[1] / "results/product-fact-check-20261230"
    folder.mkdir(exist_ok=True)
    with (folder / "answers.jsonl").open("w", encoding="utf-8", newline="\n") as file:
        public = ("index", "result", "fields")
        for group, keys in [(ours, public + ("added", "passed")), (hosted, public)]:
            for r in group:
                print(json.dumps({k: r[k] for k in keys}), file=file)


if __name__ == "__main__":
    main(*sys.argv[1:])
