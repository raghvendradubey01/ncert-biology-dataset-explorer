# NCERT Biology Dataset Explorer

A Python CLI to explore the NCERT Biology corpus used by the RAG Under Pressure project.

## What it checks

- Chapter PDF count and declared physical page totals, overall and by class.
- Missing and duplicate Page IDs.
- Page records that reference unknown documents.
- Duplicate, invalid, or non-contiguous physical page numbers.
- Local PDF existence and actual page counts.
- Text previews from sample PDF pages.

## Setup

Use Python 3.10 or newer:

    python -m pip install -r requirements.txt

Download the NCERT Biology PDFs from:
https://drive.google.com/drive/folders/1sBtIGsp5S-QEmpFrGldIeYEYgLQHDP06

Copy data/manifest.json and data/pages.jsonl from:
https://github.com/opencodeiiita/RAGUnderPressure/tree/main/data

Keep the extracted PDF class folders intact. Example layout:

    project/
      explore_dataset.py
      data/manifest.json
      data/pages.jsonl
      NCERT_RAG_DATA/
        Class_11/
        Class_12/

## Run

Metadata-only validation:

    python explore_dataset.py

Include actual PDF checks and sample page text extraction:

    python explore_dataset.py --pdf-root ./NCERT_RAG_DATA

The script writes dataset_report.md and dataset_report.json. Expected corpus totals are 32 PDFs, 480 physical pages, and 480 unique Page IDs. The script reports observed values rather than assuming they pass.

PDFs are not included in this repository. Do not commit downloaded textbook PDFs or generated local reports unless the upstream task explicitly requests them.

Scanned/image-only PDF pages may have little or no selectable text; the report shows the extracted preview instead of claiming the page is blank.
