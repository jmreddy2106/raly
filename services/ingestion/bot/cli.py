"""CLI entrypoint for the Raly Open-Access DOI & PDF Collection Bot."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from services.ingestion.bot.collector import OpenAccessCollectorBot
from services.ingestion.metadata.normalizer import SUPPORTED_PUBLISHERS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Collect open-access research papers by DOI or publisher and download permitted PDFs."
    )
    parser.add_argument(
        "--target",
        type=int,
        default=5000,
        help="Target number of open-access papers to collect (default: 5000).",
    )
    parser.add_argument(
        "--publishers",
        type=str,
        default=",".join(SUPPORTED_PUBLISHERS),
        help="Comma-separated publishers (default: arxiv,mdpi,springer,acm,ieee).",
    )
    parser.add_argument(
        "--query",
        type=str,
        default="artificial intelligence",
        help="Search query for open-access discovery.",
    )
    parser.add_argument(
        "--dois-file",
        type=Path,
        default=None,
        help="Optional newline-delimited file of DOIs to collect instead of discovery.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/pdfs"),
        help="Directory to store downloaded PDFs and metadata.jsonl (default: data/pdfs).",
    )
    parser.add_argument(
        "--no-download",
        action="store_true",
        help="Collect metadata only without downloading PDFs.",
    )
    parser.add_argument(
        "--vectorize",
        action="store_true",
        help="Persist papers to PostgreSQL and index downloaded PDFs into pgvector.",
    )
    parser.add_argument(
        "--database-url",
        type=str,
        default=None,
        help="Optional SQLAlchemy database URL (defaults to DATABASE_URL env var).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.vectorize:
        from packages.database import (
            create_db_engine,
            create_session_factory,
            init_database,
            session_scope,
        )
        from packages.database.repositories.paper_repository import PaperRepository
        from services.search.pipeline import PaperVectorizationPipeline
        from services.search.vector_store.pgvector_store import PgVectorStore

        engine = create_db_engine(args.database_url)
        init_database(engine)
        session_factory = create_session_factory(engine)
        with session_scope(session_factory) as session:
            repo = PaperRepository(session)
            vector_store = PgVectorStore(session)
            pipeline = PaperVectorizationPipeline(vector_store=vector_store)

            def _index_on_save(paper):
                if paper.download_status == "downloaded" and paper.pdf_uri:
                    chunk_count = pipeline.index_pdf(
                        paper_id=paper.paper_id,
                        pdf_path=paper.pdf_uri,
                        metadata={"publisher": paper.publisher, "doi": paper.doi},
                    )
                    db_paper = repo.get_by_paper_id(paper.paper_id)
                    if db_paper is not None:
                        db_paper.vector_status = "indexed" if chunk_count > 0 else "failed"

            bot = OpenAccessCollectorBot(
                output_dir=args.output_dir,
                paper_repo=repo,
                on_paper_saved=_index_on_save,
            )
            try:
                summary = _run_bot(bot, args)
            finally:
                bot.close()
    else:
        bot = OpenAccessCollectorBot(output_dir=args.output_dir)
        try:
            summary = _run_bot(bot, args)
        finally:
            bot.close()

    print(
        f"Job {summary.job_id} finished: collected={summary.collected_count}, "
        f"downloaded={summary.downloaded_count}, skipped={summary.skipped_count}, "
        f"failed={summary.failed_count}, per_publisher={summary.per_publisher}"
    )
    return 0


def _run_bot(bot: OpenAccessCollectorBot, args: argparse.Namespace):
    if args.dois_file is not None:
        dois = [
            line.strip()
            for line in args.dois_file.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        return bot.collect_from_doi_list(dois, download_pdfs=not args.no_download)
    publishers = [p.strip() for p in args.publishers.split(",") if p.strip()]
    return bot.collect_open_access_corpus(
        target_count=args.target,
        publishers=publishers,
        query=args.query,
        download_pdfs=not args.no_download,
    )


if __name__ == "__main__":
    sys.exit(main())
