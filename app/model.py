import csv
import json
from pathlib import Path

from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
POLICY = json.loads((ROOT / "policy.json").read_text())
VERSIONS = ("baseline", "v1", "v2")


def valid(text):
    return isinstance(text, str) and 0 < len(text) <= POLICY["max_chars"] and bool(text.strip()) and text.isprintable()


def rows(path):
    with (ROOT / path).open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def train(version):
    if version not in VERSIONS:
        raise ValueError(version)
    if version == "baseline":
        model = make_pipeline(CountVectorizer(), MultinomialNB())
    else:
        features = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)
        model = make_pipeline(features, LogisticRegression(C=1 if version == "v1" else 4,
                                                         random_state=POLICY["seed"]))
    data = rows("data/train.csv")
    return model.fit([r["text"] for r in data], [r["label"] for r in data])


def evaluate(model):
    cases = rows("eval/cases.csv")
    results = []
    for case in cases:
        text = case["text"]
        prediction = model.predict([text])[0] if valid(text) else "reject"
        results.append(dict(id=case["id"], expected=case["expected"], predicted=prediction,
                            correct=bool(prediction == case["expected"])))
    good = [r for r in results if r["expected"] != "reject"]
    bad = [r for r in results if r["expected"] == "reject"]
    return dict(accuracy=sum(r["correct"] for r in good) / len(good),
                invalid_ok=bool(bad) and all(r["correct"] for r in bad), cases=results)


def passes(report):
    return report["accuracy"] >= POLICY["min_accuracy"] and report["invalid_ok"]
