"""Human-readable console output for evaluation reports."""


def print_report(report, title=None):
    if title:
        print(title)
    print("Aggregate scores:", report.get("scores", {}))
    for item in report.get("examples", []):
        print(f"{item.get('id', '')} [{item.get('mode', report.get('mode', ''))}] {item.get('question', '')}")
        print("  ranked sources:", item.get("sources", []))
        print("  scores:", item.get("scores", {}))
