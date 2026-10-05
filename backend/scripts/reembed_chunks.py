"""
Re-embed document chunks that are missing or hold corrupt/legacy embeddings.

Semantic retrieval only works when every chunk's stored embedding was produced
by the real embedding API. Chunks embedded while the API/key was unavailable
were historically stored with a hash pseudo-embedding (values up to ~1e38) that
silently poisons cosine search. This backfill finds those chunks (plus any that
are simply un-embedded) and re-embeds them with the current, working API.

Usage:
    python -m scripts.reembed_chunks            # re-embed everything that needs it
    python -m scripts.reembed_chunks --dry-run  # report only, change nothing
    python -m scripts.reembed_chunks --all      # force re-embed *every* chunk

Run from the backend/ directory.
"""

import argparse
import sys

from app.ai.embeddings import EmbeddingService
from app.config import settings
from app.database import SessionLocal
from app.models.document import DocumentChunk

# Real embeddings from Gemini/OpenAI have small components; a hash pseudo-vector
# has out-of-range values. Anything above this magnitude is treated as corrupt.
SANE_MAX_ABS = 2.0


def needs_reembed(embedding, dim: int) -> bool:
    """True if the stored embedding is missing, wrong-sized, or corrupt."""
    if not embedding:
        return True
    if len(embedding) != dim:
        return True
    return any((not isinstance(x, (int, float))) or abs(x) > SANE_MAX_ABS for x in embedding)


def main() -> int:
    parser = argparse.ArgumentParser(description="Re-embed document chunks.")
    parser.add_argument("--dry-run", action="store_true", help="Report only; make no changes.")
    parser.add_argument(
        "--all", action="store_true", help="Re-embed every chunk, not just bad ones."
    )
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()

    dim = settings.vector_dimension
    svc = EmbeddingService()
    if not svc.is_available():
        print("ERROR: embedding API is not usable (missing key or auth failure). Aborting.")
        return 1

    db = SessionLocal()
    try:
        chunks = db.query(DocumentChunk).order_by(DocumentChunk.id).all()
        targets = chunks if args.all else [c for c in chunks if needs_reembed(c.embedding, dim)]

        print(f"chunks total={len(chunks)} needing re-embed={len(targets)} (dim={dim})")
        if not targets:
            print("Nothing to do.")
            return 0
        if args.dry_run:
            print("Dry run — no changes written.")
            return 0

        updated = failed = 0
        for i in range(0, len(targets), args.batch_size):
            batch = targets[i : i + args.batch_size]
            embeddings = svc.embed_texts_or_none([c.content for c in batch])
            for chunk, emb in zip(batch, embeddings):
                if emb is not None:
                    chunk.embedding = emb
                    updated += 1
                else:
                    failed += 1
            db.commit()
            print(
                f"  processed {min(i + len(batch), len(targets))}/{len(targets)} "
                f"(updated={updated}, failed={failed})"
            )

        print(f"Done. Re-embedded {updated} chunk(s); {failed} could not be embedded.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
