# keyword_counter_v2.py
# Refactored multilingual keyword counter with GUI, deterministic LANGUAGE_RULES,
# audit/summary exports, un-sampled full context index, optional unused-forms export,
# and run manifest.

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
import csv
import importlib.util
import json
import os
import re
import threading
import unicodedata
from tkinter import (
    BooleanVar,
    Button,
    Checkbutton,
    END,
    Entry,
    Frame,
    Label,
    Listbox,
    NORMAL,
    DISABLED,
    OptionMenu,
    RIGHT,
    LEFT,
    SCROLL,
    Scrollbar,
    StringVar,
    Tk,
    VERTICAL,
    WORD,
    W,
    E,
    Y,
    X,
    filedialog,
    messagebox,
    scrolledtext,
)
import numpy as np
import pandas as pd

APP_VERSION = "2.1.0"

# Deterministic, auditable language rules (no lemmatization; Tibetan excluded)
LANGUAGE_RULES: dict[str, dict] = {
    "default": {
        "group": "General",
        "strip_bidi": True,
        "normalize_zwj": True,
        "turkish_case": False,
        "ortho_normalize": False,
        "compound_match": False,
        "optional_prefixes": [],
        "optional_suffixes": [],
        "tokenizer": None,
        "phrase_match": False,
        "no_cjk_strip": True,
    },
    # Semitic (RTL)
    "arabic": {
        "group": "Semitic (RTL)",
        "strip_bidi": True,
        "normalize_zwj": True,
        "optional_prefixes": ["ال", "وال", "بال", "لل", "فال", "كال"],
        "tokenizer": None,
        "no_cjk_strip": True,
    },
    "hebrew": {
        "group": "Semitic (RTL)",
        "strip_bidi": True,
        "normalize_zwj": True,
        "optional_prefixes": ["ה", "ו", "ב", "ל", "כ", "מ", "ש"],
        "tokenizer": None,
        "no_cjk_strip": True,
    },
    "maltese": {
        "group": "Semitic (RTL)",
        "strip_bidi": True,
        "normalize_zwj": True,
        "optional_prefixes": ["il-", "l-", "ta'", "tal-", "fil-", "bil-"],
        "tokenizer": None,
        "no_cjk_strip": True,
    },
    # CJK (Unspaced Scripts) — Korean is intentionally NOT routed here
    "chinese": {
        "group": "CJK (Unspaced Scripts)",
        "strip_bidi": True,
        "normalize_zwj": True,
        "tokenizer": "jieba",
        "no_cjk_strip": False,
    },
    "mandarin": {
        "group": "CJK (Unspaced Scripts)",
        "strip_bidi": True,
        "normalize_zwj": True,
        "tokenizer": "jieba",
        "no_cjk_strip": False,
    },
    "cantonese": {
        "group": "CJK (Unspaced Scripts)",
        "strip_bidi": True,
        "normalize_zwj": True,
        "tokenizer": "jieba",
        "no_cjk_strip": False,
    },
    "japanese": {
        "group": "CJK (Unspaced Scripts)",
        "strip_bidi": True,
        "normalize_zwj": True,
        "tokenizer": "fugashi",
        "no_cjk_strip": False,
    },
    # Vietnamese & Korean
    "vietnamese": {
        "group": "Vietnamese & Korean",
        "strip_bidi": True,
        "normalize_zwj": True,
        "phrase_match": True,
        "tokenizer": None,
        "no_cjk_strip": True,
    },
    "korean": {
        "group": "Vietnamese & Korean",
        "strip_bidi": True,
        "normalize_zwj": True,
        "tokenizer": None,
        "no_cjk_strip": True,
    },
    # Slavic & Baltic
    "bulgarian": {
        "group": "Slavic & Baltic",
        "strip_bidi": True,
        "normalize_zwj": True,
        "optional_suffixes": ["ът", "а", "та", "то", "те", "я", "ят"],
        "tokenizer": None,
        "no_cjk_strip": True,
    },
    # Romance
    "french": {
        "group": "Romance",
        "strip_bidi": True,
        "normalize_zwj": True,
        "optional_prefixes": ["l'", "d'"],
        "tokenizer": None,
        "no_cjk_strip": True,
    },
    "italian": {
        "group": "Romance",
        "strip_bidi": True,
        "normalize_zwj": True,
        "optional_prefixes": ["l'", "d'", "dell'", "all'"],
        "tokenizer": None,
        "no_cjk_strip": True,
    },
    # Germanic
    "german": {
        "group": "Germanic",
        "strip_bidi": True,
        "normalize_zwj": True,
        "ortho_normalize": True,
        "compound_match": True,
        "tokenizer": None,
        "no_cjk_strip": True,
    },
    # Turkic & Agglutinative
    "turkish": {
        "group": "Turkic & Agglutinative",
        "strip_bidi": True,
        "normalize_zwj": True,
        "turkish_case": True,
        "tokenizer": None,
        "no_cjk_strip": True,
    },
    "azerbaijani": {
        "group": "Turkic & Agglutinative",
        "strip_bidi": True,
        "normalize_zwj": True,
        "turkish_case": True,
        "tokenizer": None,
        "no_cjk_strip": True,
    },
    # South & Southeast Asian (Tibetan/Dzongkha excluded)
    "thai": {
        "group": "South & Southeast Asian",
        "strip_bidi": True,
        "normalize_zwj": True,
        "tokenizer": "pythainlp",
        "no_cjk_strip": True,
    },
    "lao": {
        "group": "South & Southeast Asian",
        "strip_bidi": True,
        "normalize_zwj": True,
        "tokenizer": None,
        "no_cjk_strip": True,
    },
    "khmer": {
        "group": "South & Southeast Asian",
        "strip_bidi": True,
        "normalize_zwj": True,
        "tokenizer": None,
        "no_cjk_strip": True,
    },
    "burmese": {
        "group": "South & Southeast Asian",
        "strip_bidi": True,
        "normalize_zwj": True,
        "tokenizer": None,
        "no_cjk_strip": True,
    },
}

BIDI_CHARS_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
ARABIC_DIACRITICS_RE = re.compile(r"[\u064b-\u065f\u0670]")
ZWJ_ZWNJ_RE = re.compile(r"[\u200c\u200d]")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?。！？।])\s+")
TOKEN_RE = re.compile(r"\b\w+\b", re.UNICODE)
TAG_REGEX = re.compile(r"(GCED|GEE|GREEN)_\d+_[A-Za-z0-9]+")
CJK_KOREAN_LANGS = {"chinese", "mandarin", "cantonese", "japanese", "korean"}


def check_runtime_capabilities() -> dict[str, bool]:
    """Checks availability of optional tokenizers and Parquet writer."""
    caps = {}
    for pkg in ("fugashi", "jieba", "pythainlp", "pyarrow"):
        caps[pkg] = importlib.util.find_spec(pkg) is not None
    return caps


def extract_theme_tag(keywords_file_path: str) -> str:
    """Extracts domain/theme tag from the keywords filename stem."""
    stem = os.path.splitext(os.path.basename(keywords_file_path))[0]
    match = TAG_REGEX.search(stem)
    return match.group(0) if match else stem


def turkish_lower(text: str) -> str:
    """Locale-safe Turkish lowercasing (I -> ı, İ -> i)."""
    text = text.replace("İ", "i").replace("I", "ı")
    return text.lower()


def normalize_text(text: str, language: str, rules: dict) -> str:
    """Applies NFC, quote/apostrophe, bidi, ZWJ/ZWNJ, and whitespace normalization."""
    if not text:
        return ""
    out = unicodedata.normalize("NFC", str(text))
    if rules.get("strip_bidi", True):
        out = BIDI_CHARS_RE.sub("", out)
    if rules.get("normalize_zwj", True):
        out = ZWJ_ZWNJ_RE.sub("", out)
    if language.lower() == "arabic":
        out = ARABIC_DIACRITICS_RE.sub("", out)
    # Normalize curly quotes and apostrophes
    out = out.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    if rules.get("ortho_normalize", False) and language.lower() == "german":
        out = out.replace("ß", "ss")
    out = re.sub(r"\s+", " ", out).strip()
    return out


def casefold_for_lang(text: str, language: str, rules: dict) -> str:
    if rules.get("turkish_case", False):
        return turkish_lower(text)
    return text.lower()


def is_short_acronym(term: str) -> bool:
    """Identifies short uppercase acronyms (e.g., FGM, STEM, SDGs, GCED)."""
    cleaned = re.sub(r"[^A-Za-z0-9]", "", term)
    return 2 <= len(cleaned) <= 4 and cleaned.isupper()


def is_short_term_flag(surface: str, language: str, match_source: str) -> bool:
    """Script-aware short-term QA flag to avoid CJK/Korean false alarms."""
    s = surface.strip()
    lang_norm = str(language).strip().lower()
    if lang_norm in CJK_KOREAN_LANGS:
        return len(s) <= 1
    if match_source == "english_fallback":
        return len(s) <= 3
    return len(s) <= 2


def is_covered_by_rule_heuristic(form: str, language: str, rules: dict) -> bool:
    """Heuristic check for whether a spreadsheet form looks like a rule-covered variant."""
    prefixes = rules.get("optional_prefixes", [])
    suffixes = rules.get("optional_suffixes", [])
    if any(form.startswith(p) for p in prefixes):
        return True
    if any(form.endswith(s) for s in suffixes):
        return True
    if rules.get("ortho_normalize", False) and language.strip().lower() == "german" and "ss" in form.lower():
        return True
    return False


class DataManager:
    """Manages and processes input files to find keywords, audits, contexts, and unused forms."""

    def __init__(self):
        self.docname_df: pd.DataFrame | None = None
        self.keywords_df: pd.DataFrame | None = None
        self.text_files_paths: list[str] = []
        self.warnings: list[str] = []
        self._fugashi_tagger = None
        self._jieba_loaded = False
        self._pythainlp_loaded = False
        self.capabilities = check_runtime_capabilities()

    def read_file(self, file_path: str) -> pd.DataFrame:
        """Reads a .csv, .xls, or .xlsx file into a pandas DataFrame."""
        ext = os.path.splitext(file_path)[-1].lower()
        if ext == ".csv":
            return pd.read_csv(file_path)
        if ext in (".xls", ".xlsx"):
            return pd.read_excel(file_path)
        raise ValueError(f"Unsupported file format: {ext}")

    def load_files(self, docname_file: str, keywords_file: str) -> None:
        """Loads and validates metadata and keywords files."""
        self.warnings = []
        self.docname_df = self.read_file(docname_file)
        self.keywords_df = self.read_file(keywords_file)

        required_meta_cols = {"File Name", "Language"}
        missing_meta = required_meta_cols - set(self.docname_df.columns)
        if missing_meta:
            raise ValueError(f"Metadata file missing required columns: {sorted(missing_meta)}")

        if "ISO_3" not in self.docname_df.columns:
            if "ISO Alpha-3 code" in self.docname_df.columns:
                self.docname_df = self.docname_df.rename(columns={"ISO Alpha-3 code": "ISO_3"})
                self.warnings.append("Renamed metadata column 'ISO Alpha-3 code' -> 'ISO_3'.")
            else:
                raise ValueError("Metadata file missing required column 'ISO_3'.")

        if "Year" not in self.docname_df.columns:
            if "Year of publication" in self.docname_df.columns:
                self.docname_df = self.docname_df.rename(columns={"Year of publication": "Year"})
                self.warnings.append("Renamed metadata column 'Year of publication' -> 'Year'.")
            else:
                raise ValueError("Metadata file missing required column 'Year'.")

        if "Keywords" not in self.keywords_df.columns:
            raise ValueError("Keywords file missing required column 'Keywords'.")

    def _get_rules(self, language: str) -> dict:
        base = dict(LANGUAGE_RULES["default"])
        override = LANGUAGE_RULES.get(language.strip().lower(), {})
        base.update(override)
        return base

    def _get_fugashi_tagger(self):
        if self._fugashi_tagger is None and self.capabilities.get("fugashi"):
            import fugashi  # type: ignore
            self._fugashi_tagger = fugashi.Tagger()
        return self._fugashi_tagger

    def _tokenize_raw_words(self, text: str, language: str, rules: dict) -> tuple[int, str]:
        """Returns raw word count (no stopwords) and tokenizer label used."""
        lang_key = language.strip().lower()
        tok = rules.get("tokenizer")

        if tok == "fugashi" and self.capabilities.get("fugashi"):
            tagger = self._get_fugashi_tagger()
            if tagger is not None:
                words = [w.surface for w in tagger(text) if w.surface.strip()]
                return len(words), "fugashi"
        if tok == "jieba" and self.capabilities.get("jieba"):
            import jieba  # type: ignore
            self._jieba_loaded = True
            words = [w.strip() for w in jieba.cut(text, cut_all=False) if w.strip()]
            return len(words), "jieba"
        if tok == "pythainlp" and self.capabilities.get("pythainlp"):
            from pythainlp.tokenize import word_tokenize  # type: ignore
            self._pythainlp_loaded = True
            words = [w.strip() for w in word_tokenize(text, engine="newmm") if w.strip()]
            return len(words), "pythainlp"

        if lang_key in {"chinese", "mandarin", "cantonese", "japanese"}:
            self.warnings.append(f"Tokenizer '{tok}' unavailable for {language}; falling back to non-space char count.")
            chars = [c for c in text if not c.isspace()]
            return len(chars), "char_fallback"

        tokens = TOKEN_RE.findall(text)
        return len(tokens), "regex_word"

    def _get_theme_name(self, tag: str) -> str:
        if self.keywords_df is not None and "Theme" in self.keywords_df.columns:
            non_null = self.keywords_df["Theme"].dropna()
            if not non_null.empty:
                return str(non_null.iloc[0]).strip()
        return tag

    def _get_textfile_metadata(self, text_file_path: str) -> dict:
        """Returns ISO_3, File Name, Year, and Language using cross-platform paths."""
        if self.docname_df is None:
            raise ValueError("Metadata dataframe is not loaded.")
        file_stem = os.path.splitext(os.path.basename(text_file_path))[0]
        matched = self.docname_df[self.docname_df["File Name"].astype(str).str.strip() == file_stem]
        if matched.empty:
            raise ValueError(f"File name '{file_stem}' not found in metadata file.")

        row = matched.iloc[0]
        language = str(row["Language"]).strip() if pd.notna(row["Language"]) else "English"
        return {
            "ISO_3": row["ISO_3"],
            "File Name": row["File Name"],
            "Year": row["Year"],
            "Language": language,
        }

    def _resolve_language_column(self, language: str) -> tuple[str, bool]:
        """Resolves matching column in keywords_df and whether the column was missing."""
        assert self.keywords_df is not None
        for col in self.keywords_df.columns:
            if col.strip().lower() == language.strip().lower():
                return col, False
        return "Keywords", True

    def _build_keyword_entries(self, language: str, include_english_forms: bool) -> list[dict]:
        """Builds deduplicated native + optional English keyword forms without double-counting English."""
        assert self.keywords_df is not None
        lang_col, missing_col = self._resolve_language_column(language)

        if missing_col:
            warn_msg = f"Language column '{language}' missing; falling back to 'Keywords' (English)."
            if warn_msg not in self.warnings:
                self.warnings.append(warn_msg)

        lang_norm = str(language).strip().lower()
        col_norm = str(lang_col).strip().lower()

        entries: list[dict] = []
        seen_pairs: set[tuple[str, str, str]] = set()
        current_keyword = None

        for _, row in self.keywords_df.iterrows():
            kw_val = row.get("Keywords")
            if pd.notna(kw_val) and str(kw_val).strip() != "":
                current_keyword = str(kw_val).strip()
            if not current_keyword:
                continue

            sources_to_read: list[tuple[str, str]] = [(lang_col, "native")]
            if (
                include_english_forms
                and lang_norm != "english"
                and col_norm not in {"keywords", "english"}
            ):
                sources_to_read.append(("Keywords", "english_fallback"))

            for col_name, src_label in sources_to_read:
                raw_form = row.get(col_name)
                if pd.isna(raw_form):
                    continue
                form_str = str(raw_form).strip().strip('"').strip("'")
                if not form_str:
                    continue
                key_pair = (current_keyword, form_str, src_label)
                if key_pair not in seen_pairs:
                    seen_pairs.add(key_pair)
                    entries.append({
                        "keyword": current_keyword,
                        "form": form_str,
                        "source": src_label,
                    })
        return entries

    def _compile_form_pattern(self, form: str, language: str, rules: dict, is_english_fallback: bool):
        escaped = re.escape(form)
        prefixes = rules.get("optional_prefixes", [])
        suffixes = rules.get("optional_suffixes", [])

        prefix_part = ""
        if prefixes and not is_english_fallback:
            p_pat = "|".join(re.escape(p) for p in prefixes)
            prefix_part = f"(?:{p_pat})?"

        suffix_part = ""
        if suffixes and not is_english_fallback:
            s_pat = "|".join(re.escape(s) for s in suffixes)
            suffix_part = f"(?:{s_pat})?"

        lang_key = language.strip().lower()
        if lang_key in {"chinese", "mandarin", "cantonese", "japanese", "thai", "lao", "khmer", "burmese"} and not is_english_fallback:
            pattern_str = f"{prefix_part}{escaped}{suffix_part}"
            flags = 0
        else:
            pattern_str = rf"\b{prefix_part}{escaped}{suffix_part}\b"
            if is_english_fallback and is_short_acronym(form):
                flags = 0  # Case-sensitive for short all-caps acronyms (<= 4 chars)
            elif rules.get("turkish_case", False) and not is_english_fallback:
                flags = 0
            else:
                flags = re.IGNORECASE

        return re.compile(pattern_str, flags), f"rule:{rules.get('group', 'default')}"

    def analyze_text_file(
        self,
        text_file_path: str,
        language: str,
        include_english_forms: bool = True,
        theme_name: str = "",
        metadata: dict | None = None,
    ):
        """Analyzes one text file and returns counts, lines, audit rows, and context rows."""
        rules = self._get_rules(language)
        with open(text_file_path, "r", encoding="utf-8") as f:
            raw_text = f.read()

        total_words, tokenizer_used = self._tokenize_raw_words(raw_text, language, rules)
        entries = self._build_keyword_entries(language, include_english_forms)

        # Track shared normalized forms within this theme/language run
        form_to_keywords: dict[str, set[str]] = defaultdict(set)
        for e in entries:
            norm_form = casefold_for_lang(normalize_text(e["form"], language, rules), language, rules)
            form_to_keywords[norm_form].add(e["keyword"])

        norm_text = normalize_text(raw_text, language, rules)
        doc_len = max(len(norm_text), 1)

        # Sentence spans in normalized text
        spans: list[tuple[int, int, str]] = []
        cursor = 0
        for m in SENTENCE_SPLIT_RE.finditer(norm_text):
            sent = norm_text[cursor:m.start()].strip()
            if sent:
                spans.append((cursor, m.start(), sent))
            cursor = m.end()
        tail = norm_text[cursor:].strip()
        if tail:
            spans.append((cursor, len(norm_text), tail))
        if not spans and norm_text:
            spans.append((0, len(norm_text), norm_text))

        keyword_counts: Counter[str] = Counter()
        keyword_lines: dict[str, list[str]] = defaultdict(list)
        form_counts_by_kw: dict[tuple[str, str, str], int] = Counter()
        audit_rows: list[dict] = []
        context_rows: list[dict] = []

        compiled_entries = []
        for e in entries:
            is_fb = e["source"] == "english_fallback"
            form_norm = e["form"] if (is_fb and is_short_acronym(e["form"])) else normalize_text(e["form"], language, rules)
            pat, rule_label = self._compile_form_pattern(form_norm, language, rules, is_fb)
            norm_key = casefold_for_lang(normalize_text(e["form"], language, rules), language, rules)
            compiled_entries.append((e, pat, rule_label, norm_key))

        meta = metadata or {"ISO_3": "", "File Name": os.path.basename(text_file_path), "Year": "", "Language": language}

        for sent_idx, (s_start, s_end, sent_text) in enumerate(spans):
            for e, pat, rule_label, norm_key in compiled_entries:
                for match in pat.finditer(sent_text):
                    matched_surface = match.group(0)
                    kw = e["keyword"]
                    src = e["source"]
                    keyword_counts[kw] += 1
                    keyword_lines[kw].append(sent_text.replace("\n", " "))
                    form_counts_by_kw[(kw, matched_surface, src)] += 1

                    abs_start = s_start + match.start()
                    abs_end = s_start + match.end()
                    rel_pos = round(abs_start / doc_len, 4)

                    is_shared = len(form_to_keywords[norm_key]) > 1
                    is_short = is_short_term_flag(matched_surface, language, src)
                    case_mismatch = (
                        src == "english_fallback"
                        and is_short_acronym(e["form"])
                        and matched_surface != e["form"]
                    )

                    audit_rows.append({
                        "ISO_3": meta["ISO_3"],
                        "File Name": meta["File Name"],
                        "Year": meta["Year"],
                        "Language": language,
                        "Theme": theme_name,
                        "Keyword": kw,
                        "Matched Form": matched_surface,
                        "match_source": src,
                        "rule_applied": rule_label,
                        "is_shared_form": is_shared,
                        "short_term_flag": is_short,
                        "case_mismatch_flag": case_mismatch,
                        "snippet": sent_text[:280],
                    })
                    context_rows.append({
                        "ISO_3": meta["ISO_3"],
                        "File Name": meta["File Name"],
                        "Year": meta["Year"],
                        "Language": language,
                        "Theme": theme_name,
                        "Keyword": kw,
                        "Matched Form": matched_surface,
                        "match_source": src,
                        "rule_applied": rule_label,
                        "sentence_index": sent_idx,
                        "char_start": abs_start,
                        "char_end": abs_end,
                        "relative_position": rel_pos,
                        "sentence_text": sent_text,
                    })

        total_keywords = sum(keyword_counts.values())
        return {
            "total_words": total_words,
            "tokenizer_used": tokenizer_used,
            "total_keywords": total_keywords,
            "keyword_counts": keyword_counts,
            "keyword_lines": dict(keyword_lines),
            "form_counts": form_counts_by_kw,
            "audit_rows": audit_rows,
            "context_rows": context_rows,
        }

    # Backwards-compatible tuple return for GUI display helper
    def process_text_file(self, text_file_path: str, language: str, include_english_forms: bool = True):
        res = self.analyze_text_file(text_file_path, language, include_english_forms=include_english_forms)
        return res["total_words"], res["total_keywords"], res["keyword_counts"], res["keyword_lines"]

    def process_text_folder(
        self,
        input_folder_path: str,
        keywords_file_path: str,
        output_folder_path: str | None = None,
        include_english_forms: bool = True,
        generate_audit_and_summaries: bool = True,
        export_full_context_index: bool = False,
        export_unused_forms: bool = False,
        context_format: str = "parquet",
        append_timestamp: bool = False,
    ) -> dict[str, str]:
        """Processes all .txt files in a folder and writes tagged outputs + manifest."""
        self.text_files_paths = sorted(
            os.path.join(input_folder_path, f)
            for f in os.listdir(input_folder_path)
            if f.lower().endswith(".txt")
        )

        out_dir = output_folder_path or input_folder_path
        os.makedirs(out_dir, exist_ok=True)

        tag = extract_theme_tag(keywords_file_path)
        if append_timestamp:
            tag = f"{tag}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        theme_name = self._get_theme_name(extract_theme_tag(keywords_file_path))

        primary_fields = [
            "ISO_3",
            "File Name",
            "Year",
            "Language",
            "Theme",
            "Number of words",
            "Total References in Documents",
        ]

        summary_rows = []
        all_audit_rows = []
        all_context_rows = []
        lang_stats: dict[str, dict] = defaultdict(lambda: {
            "docs": 0,
            "raw_words": 0,
            "total_hits": 0,
            "native_hits": 0,
            "fallback_hits": 0,
            "flagged_hits": 0,
            "matched_keywords": set(),
            "form_counter": Counter(),
            "form_docs": defaultdict(set),
            "form_snippet": {},
        })

        loaded_forms_by_lang: dict[str, list[dict]] = {}
        matched_forms_by_lang: dict[str, set[tuple[str, str, str]]] = defaultdict(set)
        missing_col_by_lang: dict[str, bool] = {}

        for text_file in self.text_files_paths:
            meta = self._get_textfile_metadata(text_file)
            lang = meta["Language"]

            if lang not in loaded_forms_by_lang:
                _, is_missing = self._resolve_language_column(lang)
                missing_col_by_lang[lang] = is_missing
                loaded_forms_by_lang[lang] = self._build_keyword_entries(lang, include_english_forms)

            res = self.analyze_text_file(
                text_file,
                lang,
                include_english_forms=include_english_forms,
                theme_name=theme_name,
                metadata=meta,
            )

            sorted_kw_counts = {k.capitalize(): v for k, v in sorted(res["keyword_counts"].items())}

            row = {
                "ISO_3": meta["ISO_3"],
                "File Name": meta["File Name"],
                "Year": meta["Year"],
                "Language": lang,
                "Theme": theme_name,
                "Number of words": res["total_words"],
                "Total References in Documents": res["total_keywords"],
            }
            row.update(sorted_kw_counts)
            summary_rows.append(row)

            st = lang_stats[lang]
            st["docs"] += 1
            st["raw_words"] += res["total_words"]
            st["total_hits"] += res["total_keywords"]
            for kw, cnt in res["keyword_counts"].items():
                if cnt > 0:
                    st["matched_keywords"].add(kw)

            for ar in res["audit_rows"]:
                if ar["match_source"] == "native":
                    st["native_hits"] += 1
                else:
                    st["fallback_hits"] += 1
                if ar["is_shared_form"] or ar["short_term_flag"] or ar["case_mismatch_flag"]:
                    st["flagged_hits"] += 1
                f_key = (ar["Keyword"], ar["Matched Form"])
                st["form_counter"][f_key] += 1
                st["form_docs"][f_key].add(meta["File Name"])
                st["form_snippet"].setdefault(f_key, ar["snippet"])

            if export_unused_forms:
                rules = self._get_rules(lang)
                for e in loaded_forms_by_lang[lang]:
                    norm_entry_form = casefold_for_lang(
                        normalize_text(e["form"], lang, rules), lang, rules
                    )
                    for ar in res["audit_rows"]:
                        if ar["Keyword"] == e["keyword"] and ar["match_source"] == e["source"]:
                            norm_matched = casefold_for_lang(
                                normalize_text(ar["Matched Form"], lang, rules), lang, rules
                            )
                            if norm_matched == norm_entry_form or norm_entry_form in norm_matched:
                                matched_forms_by_lang[lang].add((e["keyword"], e["form"], e["source"]))

            if generate_audit_and_summaries:
                all_audit_rows.extend(res["audit_rows"])
            if export_full_context_index:
                all_context_rows.extend(res["context_rows"])

        created_files: dict[str, str] = {}

        # 1. Always export output_<tag>.csv (lean numeric matrix, 0-filled keyword counts)
        output_csv = os.path.join(out_dir, f"output_{tag}.csv")
        dynamic_fields = sorted({
            k for r in summary_rows for k in r.keys() if k not in primary_fields
        })
        fieldnames = primary_fields + dynamic_fields
        with open(output_csv, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, restval=0)
            writer.writeheader()
            for r in summary_rows:
                writer.writerow(r)
        created_files["output"] = output_csv

        # 2. Optional audit & language summaries
        if generate_audit_and_summaries:
            audit_csv = os.path.join(out_dir, f"matches_audit_{tag}.csv")
            pd.DataFrame(all_audit_rows).to_csv(audit_csv, index=False, encoding="utf-8")
            created_files["matches_audit"] = audit_csv

            all_kw_set = set(self.keywords_df["Keywords"].dropna().astype(str).str.strip()) if self.keywords_df is not None else set()
            lang_summary_rows = []
            top_forms_rows = []

            for lang, st in sorted(lang_stats.items()):
                total_hits = st["total_hits"]
                raw_words = max(st["raw_words"], 1)
                native_pct = round(100.0 * st["native_hits"] / total_hits, 2) if total_hits else 0.0
                fb_pct = round(100.0 * st["fallback_hits"] / total_hits, 2) if total_hits else 0.0
                zero_hits = len(all_kw_set - st["matched_keywords"])

                lang_summary_rows.append({
                    "Theme": theme_name,
                    "Language": lang,
                    "docs": st["docs"],
                    "raw_words": st["raw_words"],
                    "total_hits": total_hits,
                    "hits_per_1k_words": round(1000.0 * total_hits / raw_words, 4),
                    "pct_native": native_pct,
                    "pct_english_fallback": fb_pct,
                    "matched_keywords": len(st["matched_keywords"]),
                    "zero_hit_keywords": zero_hits,
                    "flagged_hits": st["flagged_hits"],
                })

                kw_totals = Counter()
                for (kw, _form), cnt in st["form_counter"].items():
                    kw_totals[kw] += cnt

                for (kw, form), cnt in st["form_counter"].most_common(100):
                    share_pct = round(100.0 * cnt / max(kw_totals[kw], 1), 2)
                    top_forms_rows.append({
                        "Theme": theme_name,
                        "Language": lang,
                        "Keyword": kw,
                        "Matched Form": form,
                        "hit_count": cnt,
                        "hits_per_1k_words": round(1000.0 * cnt / raw_words, 4),
                        "pct_of_keyword_hits": share_pct,
                        "doc_frequency": len(st["form_docs"][(kw, form)]),
                        "sample_snippet": st["form_snippet"].get((kw, form), ""),
                    })

            lang_sum_csv = os.path.join(out_dir, f"summary_by_language_{tag}.csv")
            pd.DataFrame(lang_summary_rows).to_csv(lang_sum_csv, index=False, encoding="utf-8")
            created_files["summary_by_language"] = lang_sum_csv

            top_forms_csv = os.path.join(out_dir, f"top_forms_by_language_{tag}.csv")
            pd.DataFrame(top_forms_rows).to_csv(top_forms_csv, index=False, encoding="utf-8")
            created_files["top_forms_by_language"] = top_forms_csv

        # 3. Optional Full Context Index (un-sampled)
        if export_full_context_index:
            ctx_df = pd.DataFrame(all_context_rows)
            fmt = context_format.lower().strip()
            if fmt == "parquet" and self.capabilities.get("pyarrow"):
                ctx_path = os.path.join(out_dir, f"contexts_full_{tag}.parquet")
                ctx_df.to_parquet(ctx_path, index=False)
            elif fmt == "csv.gz":
                ctx_path = os.path.join(out_dir, f"contexts_full_{tag}.csv.gz")
                ctx_df.to_csv(ctx_path, index=False, compression="gzip", encoding="utf-8")
            else:
                ctx_path = os.path.join(out_dir, f"contexts_full_{tag}.csv")
                ctx_df.to_csv(ctx_path, index=False, encoding="utf-8")
            created_files["contexts_full"] = ctx_path

        # 4. Optional Unused Forms Export (opt-in)
        if export_unused_forms:
            unused_rows = []
            for lang, entries in sorted(loaded_forms_by_lang.items()):
                docs_n = lang_stats[lang]["docs"]
                is_missing = missing_col_by_lang.get(lang, False)
                rules = self._get_rules(lang)
                matched_set = matched_forms_by_lang.get(lang, set())

                for e in entries:
                    key = (e["keyword"], e["form"], e["source"])
                    if key in matched_set:
                        continue
                    if is_missing and e["source"] == "native":
                        reason = "missing_language_column"
                    elif e["source"] == "native" and is_covered_by_rule_heuristic(e["form"], lang, rules):
                        reason = "covered_by_rule"
                    else:
                        reason = "no_match"
                    unused_rows.append({
                        "Theme": theme_name,
                        "Language": lang,
                        "docs_in_language": docs_n,
                        "Keyword": e["keyword"],
                        "Form": e["form"],
                        "match_source": e["source"],
                        "hit_count": 0,
                        "reason": reason,
                    })

            unused_csv = os.path.join(out_dir, f"unused_forms_{tag}.csv")
            pd.DataFrame(
                unused_rows,
                columns=[
                    "Theme",
                    "Language",
                    "docs_in_language",
                    "Keyword",
                    "Form",
                    "match_source",
                    "hit_count",
                    "reason",
                ],
            ).to_csv(unused_csv, index=False, encoding="utf-8")
            created_files["unused_forms"] = unused_csv

        # 5. Always export run_manifest_<tag>.json
        manifest_path = os.path.join(out_dir, f"run_manifest_{tag}.json")
        manifest = {
            "app_version": APP_VERSION,
            "timestamp_utc": datetime.utcnow().isoformat() + "Z",
            "tag": tag,
            "theme": theme_name,
            "input_folder": input_folder_path,
            "output_folder": out_dir,
            "keywords_file": keywords_file_path,
            "document_count": len(self.text_files_paths),
            "include_english_forms": include_english_forms,
            "generate_audit_and_summaries": generate_audit_and_summaries,
            "export_full_context_index": export_full_context_index,
            "export_unused_forms": export_unused_forms,
            "context_format": context_format,
            "capabilities": self.capabilities,
            "warnings": self.warnings,
            "outputs": created_files,
        }
        with open(manifest_path, "w", encoding="utf-8") as mf:
            json.dump(manifest, mf, indent=2, ensure_ascii=False)
        created_files["manifest"] = manifest_path

        return created_files


class Main(Tk):
    """GUI window for Keyword Counter v2."""

    def __init__(self):
        super().__init__()
        self.title("Keywords Counters v2")
        self.geometry("1160x840+300+60")
        self.configure(bg="#4A4A4C")

        self.font1 = ("Arial", 10, "bold")
        self.font2 = ("Arial", 10)
        self.font3 = ("Arial", 11, "bold")
        self.font4 = ("Arial", 11)
        self.font6 = ("Arial", 12)

        self.data_manager = DataManager()
        self.file_number = 0
        self.keyword_lines: dict[str, list[str]] = {}

        self.include_english_var = BooleanVar(value=True)
        self.audit_summaries_var = BooleanVar(value=True)
        self.full_context_var = BooleanVar(value=False)
        self.unused_forms_var = BooleanVar(value=False)
        self.timestamp_var = BooleanVar(value=False)
        self.context_format_var = StringVar(value="parquet")

        self.populate_window()

    def populate_window(self):
        Label(
            self,
            text="KEYWORDS COUNTERS V2",
            fg="#EEEEEE",
            bg="#1C1C1E",
            font=("Arial", 16, "bold"),
        ).pack(pady=8, fill=X, ipady=5)

        # Tokenizer status strip
        caps = self.data_manager.capabilities
        status_txt = (
            f"Tokenizers: fugashi={'OK' if caps['fugashi'] else 'MISSING'} | "
            f"jieba={'OK' if caps['jieba'] else 'MISSING'} | "
            f"pythainlp={'OK' if caps['pythainlp'] else 'MISSING'} | "
            f"parquet={'OK' if caps['pyarrow'] else 'CSV fallback'}"
        )
        status_fg = "#A7F3D0" if all(caps.values()) else "#FDE68A"
        Label(self, text=status_txt, fg=status_fg, bg="#2C2C2E", font=("Arial", 9)).pack(fill=X, ipady=3)

        # Inputs
        input_frame = Frame(self, bg="#4A4A4C")
        input_frame.pack(pady=10)

        Label(input_frame, text="INPUT FOLDER", font=self.font3, fg="#EEEEEE", bg="#4A4A4C").grid(row=0, column=0, sticky=E)
        self.folder_entry = Entry(input_frame, width=54, font=self.font4)
        self.folder_entry.grid(row=0, column=1, padx=10)
        Button(input_frame, text="SELECT", font=self.font3, width=8, fg="#EEEEEE", bg="#3A3A3C", command=self.select_folder).grid(row=0, column=2)

        Label(input_frame, text="DOC NAME FILE", font=self.font3, fg="#EEEEEE", bg="#4A4A4C").grid(row=1, column=0, sticky=E)
        self.doc_name_entry = Entry(input_frame, width=54, font=self.font4)
        self.doc_name_entry.grid(row=1, column=1, padx=10, pady=5)
        Button(input_frame, text="SELECT", font=self.font3, width=8, fg="#EEEEEE", bg="#3A3A3C", command=self.select_doc_name_file).grid(row=1, column=2)

        Label(input_frame, text="KEYWORDS FILE", font=self.font3, fg="#EEEEEE", bg="#4A4A4C").grid(row=2, column=0, sticky=E)
        self.keywords_entry = Entry(input_frame, width=54, font=self.font4)
        self.keywords_entry.grid(row=2, column=1, padx=10)
        Button(input_frame, text="SELECT", font=self.font3, width=8, fg="#EEEEEE", bg="#3A3A3C", command=self.select_keywords_file).grid(row=2, column=2)

        Label(input_frame, text="OUTPUT FOLDER", font=self.font3, fg="#EEEEEE", bg="#4A4A4C").grid(row=3, column=0, sticky=E)
        self.output_folder_entry = Entry(input_frame, width=54, font=self.font4)
        self.output_folder_entry.grid(row=3, column=1, padx=10, pady=5)
        Button(input_frame, text="SELECT", font=self.font3, width=8, fg="#EEEEEE", bg="#3A3A3C", command=self.select_output_folder).grid(row=3, column=2)

        # Toggles
        opts = Frame(self, bg="#4A4A4C")
        opts.pack(pady=4)

        Checkbutton(opts, text="Include English Keyword-forms", variable=self.include_english_var, fg="#EEEEEE", bg="#4A4A4C", selectcolor="#2C2C2E").grid(row=0, column=0, padx=6)
        Checkbutton(opts, text="Audit & Language Summaries", variable=self.audit_summaries_var, fg="#EEEEEE", bg="#4A4A4C", selectcolor="#2C2C2E").grid(row=0, column=1, padx=6)
        Checkbutton(opts, text="Full Context Index (no sampling)", variable=self.full_context_var, fg="#EEEEEE", bg="#4A4A4C", selectcolor="#2C2C2E").grid(row=0, column=2, padx=6)
        Checkbutton(opts, text="Export Unused Forms", variable=self.unused_forms_var, fg="#EEEEEE", bg="#4A4A4C", selectcolor="#2C2C2E").grid(row=0, column=3, padx=6)
        Checkbutton(opts, text="Append Timestamp", variable=self.timestamp_var, fg="#EEEEEE", bg="#4A4A4C", selectcolor="#2C2C2E").grid(row=0, column=4, padx=6)

        Label(opts, text="Context Format:", fg="#EEEEEE", bg="#4A4A4C").grid(row=0, column=5, padx=(8, 2))
        OptionMenu(opts, self.context_format_var, "parquet", "csv.gz", "csv").grid(row=0, column=6)

        # Action row
        action_row = Frame(self, bg="#4A4A4C")
        action_row.pack(pady=8)
        self.output_button = Button(action_row, text="OUTPUT", font=self.font3, width=10, fg="#EEEEEE", bg="#3A3A3C", command=self.start_output_thread)
        self.output_button.pack(side=LEFT, padx=6)
        Button(action_row, text="CLEAR", font=self.font3, width=10, fg="#EEEEEE", bg="#3A3A3C", command=self.clear_all).pack(side=LEFT, padx=6)
        self.status_label = Label(action_row, text="Ready", fg="#E5E7EB", bg="#4A4A4C", font=self.font2)
        self.status_label.pack(side=LEFT, padx=12)

        # File viewer bar
        nav_frame = Frame(self, bg="#4A4A4C")
        nav_frame.pack(pady=6)
        Label(nav_frame, text="CURRENT TEXT FILE", font=self.font3, fg="#EEEEEE", bg="#4A4A4C").grid(row=0, column=0, sticky=E)
        self.textfile_entry = Entry(nav_frame, width=44, font=self.font4)
        self.textfile_entry.grid(row=0, column=1, padx=10)
        Button(nav_frame, text="PREV", font=self.font3, width=8, fg="#EEEEEE", bg="#3A3A3C", command=self.previous).grid(row=0, column=2)
        Button(nav_frame, text="NEXT", font=self.font3, width=8, fg="#EEEEEE", bg="#3A3A3C", command=self.next).grid(row=0, column=3, padx=10)

        # Listbox + sentences
        out_frame = Frame(self, bg="#4A4A4C")
        out_frame.pack(padx=10, pady=10, fill="both", expand=True)

        kw_frame = Frame(out_frame)
        kw_frame.pack(side=LEFT, padx=10)
        self.keyword_listbox = Listbox(kw_frame, width=45, height=22, font=self.font6)
        self.keyword_listbox.pack(side=LEFT)
        self.keyword_listbox.bind("<ButtonRelease-1>", self.display_keyword_lines)
        sb = Scrollbar(kw_frame, orient=VERTICAL, command=self.keyword_listbox.yview)
        sb.pack(side=RIGHT, fill=Y)
        self.keyword_listbox.config(yscrollcommand=sb.set)

        sent_frame = Frame(out_frame)
        sent_frame.pack(side=LEFT, padx=10, fill="both", expand=True)
        self.output_box = scrolledtext.ScrolledText(sent_frame, wrap=WORD, width=68, height=26)
        self.output_box.pack(fill="both", expand=True)

    def select_folder(self):
        p = filedialog.askdirectory(initialdir=os.getcwd(), title="Select Input Folder")
        if p:
            self.folder_entry.delete(0, END)
            self.folder_entry.insert(0, p)

    def select_output_folder(self):
        p = filedialog.askdirectory(initialdir=os.getcwd(), title="Select Output Folder")
        if p:
            self.output_folder_entry.delete(0, END)
            self.output_folder_entry.insert(0, p)

    def select_doc_name_file(self):
        p = filedialog.askopenfilename(initialdir=os.getcwd(), filetypes=[("Excel Files", "*.xlsx"), ("CSV Files", "*.csv")])
        if p:
            self.doc_name_entry.delete(0, END)
            self.doc_name_entry.insert(0, p)

    def select_keywords_file(self):
        p = filedialog.askopenfilename(initialdir=os.getcwd(), filetypes=[("Excel Files", "*.xlsx"), ("CSV Files", "*.csv")])
        if p:
            self.keywords_entry.delete(0, END)
            self.keywords_entry.insert(0, p)

    def start_output_thread(self):
        folder = self.folder_entry.get().strip()
        doc_file = self.doc_name_entry.get().strip()
        kw_file = self.keywords_entry.get().strip()
        out_folder = self.output_folder_entry.get().strip() or None

        if not folder:
            messagebox.showerror("Error", "No input folder selected.")
            return
        if not doc_file:
            messagebox.showerror("Error", "No doc name file selected.")
            return
        if not kw_file:
            messagebox.showerror("Error", "No keywords file selected.")
            return

        self.output_button.configure(state=DISABLED)
        self.status_label.configure(text="Processing in background...")

        params = {
            "folder": folder,
            "doc_file": doc_file,
            "kw_file": kw_file,
            "out_folder": out_folder,
            "include_english": self.include_english_var.get(),
            "audit": self.audit_summaries_var.get(),
            "context": self.full_context_var.get(),
            "unused_forms": self.unused_forms_var.get(),
            "ctx_fmt": self.context_format_var.get(),
            "timestamp": self.timestamp_var.get(),
        }
        threading.Thread(target=self._run_worker, args=(params,), daemon=True).start()

    def _run_worker(self, params: dict):
        try:
            self.data_manager.load_files(params["doc_file"], params["kw_file"])
            created = self.data_manager.process_text_folder(
                input_folder_path=params["folder"],
                keywords_file_path=params["kw_file"],
                output_folder_path=params["out_folder"],
                include_english_forms=params["include_english"],
                generate_audit_and_summaries=params["audit"],
                export_full_context_index=params["context"],
                export_unused_forms=params["unused_forms"],
                context_format=params["ctx_fmt"],
                append_timestamp=params["timestamp"],
            )
            self.after(0, lambda: self._on_success(created, params["include_english"]))
        except Exception as exc:
            err_msg = str(exc)
            self.after(0, lambda: self._on_error(err_msg))

    def _on_success(self, created: dict[str, str], include_english: bool):
        self.output_button.configure(state=NORMAL)
        self.status_label.configure(text="Done")
        summary = "\n".join(f"- {k}: {os.path.basename(v)}" for k, v in created.items())
        warn_note = f"\n\nWarnings ({len(self.data_manager.warnings)}): check run_manifest JSON." if self.data_manager.warnings else ""
        messagebox.showinfo("Success", f"Outputs generated:\n{summary}{warn_note}")

        if self.data_manager.text_files_paths:
            self.file_number = 0
            self._load_file_into_viewer(self.file_number, include_english)

    def _on_error(self, err_msg: str):
        self.output_button.configure(state=NORMAL)
        self.status_label.configure(text="Error")
        messagebox.showerror("Error", f"Processing failed:\n{err_msg}")

    def _load_file_into_viewer(self, idx: int, include_english: bool | None = None):
        if include_english is None:
            include_english = self.include_english_var.get()
        current_textfile = self.data_manager.text_files_paths[idx]
        self.textfile_entry.delete(0, END)
        self.textfile_entry.insert(0, current_textfile)
        meta = self.data_manager._get_textfile_metadata(current_textfile)
        res = self.data_manager.analyze_text_file(current_textfile, meta["Language"], include_english_forms=include_english)
        self.display_keywords(
            (res["total_words"], res["total_keywords"], res["keyword_counts"], res["keyword_lines"]),
            meta,
        )

    def previous(self):
        self.clear()
        if self.file_number > 0:
            self.file_number -= 1
            self._load_file_into_viewer(self.file_number)

    def next(self):
        self.clear()
        if self.file_number < len(self.data_manager.text_files_paths) - 1:
            self.file_number += 1
            self._load_file_into_viewer(self.file_number)

    def display_keywords(self, keywords_data: tuple, file_metadata: dict):
        self.keyword_listbox.delete(0, END)
        self.keyword_lines = keywords_data[3]

        self.keyword_listbox.insert(END, f"  File Name: {file_metadata['File Name']}")
        self.keyword_listbox.insert(END, f"  Year: {file_metadata['Year']}")
        self.keyword_listbox.insert(END, f"  Language: {file_metadata['Language']}")
        self.keyword_listbox.insert(END, f"  Total Words (Raw): {keywords_data[0]}")
        self.keyword_listbox.insert(END, " ")
        self.keyword_listbox.insert(END, f"  {'Keywords'.upper()}")
        self.keyword_listbox.insert(END, f"  Total: {keywords_data[1]}")
        self.keyword_listbox.insert(END, " ")
        self.keyword_listbox.insert(END, "  Click a keyword to view sentences")
        self.keyword_listbox.itemconfig(END, {"fg": "red"})
        self.keyword_listbox.insert(END, " ")

        if keywords_data[1] > 0:
            for keyword, count in keywords_data[2].items():
                if count > 0:
                    self.keyword_listbox.insert(END, f"  {keyword}:    {count}")
        else:
            self.keyword_listbox.insert(END, "  No Keywords Found!")

    def display_keyword_lines(self, event):
        try:
            self.output_box.configure(state=NORMAL)
            selected_index = self.keyword_listbox.curselection()
            if selected_index:
                selected_item = self.keyword_listbox.get(selected_index)
                keyword = selected_item.split(":")[0].strip()
                self.output_box.delete("1.0", END)
                for number, line in enumerate(self.keyword_lines.get(keyword, []), start=1):
                    self.output_box.insert(END, f"{number}. {line}\n\n")
            self.output_box.configure(state=DISABLED)
        except KeyError:
            pass

    def clear(self):
        self.output_box.configure(state=NORMAL)
        self.keyword_listbox.delete(0, END)
        self.output_box.delete("1.0", END)
        self.textfile_entry.delete(0, END)

    def clear_all(self):
        self.folder_entry.delete(0, END)
        self.doc_name_entry.delete(0, END)
        self.keywords_entry.delete(0, END)
        self.output_folder_entry.delete(0, END)
        self.clear()


if __name__ == "__main__":
    app = Main()
    app.mainloop()
