"""Read resumes and jobs from files, folders, CSV and JSON."""
from __future__ import annotations

import csv
import io
import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

TEXT_EXT = {".txt", ".md"}


def _docx_lines(root: Any) -> List[str]:
    """Every paragraph in document order, including tables, links and text boxes."""
    from docx.oxml.ns import qn

    text, tab, br, para = qn("w:t"), qn("w:tab"), qn("w:br"), qn("w:p")
    lines = []
    for p in root.iter(para):
        if any(a.tag == para for a in p.iterancestors()):
            continue  # a nested text box paragraph is read once, with its own entry below
        pieces = [n.text or "" if n.tag == text else ("\t" if n.tag == tab else "\n")
                  for n in p.iter(text, tab, br)]
        lines.append("".join(pieces))
    return lines


def read_bytes(name: str, data: bytes) -> str:
    """Extract plain text from PDF, DOCX or text bytes."""
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    if ext == ".docx":
        import docx

        d = docx.Document(io.BytesIO(data))
        parts = [s.header._element for s in d.sections] + [d.element.body] + [s.footer._element for s in d.sections]
        return "\n".join(line for part in parts for line in _docx_lines(part) if line.strip())
    return data.decode("utf-8", errors="replace")


def read_file(path: Union[str, Path]) -> str:
    p = Path(path)
    return read_bytes(p.name, p.read_bytes())


def _name_word(word: str) -> bool:
    """Letters of any alphabet, with the marks used inside names."""
    return word[0].isalpha() and all(ch.isalpha() or unicodedata.category(ch)[0] == "M" or ch in "'’.-‐" for ch in word.rstrip(","))


def guess_name(text: str, fallback: str) -> str:
    """The first line, if it has the shape of a name: up to 6 words, capitalized where the alphabet has capitals.

    Short words inside may be lowercase (de, la, van)."""
    line = next((x.strip() for x in text.splitlines() if x.strip()), "")
    line = re.sub(r"^name:\s*", "", line)
    words = line.split()
    ok = (1 <= len(words) <= 6 and all(map(_name_word, words)) and not words[0][0].islower() and not words[-1][0].islower()
          and all(len(w) <= 3 or not w[0].islower() for w in words))
    return line if ok else fallback


def read_folder(folder: Union[str, Path]) -> List[Tuple[str, str]]:
    """Return (file stem, text) for every PDF, DOCX, TXT or MD file in a folder."""
    out = []
    for p in sorted(Path(folder).iterdir()):
        if p.suffix.lower() in TEXT_EXT | {".pdf", ".docx"}:
            out.append((p.stem, read_file(p)))
    return out


def records_from_csv(data: str) -> List[Dict[str, Any]]:
    return list(csv.DictReader(io.StringIO(data)))


def records_from_json(data: str) -> List[Dict[str, Any]]:
    obj = json.loads(data)
    if isinstance(obj, dict):
        for key in ("candidates", "applications", "data", "results", "items"):
            if isinstance(obj.get(key), list):
                return list(obj[key])
        return [obj]
    return list(obj)


def generic_records(rows: Iterable[Dict[str, Any]]) -> List[Tuple[str, str, str]]:
    """Map loose rows to (id, name, resume text). Accepts common column names."""
    out = []
    for i, r in enumerate(rows):
        low = {str(k).lower(): v for k, v in r.items()}
        rid = str(low.get("id") or low.get("candidate_id") or i + 1)
        name = low.get("name") or " ".join(
            x for x in [low.get("first_name"), low.get("last_name")] if x
        ) or "Candidate " + rid
        text = low.get("resume_text") or low.get("resume") or low.get("text") or ""
        if not text:
            text = "\n".join(f"{k}: {v}" for k, v in low.items() if v and k not in ("id",))
        out.append((rid, str(name), str(text)))
    return out


def load_records(path: Union[str, Path], fmt: Optional[str] = None) -> List[Tuple[str, str, str]]:
    """Load a CSV or JSON export. fmt may be generic, greenhouse, lever or ashby."""
    from . import adapters

    p = Path(path)
    raw = p.read_text()
    rows = records_from_csv(raw) if p.suffix.lower() == ".csv" else records_from_json(raw)
    return adapters.ADAPTERS.get(fmt or "generic", generic_records)(rows)
