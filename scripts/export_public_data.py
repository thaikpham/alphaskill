#!/usr/bin/env python3
"""Export public data from private data dir: drop internal references, empty TM."""
import json
import argparse
import re
import shutil
import sys
from pathlib import Path

def export_public_data(src_dir: Path, out_dir: Path):
    """Copy data from src to out, filtering for public release."""
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. tm.jsonl: empty file
    (out_dir / "tm.jsonl").write_text("", encoding="utf-8", newline="\n")

    # 2. feedback.jsonl: empty file
    (out_dir / "feedback.jsonl").write_text("", encoding="utf-8", newline="\n")

    # 3. glossary.json: keep only en, vi, short, category, locked, note (drop S-numbers from note)
    glossary_in = json.loads((src_dir / "glossary.json").read_text(encoding="utf-8")) if (src_dir / "glossary.json").exists() else []
    glossary_out = []
    for entry in glossary_in:
        out_entry = {
            "en": entry.get("en", ""),
            "vi": entry.get("vi", ""),
        }
        if entry.get("short"):
            out_entry["short"] = entry["short"]
        if entry.get("category"):
            out_entry["category"] = entry["category"]
        if entry.get("locked"):
            out_entry["locked"] = entry["locked"]

        # Drop note if it contains S-number (S\d{5,})
        note = entry.get("note", "")
        if note and not re.search(r"S\d{5,}", note):
            out_entry["note"] = note

        glossary_out.append(out_entry)

    (out_dir / "glossary.json").write_text(json.dumps(glossary_out, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")

    # 4. rules.json: keep substitutions (reset learned_from/hits/count) and banned; exact = {}
    rules_in = json.loads((src_dir / "rules.json").read_text(encoding="utf-8")) if (src_dir / "rules.json").exists() else {"substitutions": [], "exact": {}, "banned": []}

    rules_out = {
        "substitutions": [],
        "exact": {},
        "banned": rules_in.get("banned", [])
    }

    # A scoped learned rule quotes Sony's English source; without its scope it would hit every string, so leave it out
    public_rules = [{k: v for k, v in s.items() if k != "evidence"} for s in rules_in.get("substitutions", []) if not s.get("en_scope")]
    for sub in public_rules:
        out_sub = {k: v for k, v in sub.items() if k not in ("learned_from", "hits", "count")}
        # Drop free-text fields that cite an S-number, same as glossary notes
        for field in ("note", "disabled_why"):
            if re.search(r"S\d{5,}", str(out_sub.get(field, ""))):
                del out_sub[field]
        out_sub["hits"] = 0
        out_sub["count"] = 0
        rules_out["substitutions"].append(out_sub)

    (out_dir / "rules.json").write_text(json.dumps(rules_out, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")

    # 5. exceptions.json: copy as is
    if (src_dir / "exceptions.json").exists():
        exceptions = json.loads((src_dir / "exceptions.json").read_text(encoding="utf-8"))
        (out_dir / "exceptions.json").write_text(json.dumps(exceptions, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    else:
        (out_dir / "exceptions.json").write_text("{}", encoding="utf-8", newline="\n")

    # 6. keep_english.json: copy as is
    if (src_dir / "keep_english.json").exists():
        keep = json.loads((src_dir / "keep_english.json").read_text(encoding="utf-8"))
        (out_dir / "keep_english.json").write_text(json.dumps(keep, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    else:
        (out_dir / "keep_english.json").write_text("[]", encoding="utf-8", newline="\n")

    # 7. rules.md: copy as is
    if (src_dir / "rules.md").exists():
        rules_md = (src_dir / "rules.md").read_text(encoding="utf-8")
        (out_dir / "rules.md").write_text(rules_md, encoding="utf-8", newline="\n")

    # Refuse the export if any public data file still carries an S-number
    for name in ("glossary.json", "rules.json", "exceptions.json", "keep_english.json", "rules.md"):
        path = out_dir / name
        if path.exists() and re.search(r"S\d{5,}", path.read_text(encoding="utf-8")):
            raise ValueError(f"S-number found in {name}")

    # 8. knowledge/: copy all .md files recursively, check for S-numbers
    knowledge_src = src_dir / "knowledge"
    knowledge_out = out_dir / "knowledge"

    # Delete previous knowledge export
    if knowledge_out.exists():
        shutil.rmtree(knowledge_out)

    knowledge_count = 0
    if knowledge_src.exists():
        for md_file in sorted(knowledge_src.rglob("*.md")):
            text = md_file.read_text(encoding="utf-8")
            # Refuse entire export if any note contains S-number
            if re.search(r"S\d{5,}", text):
                raise ValueError(f"S-number found in {md_file.relative_to(knowledge_src)}")
            # Copy preserving folder structure
            rel_path = md_file.relative_to(knowledge_src)
            out_path = knowledge_out / rel_path
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(text, encoding="utf-8", newline="\n")
            knowledge_count += 1

    print(f"✓ Exported {knowledge_count} knowledge notes")
    print(f"✓ Exported public data to {out_dir}")

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles and pipes: cp1252 has no Vietnamese
    parser = argparse.ArgumentParser(description="Export public data from private data dir")
    parser.add_argument("src", help="Source data directory")
    parser.add_argument("out", help="Output data directory")
    args = parser.parse_args()

    try:
        export_public_data(Path(args.src), Path(args.out))
    except ValueError as e:
        print(f"✗ {e}", flush=True)
        exit(1)
