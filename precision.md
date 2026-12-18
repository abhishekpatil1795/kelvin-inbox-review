# Phrase rule evaluation

207 synthetic messages. Each rule is scored against all other labels.
This measures phrase detection on a development set, not production triage accuracy.

Rule | TP | FP | FN | Precision | Recall
---|---:|---:|---:|---:|---:
safety | 47 | 0 | 0 | 100.0% | 100.0%
abuse | 36 | 0 | 0 | 100.0% | 100.0%
legal | 18 | 0 | 0 | 100.0% | 100.0%
invoice | 7 | 0 | 0 | 100.0% | 100.0%
sales | 6 | 0 | 0 | 100.0% | 100.0%
document | 12 | 0 | 0 | 100.0% | 100.0%
refund | 10 | 0 | 0 | 100.0% | 100.0%
cancel | 8 | 0 | 0 | 100.0% | 100.0%
install | 7 | 0 | 0 | 100.0% | 100.0%
chaser | 9 | 1 | 0 | 90.0% | 100.0%
