"""Reading uploaded files, splitting them into passages and searching them."""
import io
import math
import re
from collections import Counter

SUPPORTED = (".pdf", ".docx", ".txt", ".md", ".csv")
PASSAGE_CHARS = 1200

STOPWORDS = set(
    "a an and are as at be been but by can did do does for from had has have how i in is it its "
    "me my of on or our so tell that the their them there these they this to was we were what "
    "when where which who why will with you your about document file".split()
)


class DocumentError(Exception):
    """A problem with the file that should be shown to the user."""


def extract_sections(filename, data):
    """Return a list of (label, text). PDFs get one section per page."""
    name = filename.lower()
    if not name.endswith(SUPPORTED):
        raise DocumentError("Unsupported file type. Use one of: " + ", ".join(SUPPORTED))
    try:
        if name.endswith(".pdf"):
            sections = _read_pdf(data)
        elif name.endswith(".docx"):
            sections = [("", _read_docx(data))]
        else:
            sections = [("", _decode(data))]
    except DocumentError:
        raise
    except Exception as exc:
        raise DocumentError("This file could not be read. It may be damaged.") from exc

    sections = [(label, text.strip()) for label, text in sections if text.strip()]
    if not sections:
        raise DocumentError(
            "No text was found in this file. If it is a scanned PDF, it needs OCR first."
        )
    return sections


def _read_pdf(data):
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        raise DocumentError("This PDF is password protected. Remove the password and try again.")
    return [
        ("Page %d" % number, page.extract_text() or "")
        for number, page in enumerate(reader.pages, 1)
    ]


def _read_docx(data):
    from docx import Document
    from docx.table import Table

    parts = []
    for block in Document(io.BytesIO(data)).iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                parts.append(" | ".join(cell.text.strip() for cell in row.cells))
        else:
            parts.append(block.text)
    return "\n".join(parts)


def _decode(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def split_passages(sections):
    """Split sections into passages of about PASSAGE_CHARS, breaking at line or sentence ends."""
    passages = []
    for label, text in sections:
        current = ""
        for piece in _pieces(text):
            if current and len(current) + len(piece) > PASSAGE_CHARS:
                passages.append({"label": label, "text": current.strip()})
                current = ""
            current += piece
        if current.strip():
            passages.append({"label": label, "text": current.strip()})
    return passages


def _pieces(text):
    for piece in re.findall(r".+?(?:[.!?]\s+|\n+|$)", text, flags=re.S):
        for start in range(0, len(piece), PASSAGE_CHARS):
            yield piece[start:start + PASSAGE_CHARS]


def _words(text):
    words = []
    for word in re.findall(r"\w+", text.lower()):
        if word in STOPWORDS:
            continue
        if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        words.append(word)
    return words


class Doc:
    def __init__(self, name, data):
        self.name = name
        self.sections = extract_sections(name, data)
        self.passages = split_passages(self.sections)
        self.text = "\n\n".join(
            "[%s]\n%s" % (label, text) if label else text for label, text in self.sections
        )
        self._counts = [Counter(_words(p["text"])) for p in self.passages]
        self._lengths = [sum(c.values()) for c in self._counts]
        self._average = (sum(self._lengths) / len(self._lengths)) or 1
        self._seen_in = Counter(word for c in self._counts for word in c)

    def search(self, question, limit=3):
        """Return the best matching passages (BM25 ranking), best first."""
        total = len(self.passages)
        scored = []
        for index, counts in enumerate(self._counts):
            score = 0.0
            for word in set(_words(question)):
                count = counts.get(word, 0)
                if count:
                    seen = self._seen_in[word]
                    rarity = math.log(1 + (total - seen + 0.5) / (seen + 0.5))
                    size = 0.25 + 0.75 * self._lengths[index] / self._average
                    score += rarity * count * 2.5 / (count + 1.5 * size)
            if score > 0:
                scored.append((score, index))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [self.passages[index] for _, index in scored[:limit]]
