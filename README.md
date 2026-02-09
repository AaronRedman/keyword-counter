# Keyword Counter

A Python GUI application for counting occurrences of user-defined keywords in text documents. Supports multilingual keyword matching, batch processing, sentence-level context retrieval, and standardized CSV output.


## Quick Start

### Option 1: Using the Compiled Application

**No Python installation required!**

1. Download `keyword_counter.exe`
2. Double-click to run
3. Follow the [Usage Instructions](#usage) below

### Option 2: Running the Python Script

**Requirements:**
- Python 3.x
- Dependencies: `openpyxl`, `numpy`

**Installation:**
```bash
pip install openpyxl numpy
```

**Run:**
```bash
python keyword_counter.py
```

## Usage

### Step 1: Select Input Files

1. **Input Folder** — Click "Select" to choose a folder containing your text (.txt) files
2. **Doc Name File** — Provide the document metadata file (CSV/Excel) with columns: `ISO Alpha-3 code`, `File Name`, `Year of publication`, `Language`
3. **Keywords File** — Provide the keywords reference file (Excel) defining which keywords to search for in each language

### Step 2: Generate Output

- Click **"Output"** to process all text files and generate `output.csv`
- Use **"Prev"** and **"Next"** to navigate between individual files
- Click any keyword to view sentences containing that keyword
- Click **"Clear"** to reset the interface

## Input File Formats

### Document Metadata File (CSV/Excel)

| ISO Alpha-3 code | File Name            | Year of publication | Language |
|-------------------|----------------------|---------------------|----------|
| AFG               | AFG_NCF_CSA_2019_E  | 2019                | English  |
| ALB               | ALB_NCF_ENA_2014_A  | 2014                | Albanian |
| DZA               | DZA_NCF_NAWA_2009   | 2009                | Arabic   |

### Keywords File (Excel)

- **Column A:** English keyword labels (e.g., "climate change", "biodiversity")
- **Subsequent columns:** Translations for each language
- Multiple rows allowed for alternative translations
- Empty cells allowed when no translation exists

| Keywords                 | Arabic         | Armenian    | Slovenian         |
|--------------------------|----------------|-------------|-------------------|
| sustainability           | استدامة        | կայունություն | trajnost          |
|                          | الاستدامة      |             |                   |
| sustainable development  | التنمية المستدامة | կայուն զարգացում | trajnostni razvoj |

### Text Files

- Format: `.txt` with UTF-8 encoding
- File names must match the `File Name` column in metadata file

## Output Format

The `output.csv` contains:

| Field                        | Description                                   |
|------------------------------|-----------------------------------------------|
| ISO Alpha-3 code             | Country code                                  |
| File Name                    | Document identifier                           |
| Year of publication          | Publication year                              |
| Language                     | Document language                             |
| Number of words              | Total word count (excluding stopwords)        |
| Total References in Documents| Total keyword matches                         |
| Standardized Keyword Counts  | Keyword frequency per million words           |
| *(Individual keywords)*      | Count for each keyword                        |

## How It Works

### Keyword Matching

- **Languages with word boundaries** (English, Spanish, etc.): Uses exact phrase matching with case-insensitive search
- **Asian languages** (Chinese, Japanese): Direct string matching with language-appropriate sentence delimiters

### Example

"climate change" matches "Climate Change" but NOT "climate" alone or "climate of change"

## Customization (For Script Users)

### Adding Keywords

Edit the Keywords File (Excel) — no code changes needed.

### Adding Language Support

For Asian languages without word boundaries, modify:

```python
if language in {"Japanese", "Chinese"}:
    # Add your language here
```

### Modifying Output Fields

Add calculated fields in the processing method:

```python
row.update({
    "Keyword Density": total_keywords / total_words
})
```

## Citation

If you use this software in your research:

> Yang, S. X. (2025). *Keyword Counter: A Multilingual Text Analysis Tool for Document Keyword Counting* (Version 1.0) [Computer software]. https://github.com/SukieXYang/keyword-counter

**BibTeX:**

```bibtex
@software{yang_2025_keywordcounter,
  author       = {Yang, Sukie X.},
  title        = {{Keyword Counter: A Multilingual Text Analysis Tool
                   for Document Keyword Counting}},
  year         = 2025,
  version      = {v1.0.0},
  url          = {https://github.com/SukieXYang/keyword-counter}
}
```

## Resources

- [Python Documentation](https://docs.python.org/3/)
- [Tkinter Tutorial](https://docs.python.org/3/library/tkinter.html)
- [Regular Expressions](https://docs.python.org/3/library/re.html)
- [Convert Python Script to .exe](https://www.geeksforgeeks.org/convert-python-script-to-exe-file/)

## License

MIT License — See [LICENSE](LICENSE) file for details.

## Author

**Sukie X. Yang**  
University of Pennsylvania, Philadelphia, PA  
[ORCID: 0000-0003-4756-6338](https://orcid.org/0000-0003-4756-6338)
