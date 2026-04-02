"""AFI Entry Point"""
import argparse
from pipeline.workflow import create_workflow
from output.query_cli import QueryCLI
from datetime import datetime


def run_weekly_memo():
    """Run weekly frontier memo generation"""
    print(f"AFI Weekly Memo Generation - {datetime.now().strftime('%Y-%m-%d')}")
    workflow = create_workflow()
    initial_state = {
        "topic": "Agent Engineering Frontier",
        "run_id": f"weekly-{datetime.now().strftime('%Y%m%d')}",
        "status": "initialized",
        "collected_docs": [],
        "normalized_docs": [],
        "extracted_claims": [],
        "frontier_topics": [],
        "weekly_memo": "",
        "error": ""
    }
    result = workflow.invoke(initial_state)
    print("\n" + result["weekly_memo"])
    return result


def run_query(args=None):
    """Run query CLI"""
    cli = QueryCLI()
    cli.run(args)


def main():
    parser = argparse.ArgumentParser(description="Agent Frontier Intelligence")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # weekly subcommand
    subparsers.add_parser("weekly", help="Generate weekly frontier memo")

    # query subcommand
    query_parser = subparsers.add_parser("query", help="Query builder or topic")
    query_parser.add_argument("--person", nargs="+", help="Query builder by name")
    query_parser.add_argument("--topic", nargs="+", help="Query topic by name")

    args = parser.parse_args()

    if args.command == "weekly":
        run_weekly_memo()
    elif args.command == "query":
        if args.person:
            run_query(["--person"] + args.person)
        elif args.topic:
            run_query(["--topic"] + args.topic)
        else:
            print("Usage: afi query --person <name> | --topic <topic>")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
