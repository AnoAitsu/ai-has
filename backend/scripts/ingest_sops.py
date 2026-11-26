"""Index the SOP files in data/sops/ into ChromaDB (and register them in SQLite).

Run from the backend root:  python scripts/ingest_sops.py
Also run by the KB endpoints (POST /api/kb/documents and /api/kb/reindex).
Safe to re-run: the vector collection is rebuilt from scratch each time.

SOP files (.txt or .md) may start with two header lines (Appendix D):
    Title: VPN Connection Troubleshooting
    Category: VPN
Files without a header (for example admin uploads) get a title from the file
name and the category "Other". If the file already has a row in the
knowledge_documents table, that row's title and category win, so edits made
on the Knowledge Base page are kept. Missing rows are created here.
"""
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))  # so "app" can be imported

from app import db, rag  # noqa: E402

SOP_DIR = BASE_DIR / "data" / "sops"
_HEADER = re.compile(r"\s*Title:[ \t]*([^\n]+)\n[ \t]*Category:[ \t]*([^\n]+)\n(.*)", re.S)


def parse_sop(path: Path) -> tuple[str, str, str]:
    """Return (title, category, body) for an SOP file."""
    text = path.read_text(encoding="utf-8", errors="replace")
    match = _HEADER.match(text)
    if match:
        return match.group(1).strip(), match.group(2).strip(), match.group(3)
    title = path.stem.replace("_", " ").replace("-", " ").title()
    return title, "Other", text


def _register(conn, filename: str, title: str, category: str) -> tuple[int, str, str]:
    """Return (id, title, category) from knowledge_documents, adding the row if missing."""
    query = "SELECT id, title, category FROM knowledge_documents WHERE source_file = ?"
    row = conn.execute(query, (filename,)).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO knowledge_documents (title, category, source_file, updated_at) "
            "VALUES (?, ?, ?, ?)", (title, category, filename, db.now_iso()))
        row = conn.execute(query, (filename,)).fetchone()
    return row["id"], row["title"], row["category"]


def index_sops(sop_dir: Path = SOP_DIR) -> tuple[int, int]:
    """Rebuild the vector index from all SOP files. Returns (documents, chunks)."""
    files = sorted(list(Path(sop_dir).glob("*.txt")) + list(Path(sop_dir).glob("*.md")))
    if not files:
        print(f"No SOP files found in {sop_dir}. Add .txt or .md files and re-run.")
        return 0, 0

    db.init_db()
    ids, documents, metadatas = [], [], []
    with db.get_conn() as conn:
        for path in files:
            title, category, body = parse_sop(path)
            doc_id, title, category = _register(conn, path.name, title, category)
            for index, chunk in enumerate(rag.chunk_text(body)):
                ids.append(f"{doc_id}-{index}")
                # the title is part of the embedded text so title-like questions match
                documents.append(f"{title} ({category})\n{chunk}")
                metadatas.append({"doc_id": doc_id, "title": title, "category": category,
                                  "chunk_index": index, "source_file": path.name})
        # drop table rows for files that no longer exist, so the KB page stays accurate
        names = [f.name for f in files]
        conn.execute("DELETE FROM knowledge_documents WHERE source_file NOT IN (%s)"
                     % ",".join("?" * len(names)), names)

    # Embed everything first, so a failure does not leave a half-built index.
    embeddings = rag.embed_texts(documents)
    collection = rag.get_collection(reset=True)
    collection.add(ids=ids, documents=documents, embeddings=embeddings, metadatas=metadatas)
    return len(files), len(ids)


def main() -> None:
    n_docs, n_chunks = index_sops()
    print(f"Indexed {n_docs} SOPs as {n_chunks} chunks into {rag.CHROMA_DIR}")


if __name__ == "__main__":
    main()
