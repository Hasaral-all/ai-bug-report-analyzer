from analyzer import analyze_bug


def main():
    print("=== AI Bug Report Analyzer ===")
    bug_report = input("Enter bug report: ").strip()

    if not bug_report:
        print("Bug report cannot be empty.")
        return

    result = analyze_bug(bug_report)

    print("\nCategory:", result["category"])
    print("Severity:", result["severity"])
    print("Test Cases:")
    for number, test_case in enumerate(result["test_cases"], start=1):
        print(f"{number}. {test_case}")


if __name__ == "__main__":
    main()