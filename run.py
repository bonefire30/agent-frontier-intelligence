"""AFI Entry Point"""
import argparse
import os
import time
from datetime import datetime

# Load .env file if present (for TWITTER_COOKIE, DEEPSEEK_API_KEY, etc.)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv not installed, rely on real environment variables


def run_weekly_memo(from_db=False):
    """Run weekly frontier memo generation with progress output.

    Args:
        from_db: If True, skip collect/normalize/extract stages and load
                 all data from DB. Use this to re-generate insights from
                 already-collected data without re-crawling.
    """
    print(f"AFI Weekly Memo - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    initial_state = {
        "topic": "Agent Engineering Frontier",
        "run_id": f"weekly-{datetime.now().strftime('%Y%m%d')}",
        "status": "initialized",
        "collected_docs": [],
        "normalized_docs": [],
        "extracted_claims": [],
        "frontier_topics": [],
        "weekly_memo": "",
        "error": "",
        "from_db": from_db,
    }

    start_time = time.time()

    if from_db:
        # ---- from-db mode: skip collect/normalize/extract, go straight to analyze ----
        print("\n[from-db mode] Skipping collect — using data already in DB")
        print(f"       -> Use 'python run.py weekly' (without --from-db) to re-collect")

        # Stage 1: Analyze (loads from DB via from_db flag)
        print(f"\n[1/3] analyze       - Loading from DB...")
        stage_start = time.time()
        from pipeline.nodes import analyze_node
        state = analyze_node(initial_state)
        analyze_time = time.time() - stage_start
        topics_count = len(state.get("frontier_topics", []))
        print(f"       -> Loaded {topics_count} frontier topics in {analyze_time:.1f}s")

        # Stage 2: Generate Insights
        print(f"\n[2/3] generate_insights - Generating insights (LLM)...")
        stage_start = time.time()
        from pipeline.nodes import generate_insights_node
        state.update(generate_insights_node(state))
        insights_time = time.time() - stage_start
        summary_len = len(state.get("weekly_summary", "") or "")
        briefs_count = len(state.get("topic_briefs", []))
        deep_count = len(state.get("deep_analysis", []))
        print(f"       -> A类摘要{summary_len}字, B类{briefs_count}条, C类{deep_count}条 in {insights_time:.1f}s")

        # Stage 3: Output
        print(f"\n[3/3] output        - Generating weekly memo...")
        stage_start = time.time()
        from pipeline.nodes import output_node
        state = output_node(state)
        output_time = time.time() - stage_start
        print(f"       -> Generated in {output_time:.1f}s")

        total_time = time.time() - start_time
        print("\n" + "=" * 60)
        print(f"Total time: {total_time:.1f}s ({total_time/60:.1f} min)")
        print(f"       -> (skip collect={True}, extract={True})")

    else:
        # ---- full pipeline mode ----

        # Stage 1: Collect
        print("\n[1/6] collect       - Collecting from GitHub/Twitter...")
        stage_start = time.time()
        from pipeline.nodes import collect_node
        state = collect_node(initial_state)
        collect_time = time.time() - stage_start
        docs_count = len(state.get("collected_docs", []))
        print(f"       -> Collected {docs_count} docs in {collect_time:.1f}s")

        # Stage 2: Normalize
        print(f"\n[2/6] normalize     - Deduplicating...")
        stage_start = time.time()
        from pipeline.nodes import normalize_node
        state = normalize_node(state)
        norm_time = time.time() - stage_start
        norm_count = len(state.get("normalized_docs", []))
        print(f"       -> Deduplicated to {norm_count} docs in {norm_time:.1f}s")

        # Stage 3: Extract
        print(f"\n[3/6] extract       - Extracting claims (LLM)...")
        stage_start = time.time()
        from pipeline.nodes import extract_node
        state = extract_node(state)
        extract_time = time.time() - stage_start
        claims_count = len(state.get("extracted_claims", []))
        print(f"       -> Extracted {claims_count} claims in {extract_time:.1f}s")

        # Stage 4: Analyze
        print(f"\n[4/6] analyze       - Detecting frontier topics...")
        stage_start = time.time()
        from pipeline.nodes import analyze_node
        state = analyze_node(state)
        analyze_time = time.time() - stage_start
        topics_count = len(state.get("frontier_topics", []))
        print(f"       -> Found {topics_count} frontier topics in {analyze_time:.1f}s")

        # Stage 5: Generate Insights
        print(f"\n[5/6] generate_insights - Generating insights (LLM)...")
        stage_start = time.time()
        from pipeline.nodes import generate_insights_node
        state.update(generate_insights_node(state))
        insights_time = time.time() - stage_start
        summary_len = len(state.get("weekly_summary", "") or "")
        briefs_count = len(state.get("topic_briefs", []))
        deep_count = len(state.get("deep_analysis", []))
        print(f"       -> A类摘要{summary_len}字, B类{briefs_count}条, C类{deep_count}条 in {insights_time:.1f}s")

        # Stage 6: Output
        print(f"\n[6/6] output        - Generating weekly memo...")
        stage_start = time.time()
        from pipeline.nodes import output_node
        state = output_node(state)
        output_time = time.time() - stage_start
        print(f"       -> Generated in {output_time:.1f}s")

        total_time = time.time() - start_time
        print("\n" + "=" * 60)
        print(f"Total time: {total_time:.1f}s ({total_time/60:.1f} min)")

    memo = state.get("weekly_memo", "")
    if memo:
        print("\n" + memo)
    else:
        print("\nWarning: No memo generated. Check errors above.")

    return state


def run_extract(args):
    """
    Run extract stage independently (decoupled from collect).
    Reads raw tweets from a state file produced by collect.
    """
    import json

    print(f"AFI Extract - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    state_file = args.state
    if not state_file:
        print("Error: --state is required")
        return

    # Load state file
    try:
        with open(state_file, encoding="utf-8") as f:
            state_payload = json.load(f)
        files = state_payload.get("files", [])
        print(f"\nLoaded state from: {state_file}")
        print(f"       -> {len(files)} raw tweet files")
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"Error: failed to load state file: {e}")
        return

    initial_state = {
        "topic": "Agent Engineering Frontier",
        "run_id": f"extract-{datetime.now().strftime('%Y%m%d%H%M')}",
        "raw_tweet_files": files,
        "collected_docs": [],
        "normalized_docs": [],
        "extracted_claims": [],
        "frontier_topics": [],
        "weekly_memo": "",
        "error": ""
    }

    start_time = time.time()

    print(f"\n[1/2] extract     - Extracting claims (LLM)...")
    stage_start = time.time()
    from pipeline.nodes import extract_node
    state = extract_node(initial_state)
    extract_time = time.time() - stage_start
    claims_count = len(state.get("extracted_claims", []))
    print(f"       -> Extracted {claims_count} claims in {extract_time:.1f}s")

    print(f"\n[2/2] analyze     - Detecting frontier topics...")
    stage_start = time.time()
    from pipeline.nodes import analyze_node
    state = analyze_node(state)
    analyze_time = time.time() - stage_start
    topics_count = len(state.get("frontier_topics", []))
    print(f"       -> Found {topics_count} frontier topics in {analyze_time:.1f}s")

    total_time = time.time() - start_time
    print("\n" + "=" * 60)
    print(f"Total time: {total_time:.1f}s ({total_time/60:.1f} min)")
    return state


def run_collect_arxiv(args):
    """Run ArXiv collection independently — decoupled from Twitter."""
    print(f"AFI ArXiv Collector - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    from config import ARXIV_KEYWORDS, ARXIV_CONFIG
    from collectors.arxiv_collector import ArxivCollector

    collector = ArxivCollector(
        keywords=ARXIV_KEYWORDS,
        max_results_per_keyword=ARXIV_CONFIG["max_results_per_keyword"],
        rate_limit_delay=ARXIV_CONFIG["rate_limit_delay"],
    )

    print(f"       Collecting {len(collector.keywords)} keywords...")
    print(f"       Max results per keyword: {collector.max_results}")
    print(f"       Rate limit delay: {collector.rate_limit_delay}s")

    start_time = time.time()
    saved = collector.collect_to_db()
    elapsed = time.time() - start_time

    print(f"       -> Saved {saved} ArXiv papers to DB in {elapsed:.1f}s")
    print()
    print("Done. Next: python run.py extract-arxiv")
    return saved


def run_extract_arxiv(args):
    """Run claim extraction on ArXiv papers already in DB — decoupled from collect."""
    print(f"AFI ArXiv Extract - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    from storage.doc_store import DocStore
    from extraction.claim_extractor import ClaimExtractor
    from storage import ClaimStore

    # Load all ArXiv docs from DB
    arxiv_docs = DocStore.get_by_source_type("arxiv", limit=1000)
    print(f"       Loaded {len(arxiv_docs)} ArXiv docs from DB")

    if not arxiv_docs:
        print("No ArXiv docs found in DB. Run: python run.py collect-arxiv")
        return 0

    # Filter out docs that already have claims (idempotency)
    claim_store = ClaimStore()
    docs_to_process = []
    skipped = 0
    for doc in arxiv_docs:
        if claim_store.get_by_doc_id(doc["doc_id"]):
            skipped += 1
        else:
            docs_to_process.append(doc)

    print(f"       {len(docs_to_process)} docs to extract ({skipped} already extracted)")

    if not docs_to_process:
        print("All ArXiv docs already have claims. Nothing to do.")
        return 0

    # Prepare for batch extraction
    extractor = ClaimExtractor()
    doc_id_contents = [
        (doc["doc_id"], doc["raw_content"], doc.get("signal_score", 0.6))
        for doc in docs_to_process
    ]

    # Batch extract
    print(f"       Extracting claims (batches of {extractor.batch_size})...")
    start_time = time.time()
    batch_results = extractor.extract_batch(doc_id_contents)
    elapsed = time.time() - start_time

    # Flatten and save claims
    all_claims = []
    for claims in batch_results:
        all_claims.extend(claims)

    saved = 0
    for claim in all_claims:
        try:
            claim_store.save(claim)
            saved += 1
        except Exception as e:
            print(f"Warning: failed to save claim: {e}")

    total_batches = (len(doc_id_contents) + extractor.batch_size - 1) // extractor.batch_size
    print(f"       -> Extracted {saved} claims from {len(docs_to_process)} docs in {elapsed:.1f}s ({total_batches} batches)")
    print()
    print("Done. Next: python run.py weekly --from-db")
    return saved


def run_collect(args):
    """Run collect stage only - crawls tweets, saves to raw_tweets/, writes state file."""
    print(f"AFI Collect - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    initial_state = {
        "topic": "Agent Engineering Frontier",
        "run_id": f"collect-{datetime.now().strftime('%Y%m%d%H%M')}",
        "incremental": getattr(args, "incremental", False),
        "force": getattr(args, "force", False),
        "collected_docs": [],
        "normalized_docs": [],
        "extracted_claims": [],
        "frontier_topics": [],
        "weekly_memo": "",
        "error": ""
    }

    start_time = time.time()
    stage_start = time.time()
    from pipeline.nodes import collect_node
    state = collect_node(initial_state)
    collect_time = time.time() - stage_start
    files_count = len(state.get("raw_tweet_files", []))
    state_file = state.get("state_file", "")
    print(f"       -> Saved {files_count} raw tweet files in {collect_time:.1f}s")
    print(f"       -> State: {state_file}")

    total_time = time.time() - start_time
    print("\n" + "=" * 60)
    print(f"Collect done in {total_time:.1f}s")
    print(f"\nNext: python run.py extract --state \"{state_file}\"")
    return state


def run_analyze(args):
    """Run analyze stage - generates insights from DB or fresh."""
    print(f"AFI Analyze - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    initial_state = {
        "topic": "Agent Engineering Frontier",
        "run_id": f"analyze-{datetime.now().strftime('%Y%m%d%H%M')}",
        "from_db": getattr(args, "from_db", False),
        "fresh": getattr(args, "fresh", False),
        "collected_docs": [],
        "normalized_docs": [],
        "extracted_claims": [],
        "frontier_topics": [],
        "weekly_memo": "",
        "error": ""
    }

    start_time = time.time()

    print(f"\n[1/4] analyze     - Analyzing topics...")
    stage_start = time.time()
    from pipeline.nodes import analyze_node
    state = analyze_node(initial_state)
    analyze_time = time.time() - stage_start
    topics_count = len(state.get("frontier_topics", []))
    print(f"       -> Analyzed {topics_count} topics in {analyze_time:.1f}s")

    print(f"\n[2/4] insights    - Generating insights (LLM)...")
    stage_start = time.time()
    from pipeline.nodes import generate_insights_node
    state.update(generate_insights_node(state))
    insights_time = time.time() - stage_start
    summary_len = len(state.get("weekly_summary", "") or "")
    briefs_count = len(state.get("topic_briefs", []))
    deep_count = len(state.get("deep_analysis", []))
    print(f"       -> A类摘要{summary_len}字, B类{briefs_count}条, C类{deep_count}条 in {insights_time:.1f}s")

    print(f"\n[3/4] output      - Generating memo...")
    stage_start = time.time()
    from pipeline.nodes import output_node
    state = output_node(state)
    output_time = time.time() - stage_start
    print(f"       -> Generated in {output_time:.1f}s")

    total_time = time.time() - start_time
    print("\n" + "=" * 60)
    print(f"Total time: {total_time:.1f}s ({total_time/60:.1f} min)")

    memo = state.get("weekly_memo", "")
    if memo:
        print("\n" + memo)
    else:
        print("\nWarning: No memo generated. Check errors above.")

    return state


def run_clean_github(args):
    """Remove all GitHub-sourced data from DB (docs, claims, topics)."""
    from storage import DocStore, ClaimStore, TopicStore

    print("AFI Clean GitHub Data")
    print("=" * 60)

    if not args.confirm:
        print("WARNING: This will permanently delete all GitHub-sourced data.")
        print("Run with --confirm to proceed.")
        return

    # Delete GitHub docs first
    deleted_docs = DocStore.delete_by_source_type("github")
    print(f"  Deleted {deleted_docs} GitHub docs")

    # Delete orphaned claims (claims whose doc_id is no longer in documents table)
    deleted_claims = ClaimStore.delete_orphaned()
    print(f"  Deleted {deleted_claims} orphaned claims")

    # Clear all topics (regenerated from remaining Twitter/ArXiv claims)
    try:
        deleted_topics = TopicStore.clear_all()
        print(f"  Cleared {deleted_topics} topic entries (will regenerate on next run)")
    except Exception as e:
        print(f"  Warning: failed to clear topics: {e}")

    print("\nGitHub data cleaned. DB now contains Twitter/ArXiv data only.")
    print("Run 'python run.py weekly --from-db' to regenerate topics and memo.")


def run_db_query(args):
    """Query the database directly without running pipeline."""
    from storage import DocStore, ClaimStore, TopicStore, MemoStore
    from storage.topic_store import iso_week_id

    if args.topic:
        keyword = " ".join(args.topic)
        print(f"\nSearching claims for: {keyword}")
        print("=" * 60)
        try:
            claims = ClaimStore.search(keyword, limit=args.limit)
            print(f"Found {len(claims)} claims:\n")
            for c in claims:
                print(f"[{c.get('sentiment', '?')}] {c.get('subject', '?')}: {c.get('content', '')[:100]}")
                print(f"  novelty={c.get('novelty', '?')} | {c.get('created_at', '')}")
                print()
        except Exception as e:
            print(f"Error: {e}")

    elif args.person:
        name = " ".join(args.person)
        print(f"\nSearching claims for person: {name}")
        print("=" * 60)
        try:
            claims = ClaimStore.search(name, limit=args.limit)
            filtered = [c for c in claims if name.lower() in c.get("subject", "").lower()]
            print(f"Found {len(filtered)} claims for {name}:\n")
            for c in filtered:
                print(f"[{c.get('sentiment', '?')}] {c.get('content', '')[:100]}")
                print(f"  novelty={c.get('novelty', '?')} | {c.get('created_at', '')}")
                print()
        except Exception as e:
            print(f"Error: {e}")

    elif args.week:
        week_id = args.week
        print(f"\nMemo for {week_id}:")
        print("=" * 60)
        try:
            memo = MemoStore.load(week_id)
            if memo:
                print(f"Topic: {memo.get('topic', '?')}")
                print(f"\nSummary:\n{memo.get('summary', '(no summary)')}")
                print(f"\nMemo:\n{memo.get('memo_content', '(no content)')}")
            else:
                print(f"No memo found for {week_id}")
        except Exception as e:
            print(f"Error: {e}")

    else:
        # List recent memos
        print("\nRecent weekly memos:")
        print("=" * 60)
        try:
            memos = MemoStore.list_memos(limit=args.limit)
            for m in memos:
                week = m.get("week_id", "?")
                summary = m.get("summary", "(no summary)")[:80]
                briefs = len(m.get("topic_briefs", []))
                print(f"  {week}: {summary}... ({briefs} briefs)")
        except Exception as e:
            print(f"Error: {e}")


def run_serve(args):
    """Start FastAPI + SSE web UI (uvicorn)."""
    import uvicorn

    host = getattr(args, "host", "127.0.0.1")
    port = getattr(args, "port", 8000)
    reload = getattr(args, "reload", False)
    print(f"AFI Web UI: http://{host}:{port}/")
    print("API docs: http://{0}:{1}/docs".format(host, port))
    uvicorn.run(
        "api.server:app",
        host=host,
        port=port,
        reload=reload,
    )


def run_agent(args):
    """Research Agent — ReAct loop with tools over Twitter pipeline data in PostgreSQL."""
    from storage import init_db
    from agent.research_agent import ResearchAgent

    try:
        init_db()
    except Exception as e:
        print(f"数据库初始化失败: {e}")
        return

    agent = ResearchAgent()

    if getattr(args, "interactive", False):
        print("AFI Research Agent（交互模式）。输入 quit / exit / q 退出。")
        print("=" * 60)
        while True:
            try:
                line = input("\n你: ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if not line or line.lower() in ("quit", "exit", "q"):
                break
            print("\n助手:\n")
            print(agent.run(line, verbose=True))
        return

    question = " ".join(getattr(args, "question", None) or []).strip()
    if not question:
        print("用法: python run.py agent \"你的问题\"")
        print("     python run.py agent -i   # 交互模式")
        return

    print(f"AFI Research Agent - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)
    print(agent.run(question, verbose=True))


def main():
    parser = argparse.ArgumentParser(description="Agent Frontier Intelligence")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # weekly subcommand
    weekly_parser = subparsers.add_parser("weekly", help="Generate weekly frontier memo (full pipeline)")
    weekly_parser.add_argument("--from-db", action="store_true",
                              help="Skip collect/extract — load from DB and regenerate insights only")

    # collect subcommand
    collect_parser = subparsers.add_parser("collect", help="Collect and process new documents")
    collect_parser.add_argument("--incremental", action="store_true",
                                help="Only collect new documents (skip existing)")
    collect_parser.add_argument("--force", action="store_true",
                                help="Force re-collection even if files already exist")

    # collect-arxiv subcommand (decoupled from Twitter)
    subparsers.add_parser("collect-arxiv", help="Collect ArXiv papers only (decoupled)")

    # extract subcommand (decoupled from collect)
    extract_parser = subparsers.add_parser("extract", help="Extract claims from collected raw tweets")
    extract_parser.add_argument("--state", required=True,
                                help="Path to state file from collect (e.g. .afi/state/collect_20260403T103000.json)")

    # extract-arxiv subcommand (decoupled from collect, for ArXiv papers in DB)
    subparsers.add_parser("extract-arxiv", help="Extract claims from ArXiv papers already in DB")

    # analyze subcommand
    analyze_parser = subparsers.add_parser("analyze", help="Analyze and generate memo")
    analyze_parser.add_argument("--from-db", action="store_true",
                               help="Load historical data from DB before analyzing")
    analyze_parser.add_argument("--fresh", action="store_true",
                               help="Force fresh analysis ignoring DB state")

    # query subcommand
    query_parser = subparsers.add_parser("query", help="Query stored intelligence")
    query_parser.add_argument("--topic", nargs="+", help="Search claims by topic keyword")
    query_parser.add_argument("--person", nargs="+", help="Search claims by person/entity name")
    query_parser.add_argument("--week", help="Show memo for specific week (e.g., 2026-W14)")
    query_parser.add_argument("--limit", type=int, default=20,
                            help="Maximum results to return (default 20)")

    # agent — Research Agent (Twitter intel DB + ReAct)
    agent_parser = subparsers.add_parser(
        "agent",
        help="Research Agent: answer questions using stored Twitter intelligence (tools + LLM)",
    )
    agent_parser.add_argument(
        "question",
        nargs="*",
        help="Natural-language question (e.g. MCP 最近有什么动态)",
    )
    agent_parser.add_argument(
        "-i", "--interactive",
        action="store_true",
        help="Interactive multi-turn session",
    )

    # serve — FastAPI + web UI
    serve_parser = subparsers.add_parser(
        "serve",
        help="Start web server (FastAPI + SSE agent UI at http://127.0.0.1:8000/)",
    )
    serve_parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind host (default 127.0.0.1)",
    )
    serve_parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port (default 8000)",
    )
    serve_parser.add_argument(
        "--reload",
        action="store_true",
        help="Enable auto-reload (dev)",
    )

    # clean-github subcommand
    clean_parser = subparsers.add_parser("clean-github", help="Remove all GitHub data from DB")
    clean_parser.add_argument("--confirm", action="store_true",
                            help="Must be set to actually delete data (safety flag)")

    args = parser.parse_args()

    if args.command == "weekly":
        run_weekly_memo(from_db=getattr(args, "from_db", False))
    elif args.command == "collect":
        run_collect(args)
    elif args.command == "collect-arxiv":
        run_collect_arxiv(args)
    elif args.command == "extract":
        run_extract(args)
    elif args.command == "extract-arxiv":
        run_extract_arxiv(args)
    elif args.command == "analyze":
        run_analyze(args)
    elif args.command == "query":
        run_db_query(args)
    elif args.command == "agent":
        run_agent(args)
    elif args.command == "serve":
        run_serve(args)
    elif args.command == "clean-github":
        run_clean_github(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
