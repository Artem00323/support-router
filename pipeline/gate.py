import sys
import json

from app.model import evaluate, passes, train

if __name__ == "__main__":
    report = evaluate(train(sys.argv[1]))
    print(json.dumps(report, indent=2))
    sys.exit(0 if passes(report) else 1)
