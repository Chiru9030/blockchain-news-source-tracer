"""CLI and ASGI server entrypoint for NewsTrace Provenance Verifier."""

from __future__ import annotations

import argparse
import asyncio
import json

import uvicorn

from app.blockchain_ledger import BlockchainAnchorManager
from app.config import get_settings
from app.news_collector import NewsCollector
from app.provenance_engine import SourceProvenanceAnalyzer


async def _run_cli_trace(query: str) -> int:
    settings = get_settings()
    collector = NewsCollector(settings)
    analyzer = SourceProvenanceAnalyzer()
    blockchain = BlockchainAnchorManager(settings)

    feed = await collector.find_related_articles(query)
    analysis = analyzer.analyze_sources(feed["articles"], query=query)
    if not analysis:
        return 1
    receipt = blockchain.create_digest_and_receipt(query, analysis)
    print(
        json.dumps(
            {
                "query": query,
                "feed_mode": feed["feed_mode"],
                "original_article": analysis["original_article"],
                "confidence_score": analysis["confidence_score"],
                "receipt": receipt,
            },
            indent=2,
        )
    )
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="NewsTrace Decentralized Provenance CLI / API Server")
    parser.add_argument("query", nargs="?", help="Optional headline/topic to trace via CLI")
    args = parser.parse_args()

    if args.query:
        raise SystemExit(asyncio.run(_run_cli_trace(args.query)))

    settings = get_settings()
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.port, reload=False, log_level=settings.log_level.lower())


if __name__ == "__main__":
    main()
