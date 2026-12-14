#!/usr/bin/env python3
"""Explore and validate NCERT Biology dataset metadata and local PDFs."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

def read_jsonl(path):
    rows = []
    with path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON at {path}:{line_no}: {exc}") from exc
    return rows

def extract_page(path, index):
    try:
        import fitz
        with fitz.open(path) as pdf:
            return len(pdf), pdf[index].get_text("text").strip() if 0 <= index < len(pdf) else ""
    except ImportError:
        try:
            from pypdf import PdfReader
            pdf = PdfReader(str(path))
            return len(pdf.pages), (pdf.pages[index].extract_text() or "").strip() if 0 <= index < len(pdf.pages) else ""
        except ImportError as exc:
            raise RuntimeError("Install PyMuPDF or pypdf to inspect PDF files.") from exc

def inspect(manifest_path, pages_path, pdf_root, expected_pdfs, expected_pages):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    docs = manifest.get("documents", []) if isinstance(manifest, dict) else manifest
    # Accept both the canonical project manifest and the simpler uploaded manifest.
    if docs and "document_id" not in docs[0]:
        normalized = []
        for item in docs:
            source = item.get("source_url", "")
            document_id = Path(source.split("?")[0]).stem
            class_no = item.get("class")
            folder = f"Class_{class_no}/Biology"
            normalized.append({
                "document_id": document_id,
                "class": class_no,
                "chapter_title": item.get("chapter_name", item.get("chapter_title", "")),
                "pdf_filename": item.get("file_name", item.get("pdf_filename", "")),
                "relative_path": str(Path(folder) / item.get("file_name", "")),
                "physical_page_count": item.get("physical_page_count"),
            })
        docs = normalized
    pages = read_jsonl(pages_path)
    doc_ids = {d.get("document_id") for d in docs}
    ids = [str(p.get("page_id") or "") for p in pages]
    counts = Counter(ids)
    by_class = defaultdict(lambda: {"pdfs": 0, "declared_pages": 0})
    by_doc = defaultdict(list)
    for d in docs:
        key = str(d.get("class", "unknown"))
        by_class[key]["pdfs"] += 1
        by_class[key]["declared_pages"] += int(d.get("physical_page_count") or 0)
    for p in pages:
        by_doc[str(p.get("document_id") or "")].append(p)
    numbering_issues = []
    for doc_id, entries in by_doc.items():
        nums = [p.get("physical_page_number") for p in entries]
        if any(not isinstance(n, int) or n < 1 for n in nums) or len(nums) != len(set(nums)) or set(nums) != set(range(1, len(nums) + 1)):
            numbering_issues.append({"document_id": doc_id, "page_numbers": nums})
    pdf_checks, samples = [], []
    sampled_classes = set()
    if pdf_root:
        for d in docs:
            rel = d.get("relative_path") or d.get("pdf_filename") or ""
            path = pdf_root / rel
            if not path.is_file():
                parts = Path(rel).parts
                if parts and parts[0] == "NCERT_RAG_DATA":
                    path = pdf_root.joinpath(*parts[1:])
                if not path.is_file():
                    path = pdf_root / Path(rel).name
            expected = d.get("physical_page_count")
            item = {"document_id": d.get("document_id"), "class": d.get("class"), "path": str(path),
                    "exists": path.is_file(), "expected_pages": int(expected) if expected is not None else None,
                    "actual_pages": None, "matches": None}
            if path.is_file():
                actual, _ = extract_page(path, 0)
                item["actual_pages"] = actual
                item["matches"] = (actual == item["expected_pages"]) if item["expected_pages"] is not None else None
                if item["expected_pages"] is None:
                    item["expected_pages"] = actual
                class_key = str(d.get("class"))
                if class_key not in sampled_classes and len(samples) < 2:
                    sample = next((p for p in pages if p.get("document_id") == d.get("document_id")
                                   and p.get("physical_page_number") == 2), None)
                    if sample is None:
                        sample = next((p for p in pages if p.get("document_id") == d.get("document_id")), None)
                    physical_number = int(sample.get("physical_page_number", 1)) if sample else 1
                    _, preview = extract_page(path, physical_number - 1)
                    sampled_classes.add(class_key)
                    samples.append({"document_id": d.get("document_id"), "class": d.get("class"),
                                    "chapter": d.get("chapter_title", d.get("chapter_name", "")), "page": physical_number,
                                    "page_id": sample.get("page_id") if sample else None,
                                    "text_characters": len(preview), "text_preview": preview[:1000]})
            pdf_checks.append(item)
    declared_total = sum(int(d.get("physical_page_count") or 0) for d in docs)
    if not declared_total and pdf_checks:
        declared_total = sum(int(x.get("actual_pages") or 0) for x in pdf_checks)
    unique_ids = len({x for x in ids if x})
    result = {
        "corpus_version": manifest.get("corpus_version"),
        "summary": {"pdfs": len(docs), "declared_pages": declared_total, "page_rows": len(pages),
                    "unique_page_ids": unique_ids, "expected_pdfs": expected_pdfs,
                    "expected_pages": expected_pages, "pdf_count_pass": len(docs) == expected_pdfs,
                    "page_count_pass": declared_total == expected_pages and len(pages) == expected_pages,
                    "unique_ids_pass": unique_ids == expected_pages and len(pages) == expected_pages
                    and not any(not x for x in ids) and not any(n > 1 for n in counts.values())},
        "classes": dict(sorted(by_class.items())),
        "page_id_checks": {"duplicates": sorted(k for k, v in counts.items() if k and v > 1),
                           "missing_id_rows": [i for i, x in enumerate(ids, 1) if not x],
                           "unknown_document_ids": sorted(str(p.get("document_id") or "") for p in pages
                                                           if p.get("document_id") not in doc_ids),
                           "page_number_issues": numbering_issues},
        "pdf_checks": pdf_checks, "sample_pages": samples}
    return result

def to_markdown(r):
    s = r["summary"]
    out = ["# NCERT Biology Dataset Exploration", "", f"- Corpus version: {r.get('corpus_version')}",
           f"- PDFs: {s['pdfs']} / {s['expected_pdfs']}", f"- Manifest physical pages: {s['declared_pages']} / {s['expected_pages']}",
           f"- Page metadata rows: {s['page_rows']}", f"- Unique non-empty Page IDs: {s['unique_page_ids']}", "",
           "## Class-wise summary", "", "| Class | PDFs | Declared pages |", "|---|---:|---:|"]
    for cls, v in r["classes"].items():
        out.append(f"| {cls} | {v['pdfs']} | {v['declared_pages']} |")
    p = r["page_id_checks"]
    out += ["", "## Page ID validation", "", f"- Duplicate IDs: {len(p['duplicates'])}",
            f"- Missing ID rows: {len(p['missing_id_rows'])}", f"- Unknown document IDs: {len(p['unknown_document_ids'])}",
            f"- Page numbering issues: {len(p['page_number_issues'])}", "", "## PDF validation", ""]
    if not r["pdf_checks"]:
        out.append("PDF files not checked. Re-run with --pdf-root pointing to the extracted dataset.")
    else:
        out += ["| Document | Exists | Expected | Actual | Match |", "|---|---:|---:|---:|---:|"]
        for x in r["pdf_checks"]:
            out.append(f"| {x['document_id']} | {x['exists']} | {x['expected_pages']} | {x['actual_pages']} | {x['matches']} |")
    out += ["", "## Sample-page observations", ""]
    if not r["sample_pages"]:
        out.append("No PDF text extracted. Supply the dataset directory using --pdf-root.")
    for x in r["sample_pages"]:
        preview = x["text_preview"].replace("\n", " ").strip()
        out += [f"### Class {x['class']} — {x['chapter']} ({x['document_id']}, physical page {x['page']})",
                f"- Page ID: {x.get('page_id')}",
                f"- Extracted text characters: {x['text_characters']}",
                f"- Preview: {preview[:500] if preview else 'No selectable text; page may be image-based.'}", ""]
    out += ["## Overall checks", "", f"- PDF count: {'PASS' if s['pdf_count_pass'] else 'CHECK'}",
            f"- Page count: {'PASS' if s['page_count_pass'] else 'CHECK'}",
            f"- Unique Page IDs: {'PASS' if s['unique_ids_pass'] else 'CHECK'}", "",
            "Results reflect the files actually supplied; CHECK is not treated as a pass.", ""]
    return "\n".join(out)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", type=Path, default=Path("data/manifest.json"))
    ap.add_argument("--pages", type=Path, default=Path("data/pages.jsonl"))
    ap.add_argument("--pdf-root", type=Path)
    ap.add_argument("--expected-pdfs", type=int, default=32)
    ap.add_argument("--expected-pages", type=int, default=480)
    ap.add_argument("--output", type=Path, default=Path("dataset_report.md"))
    ap.add_argument("--json-output", type=Path, default=Path("dataset_report.json"))
    a = ap.parse_args()
    result = inspect(a.manifest, a.pages, a.pdf_root, a.expected_pdfs, a.expected_pages)
    report = to_markdown(result)
    a.output.write_text(report, encoding="utf-8")
    a.json_output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(report)
    print(f"\nWrote {a.output} and {a.json_output}")

if __name__ == "__main__":
    main()
