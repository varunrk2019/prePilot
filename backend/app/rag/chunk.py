from __future__ import annotations


def chunk_text(text: str, target: int = 700, overlap: int = 100) -> list[str]:
    """Split on blank lines, pack paragraphs up to ~target chars, keep a small overlap."""
    paras = [p.strip() for p in text.replace("\r", "").split("\n\n") if p.strip()]
    chunks: list[str] = []
    cur = ""
    for p in paras:
        while len(p) > target * 2:  # hard-split giant paragraphs
            chunks.append(p[:target])
            p = p[target - overlap:]
        if cur and len(cur) + len(p) + 2 > target:
            chunks.append(cur)
            cur = cur[-overlap:] + "\n\n" + p if overlap else p
        else:
            cur = f"{cur}\n\n{p}" if cur else p
    if cur:
        chunks.append(cur)
    return chunks
