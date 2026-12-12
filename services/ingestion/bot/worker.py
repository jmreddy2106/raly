"""Continuous background worker that collects open-access papers and indexes them into pgvector."""

from __future__ import annotations

import logging
import os
import signal
import time

from packages.database import (
    create_db_engine,
    create_session_factory,
    init_database,
    session_scope,
)
from packages.database.repositories.paper_repository import PaperRepository
from services.ingestion.bot.collector import OpenAccessCollectorBot
from services.ingestion.metadata.normalizer import SUPPORTED_PUBLISHERS
from services.search.pipeline import PaperVectorizationPipeline
from services.search.vector_store.pgvector_store import PgVectorStore

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("raly.collector_worker")

DEFAULT_TOPICS = [
    "machine learning",
    "large language models",
    "computer vision",
    "clinical trials",
    "retrieval augmented generation",
    "software engineering",
    "bioinformatics",
    "graph neural networks",
]

_STOP_REQUESTED = False


def _handle_signal(signum: int, _frame: object) -> None:
    global _STOP_REQUESTED
    logger.info("Received signal %s; shutting down collector worker gracefully.", signum)
    _STOP_REQUESTED = True


def run_worker() -> None:
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    max_papers = int(os.getenv("RALY_COLLECTOR_MAX_PAPERS", "5000"))
    batch_size = int(os.getenv("RALY_COLLECTOR_BATCH_SIZE", "15"))
    interval_seconds = int(os.getenv("RALY_COLLECTOR_INTERVAL_SECONDS", "30"))
    pdf_dir = os.getenv("RALY_PDF_DIR", "data/pdfs")

    engine = create_db_engine(os.getenv("DATABASE_URL"))
    init_database(engine)
    session_factory = create_session_factory(engine)

    topic_idx = 0
    logger.info(
        "Starting continuous OA collector worker (max_papers=%s, batch_size=%s, interval=%ss, pdf_dir=%s)",
        max_papers,
        batch_size,
        interval_seconds,
        pdf_dir,
    )

    while not _STOP_REQUESTED:
        with session_scope(session_factory) as session:
            repo = PaperRepository(session)
            total_count = repo.count_papers()
            if total_count >= max_papers:
                logger.info(
                    "Target corpus size reached (%s/%s papers). Sleeping %ss.",
                    total_count,
                    max_papers,
                    interval_seconds * 4,
                )
                time.sleep(interval_seconds * 4)
                continue

        topic = DEFAULT_TOPICS[topic_idx % len(DEFAULT_TOPICS)]
        topic_idx += 1
        remaining = max_papers - total_count
        run_target = min(batch_size, remaining)

        logger.info("Collecting batch of %s OA papers for topic='%s'...", run_target, topic)
        try:
            with session_scope(session_factory) as session:
                repo = PaperRepository(session)
                vector_store = PgVectorStore(session)
                pipeline = PaperVectorizationPipeline(vector_store=vector_store)

                def _index_and_commit(paper) -> None:
                    if paper.download_status == "downloaded" and paper.pdf_uri:
                        try:
                            chunks = pipeline.index_pdf(
                                paper_id=paper.paper_id,
                                pdf_path=paper.pdf_uri,
                                metadata={"publisher": paper.publisher, "doi": paper.doi},
                            )
                            db_paper = repo.get_by_paper_id(paper.paper_id)
                            if db_paper is not None:
                                db_paper.vector_status = "indexed" if chunks > 0 else "failed"
                        except Exception as exc:
                            logger.warning("Vectorization failed for %s: %s", paper.paper_id, exc)
                            session.rollback()
                            db_paper = repo.get_by_paper_id(paper.paper_id)
                            if db_paper is not None:
                                db_paper.vector_status = "failed"
                                session.commit()
                    session.commit()

                bot = OpenAccessCollectorBot(
                    output_dir=pdf_dir,
                    paper_repo=repo,
                    on_paper_saved=_index_and_commit,
                )
                try:
                    summary = bot.collect_open_access_corpus(
                        target_count=run_target,
                        publishers=SUPPORTED_PUBLISHERS,
                        query=topic,
                        download_pdfs=True,
                    )
                    logger.info(
                        "Batch complete: collected=%s downloaded=%s skipped=%s failed=%s per_publisher=%s",
                        summary.collected_count,
                        summary.downloaded_count,
                        summary.skipped_count,
                        summary.failed_count,
                        summary.per_publisher,
                    )
                finally:
                    bot.close()
        except Exception as exc:
            logger.exception("Collector batch error: %s", exc)

        for _ in range(interval_seconds):
            if _STOP_REQUESTED:
                break
            time.sleep(1)


if __name__ == "__main__":
    run_worker()
