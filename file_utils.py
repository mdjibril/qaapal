from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from io import BytesIO
import re
import zipfile

MAPPING_UNIT_CODE_PATTERN = r"[A-Za-z0-9/._-]+"

def set_cell_border(cell, **kwargs):
    """
    Utility to set specific cell borders using XML.
    Example: set_cell_border(cell, top={"val": "nil"}, bottom={"val": "nil"})
    """
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcBorders = tcPr.find(qn('w:tcBorders'))
    if tcBorders is None:
        tcBorders = OxmlElement('w:tcBorders')
        tcPr.append(tcBorders)
    for edge in ('start', 'top', 'end', 'bottom', 'left', 'right'):
        edge_data = kwargs.get(edge)
        if edge_data:
            tag = 'w:{}'.format(edge)
            element = tcBorders.find(qn(tag))
            if element is None:
                element = OxmlElement(tag)
                tcBorders.append(element)
            for key in ["val", "color", "sz", "space", "shadow"]:
                if key in edge_data:
                    element.set(qn('w:{}'.format(key)), str(edge_data[key]))

def set_cell_background(cell, color):
    """Set cell background color (hex string like 'D9D9D9')."""
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), color)
    tcPr.append(shd)

def _set_fixed_col_widths(table, widths_inches):
    """Force a fixed table layout and set column widths so Word respects them."""
    table.autofit = False
    table.width = Inches(sum(widths_inches))
    tbl = table._tbl
    tblPr = tbl.tblPr
    if tblPr is None:
        tblPr = OxmlElement('w:tblPr')
        tbl.insert(0, tblPr)
    tblLayout = tblPr.find(qn('w:tblLayout'))
    if tblLayout is None:
        tblLayout = OxmlElement('w:tblLayout')
        tblPr.append(tblLayout)
    tblLayout.set(qn('w:type'), 'fixed')
    for i, width in enumerate(widths_inches):
        table.columns[i].width = Inches(width)
        for cell in table.columns[i].cells:
            cell.width = Inches(width)

def add_page_number(run):
    """Adds a dynamic page number field to a run."""
    fldChar1 = OxmlElement('w:fldChar')
    fldChar1.set(qn('w:fldCharType'), 'begin')
    
    instrText = OxmlElement('w:instrText')
    instrText.set(qn('xml:space'), 'preserve')
    instrText.text = "PAGE"
    
    fldChar2 = OxmlElement('w:fldChar')
    fldChar2.set(qn('w:fldCharType'), 'end')
    
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)

def get_unit_number(unit_code):
    """Extract the 3-digit unit number from supported unit code formats."""
    try:
        parts = [part.strip() for part in str(unit_code).split("/") if part.strip()]
        for part in parts:
            if re.fullmatch(r"\d{3}", part):
                # Convert to int then back to string to remove leading zeros (e.g., '008' -> '8')
                return str(int(part))
        return str(unit_code).strip()
    except (ValueError, IndexError, AttributeError):
        return str(unit_code).strip()

def _short_unit_label(unit_code):
    """Return a compact 'Unit N' label for a unit code like 'ICT/CNT/008/L2'."""
    num = get_unit_number(unit_code)
    if num and num.isdigit():
        return f"Unit {num}"
    return str(unit_code).strip()

def _parse_single_mapping(inner_content):
    # Split the inner content by semicolon, but only if a new Unit Code follows.
    segments = re.split(rf';\s*(?={MAPPING_UNIT_CODE_PATTERN}\s*-)', inner_content)
    
    unit_nums = []
    mapping_parts = []

    for segment in segments:
        if '-' in segment:
            u_code, mapping = segment.split('-', 1)
            unit_nums.append(get_unit_number(u_code.strip()))
            mapping_parts.append(mapping.strip())
        else:
            mapping_parts.append(segment.strip())
            
    final_units = ", ".join(dict.fromkeys(unit_nums))
    final_mapping = "; ".join(mapping_parts)
    return final_units, final_mapping

SECTION_HEADER_REGEX = re.compile(
    r'\n\s*-----\s*(UNSUPPORTED SELECTED CRITERIA|CRITERIA GUIDANCE|SUMMARY OF PERFORMANCE CRITERIA|SUMMARY OF CRITERIA COVERED)\s*-----',
    flags=re.IGNORECASE
)

def split_report_sections(report_text):
    """
    Splits full report text into structured sections:
    - narrative: Text before any recognized delimiter
    - unsupported: Content under UNSUPPORTED SELECTED CRITERIA
    - guidance: Content under CRITERIA GUIDANCE
    - summary: Content under SUMMARY OF...
    """
    text = str(report_text or "")
    matches = list(SECTION_HEADER_REGEX.finditer(text))
    if not matches:
        return {
            "narrative": text.strip(),
            "unsupported": "",
            "guidance": "",
            "summary": "",
        }

    narrative = text[:matches[0].start()].strip()
    sections = {
        "narrative": narrative,
        "unsupported": "",
        "guidance": "",
        "summary": "",
    }

    for i, m in enumerate(matches):
        sec_title = m.group(1).upper()
        start_idx = m.end()
        end_idx = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        content = text[start_idx:end_idx].strip()
        if "UNSUPPORTED" in sec_title:
            sections["unsupported"] = content
        elif "GUIDANCE" in sec_title:
            sections["guidance"] = content
        elif "SUMMARY" in sec_title:
            sections["summary"] = content

    return sections

def resolve_hierarchical_pc_code(unit, lo, pc, selected_pcs_dict):
    """
    Resolves truncated PC numbers (e.g. '1' or '2' under LO3)
    to canonical hierarchical codes (e.g. '3.1' or '3.2') when present in selected_pcs.
    """
    key = (unit.upper(), str(lo).replace("LO", "").strip())
    available = selected_pcs_dict.get(key, [])
    if pc in available:
        return pc
    if "." not in pc:
        candidate = f"{lo}.{pc}"
        if candidate in available:
            return candidate
        try:
            idx = int(pc) - 1
            if 0 <= idx < len(available):
                return available[idx]
        except ValueError:
            pass
    return pc

def normalize_pc_mappings(text, selected_pcs=None):
    """
    Standardize inline PC mapping formats to canonical (UnitCode - LO#:PC #.#).
    Handles:
    - Missing 'LO' prefix (e.g. '1:PC 1.2' -> 'LO1:PC 1.2')
    - Spacing in 'LO #' (e.g. 'LO 1:PC 1.2' -> 'LO1:PC 1.2')
    - Missing colon between LO# and PC (e.g. 'LO1 PC 1.2' -> 'LO1:PC 1.2')
    - Spacing around colon (e.g. 'LO1 : PC 1.2' -> 'LO1:PC 1.2')
    - Missing 'PC' prefix (e.g. 'LO1:1.2' -> 'LO1:PC 1.2')
    - Missing space between PC and number (e.g. 'PC1.2' -> 'PC 1.2')
    - Trailing punctuation inside parentheses (e.g. '(Unit - LO1:PC 1.2.)' -> '(Unit - LO1:PC 1.2).')
    - Hierarchical PC resolution when selected_pcs is provided (e.g. 'LO3:PC 1' -> 'LO3:PC 3.1').
    """
    s = str(text or "")
    # Fix trailing punctuation inside closing paren: (Unit - LO1:PC 1.1.) -> (Unit - LO1:PC 1.1).
    s = re.sub(rf"(\({MAPPING_UNIT_CODE_PATTERN}\s*-[^)]*?)[.,;:]+(\))", r"\1\2.", s)
    # Fix missing LO prefix: (Unit - 1:PC 1.1) -> (Unit - LO1:PC 1.1)
    s = re.sub(rf"(\(\s*{MAPPING_UNIT_CODE_PATTERN}\s*-\s*)(\d+\s*:\s*PC\b)", r"\1LO\2", s, flags=re.IGNORECASE)
    # Fix space in LO #: (Unit - LO 1:PC 1.1) -> (Unit - LO1:PC 1.1)
    s = re.sub(rf"(\(\s*{MAPPING_UNIT_CODE_PATTERN}\s*-\s*LO)\s+(\d+)", r"\1\2", s, flags=re.IGNORECASE)
    # Fix missing colon between LO# and PC: (Unit - LO1 PC 1.1) -> (Unit - LO1:PC 1.1)
    s = re.sub(rf"(\(\s*{MAPPING_UNIT_CODE_PATTERN}\s*-\s*LO\d+)\s+(PC\b)", r"\1:\2", s, flags=re.IGNORECASE)
    # Fix spacing around colon: (Unit - LO1 : PC 1.1) -> (Unit - LO1:PC 1.1)
    s = re.sub(rf"(\(\s*{MAPPING_UNIT_CODE_PATTERN}\s*-\s*LO\d+)\s*:\s*(PC\b)", r"\1:\2", s, flags=re.IGNORECASE)
    # Fix missing PC: (Unit - LO1:1.1) -> (Unit - LO1:PC 1.1)
    s = re.sub(rf"(\(\s*{MAPPING_UNIT_CODE_PATTERN}\s*-\s*LO\d+\s*:\s*)(?!PC\b)(\d+(?:\.\d+)?)", r"\1PC \2", s, flags=re.IGNORECASE)
    # Fix space between PC and number: PC1.1 -> PC 1.1
    s = re.sub(rf"\bPC(\d+(?:\.\d+)?)", r"PC \1", s, flags=re.IGNORECASE)

    if selected_pcs:
        pcs_dict = {}
        for item in selected_pcs:
            parts = str(item).split(" - ")
            if len(parts) >= 3:
                u = parts[0].strip().upper()
                lo = parts[1].strip().replace("LO", "").strip()
                pc_code = parts[2].split(":")[0].replace("PC", "").strip()
                pcs_dict.setdefault((u, lo), []).append(pc_code)

        def replace_in_paren(match):
            block_content = match.group(1)
            def sub_replacer(sub_m):
                u_code = sub_m.group(1).strip()
                lo_num = sub_m.group(2).strip()
                pc_num = sub_m.group(3).strip()
                rest = sub_m.group(4) or ""
                resolved = resolve_hierarchical_pc_code(u_code, lo_num, pc_num, pcs_dict)
                return f"{u_code} - LO{lo_num}:PC {resolved}{rest}"
            
            sub_pattern = rf"({MAPPING_UNIT_CODE_PATTERN})\s*-\s*LO\s*(\d+)\s*:\s*PC\s*(\d+(?:\.\d+)?)([^;,)]*)"
            new_content = re.sub(sub_pattern, sub_replacer, block_content, flags=re.IGNORECASE)
            return f"({new_content})"

        paren_pattern = rf"\(\s*({MAPPING_UNIT_CODE_PATTERN}\s*-[^)]*)\)"
        s = re.sub(paren_pattern, replace_in_paren, s, flags=re.IGNORECASE)

    return s

def normalize_inline_mapping_lo_prefix(text, selected_pcs=None):
    """Ensure inline mappings always include the LO prefix and canonical format."""
    return normalize_pc_mappings(text, selected_pcs)

def extract_inline_pc_mappings(text):
    """
    Extract all inline PC mappings from text.
    Returns list of tuples: (unit_code, lo_num, pc_code)
    Supports single or multiple mappings in one parenthetical block.
    """
    results = []
    paren_blocks = re.findall(rf"\(\s*{MAPPING_UNIT_CODE_PATTERN}\s*-[^)]*\)", str(text or ""))
    for block in paren_blocks:
        content = block.strip("()")
        segments = [s.strip() for s in content.split(";") if s.strip()]
        current_unit = ""
        current_lo = ""
        for seg in segments:
            if "-" in seg:
                parts = seg.split("-", 1)
                current_unit = parts[0].strip().upper()
                rest = parts[1].strip()
            else:
                rest = seg
            lo_match = re.search(r"LO\s*(\d+)", rest, flags=re.IGNORECASE)
            if lo_match:
                current_lo = lo_match.group(1)
            pc_matches = re.findall(r"PC\s*(\d+(?:\.\d+)?)", rest, flags=re.IGNORECASE)
            for pc in pc_matches:
                results.append((current_unit, current_lo, pc.strip()))
    return results

def parse_pc_string(pc_str):
    """
    Parse a PC string into (unit_code, lo_num, pc_code, description).
    Supports formats like 'AGR/AEM/L2/004 - 1 - 1.1: Work in line...' or 'AGR/AEM/L2/004 - LO1 - PC 1.1'.
    """
    parts = str(pc_str).split(" - ")
    if len(parts) >= 3:
        unit = parts[0].strip().upper()
        lo = parts[1].strip().replace("LO", "").strip()
        pc_part = parts[2].strip()
        pc_code = pc_part.split(":")[0].replace("PC", "").strip()
        desc = pc_part.split(":", 1)[1].strip() if ":" in pc_part else ""
        return unit, lo, pc_code, desc
    return "", "", "", ""

def categorize_selected_pcs(selected_pcs, narrative_text):
    """
    Categorizes selected_pcs into (supported_pcs, unsupported_pcs)
    based on which PCs are mapped inline in narrative_text.
    Automatically resolves truncated codes (e.g. LO3:PC 1 -> LO3:PC 3.1).
    """
    normalized_narrative = normalize_pc_mappings(narrative_text, selected_pcs)
    mappings = extract_inline_pc_mappings(normalized_narrative)
    mapped_keys = set()
    for u, lo, pc in mappings:
        mapped_keys.add((u, lo, pc))
        u_num = get_unit_number(u)
        mapped_keys.add((u_num, lo, pc))

    supported = []
    unsupported = []
    for pc_str in (selected_pcs or []):
        u, lo, pc, _ = parse_pc_string(pc_str)
        if not u:
            unsupported.append(pc_str)
            continue
        u_num = get_unit_number(u)
        if (u, lo, pc) in mapped_keys or (u_num, lo, pc) in mapped_keys:
            supported.append(pc_str)
        else:
            unsupported.append(pc_str)

    return supported, unsupported

def _code_to_tuple(code):
    """Parse a canonical PC code like 'ICT/FED/006/L3 - LO1:PC 1.1' into (unit, lo, pc)."""
    m = re.search(r"(.+?)\s*-\s*LO\s*(\d+)\s*:\s*PC\s*([\d.]+)", str(code), flags=re.IGNORECASE)
    if m:
        return m.group(1).strip().upper(), m.group(2).strip(), m.group(3).strip()
    return "", "", ""

def parse_evidence_mapping(response_text, selected_pcs):
    """Parse the pass-1 classification response into (supported_pcs, unsupported_pcs).

    Falls back to treating all selected PCs as supported when parsing fails or
    yields nothing useful, so the narrative never under-maps.
    """
    import json
    supported_codes = set()
    raw = str(response_text or "")
    match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
            for code in data.get("supported", []):
                u, lo, pc = _code_to_tuple(str(code))
                if u:
                    supported_codes.add((u, lo, pc))
                    supported_codes.add((get_unit_number(u), lo, pc))
        except (json.JSONDecodeError, AttributeError, ValueError):
            pass

    supported_pcs = []
    unsupported_pcs = []
    for pc in (selected_pcs or []):
        u, lo, pc_code, _ = parse_pc_string(pc)
        if not u:
            unsupported_pcs.append(pc)
            continue
        u_num = get_unit_number(u)
        if (u, lo, pc_code) in supported_codes or (u_num, lo, pc_code) in supported_codes:
            supported_pcs.append(pc)
        else:
            unsupported_pcs.append(pc)

    if not supported_pcs:
        # Parsing failed or yielded nothing useful; avoid under-mapping.
        return list(selected_pcs or []), []

    return supported_pcs, unsupported_pcs

def format_pc_summary(pc_list):
    """
    Formats a list of PC strings into a clean summary grouped by unit and LO,
    WITHOUT labeling them as 'achieved'.
    """
    u_dict = {}
    for item in pc_list:
        u, lo, pc, _ = parse_pc_string(item)
        if u and lo and pc:
            u_dict.setdefault(u, {}).setdefault(lo, []).append(f"PC {pc}")
        else:
            parts = item.split(' - ')
            if len(parts) >= 3:
                u_code = parts[0].strip()
                lo_num = parts[1].strip().replace("LO", "").strip()
                pc_code = parts[2].split(':')[0].replace("PC", "").strip()
                u_dict.setdefault(u_code, {}).setdefault(lo_num, []).append(f"PC {pc_code}")
    lines = []
    for u, lo_map in u_dict.items():
        lo_parts = [f"LO {lo}:{', '.join(pcs)}" for lo, pcs in lo_map.items()]
        lines.append(f"Unit {u} - {'; '.join(lo_parts)}")
    return "\n".join(lines)

def parse_report_chunks(text):
    """
    Parses the full text and yields chunks of (narrative, unit, mapping, is_last_in_paragraph).
    """
    raw_lines = [line.strip() for line in text.splitlines() if line.strip()]
    merged_lines = []
    for line in raw_lines:
        if re.match(rf'^\({MAPPING_UNIT_CODE_PATTERN}\s*-\s*(?:LO)?\s*\d+', line, flags=re.IGNORECASE) and merged_lines:
            merged_lines[-1] = f"{merged_lines[-1]} {line}"
        else:
            merged_lines.append(line)
            
    chunks = []
    
    for line in merged_lines:
        parts = re.split(rf'(\({MAPPING_UNIT_CODE_PATTERN}\s*-\s*(?:LO)?\s*\d+[^)]*\))', line, flags=re.IGNORECASE)
        
        line_chunks = []
        narrative_acc = ""
        i = 0
        while i < len(parts):
            part = parts[i].strip()
            if not part:
                i += 1
                continue
                
            if re.match(rf'^\({MAPPING_UNIT_CODE_PATTERN}\s*-\s*(?:LO)?\s*\d+[^)]*\)$', part, flags=re.IGNORECASE):
                mapping_str = part[1:-1]
                u_num, mapping = _parse_single_mapping(mapping_str)
                # Clean up any trailing punctuation on the narrative
                cleaned_narrative = re.sub(r'\s*[.,;:]+$', '', narrative_acc.strip()).strip()

                # If the mapping is followed by punctuation, that punctuation
                # belongs to the sentence BEFORE the mapping, so move it back
                # onto the end of the previous narrative row.
                if i + 1 < len(parts):
                    next_part = parts[i + 1].strip()
                    lead_punct_match = re.match(r'^([.,;:]+)\s*(.*)$', next_part, flags=re.DOTALL)
                    if lead_punct_match:
                        cleaned_narrative = (cleaned_narrative + lead_punct_match.group(1)).strip()
                        narrative_acc = lead_punct_match.group(2)
                        i += 1
                    else:
                        narrative_acc = ""
                else:
                    narrative_acc = ""

                line_chunks.append({
                    'narrative': cleaned_narrative,
                    'unit': u_num,
                    'mapping': mapping
                })
            else:
                narrative_acc += (" " if narrative_acc else "") + part
            i += 1
                
        if narrative_acc.strip():
            cleaned_narrative = re.sub(r'\s*[.,;:]+$', '', narrative_acc.strip()).strip()
            if cleaned_narrative:
                line_chunks.append({
                    'narrative': cleaned_narrative,
                    'unit': "",
                    'mapping': ""
                })
            
        for idx, lc in enumerate(line_chunks):
            lc['is_last_in_paragraph'] = (idx == len(line_chunks) - 1)
            chunks.append(lc)
            
    return chunks

def _create_official_nsq_template(doc, candidate_name, date, report_text, units_summary, criteria_summary, evidence_type="observation"):
    """
    Internal helper to generate the official CPN-ARF-02 Performance Evidence Record Form.
    """
    # Global Style Adjustments
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Times New Roman'
    font.size = Pt(12)

    # Set Page Margins to 0.75"
    section = doc.sections[0]
    section.top_margin = Inches(0.75)
    section.bottom_margin = Inches(0.75)
    section.left_margin = Inches(0.75)
    section.right_margin = Inches(0.75)

    # --- ADD PAGE NUMBERS (Footer) ---
    footer = section.footer
    footer_p = footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer_run = footer_p.add_run("Page ")
    add_page_number(footer_run)

    # --- HEADER SECTION (Table 1) ---
    header_table = doc.add_table(rows=1, cols=1)
    header_table.width = Inches(7.0)
    rowhead = header_table.rows[0]
    rowhead.height = Inches(0.6) # 1. Make header row taller
    header_table.style = 'Table Grid'
    
    header_cell = header_table.cell(0, 0)
    header_cell.text = "Ref:ARF02A      NATIONAL SKILLS QUALIFICATION"
    header_cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    
    # Apply font size and bold to the text in the cell
    for paragraph in header_cell.paragraphs:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in paragraph.runs:
            run.font.size = Pt(14)
            run.bold = True

    # --- UNDERLINED TITLE ---
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("\nASSESSORS AND CANDIDATES PERFORMANCE EVIDENCE RECORD FORM")
    run.bold = True
    run.underline = True
    run.size = Pt(12)

    # --- USER METADATA (Table 2) ---
    meta_table = doc.add_table(rows=1, cols=2)
    meta_table.style = 'Table Grid'
    meta_table.width = Inches(7.0)
    rowmeta = meta_table.rows[0]
    rowmeta.height = Inches(0.4) # 2. Make metadata row taller
    
    cell_candidate = meta_table.cell(0, 0)
    cell_candidate.text = f"Candidate Name: {candidate_name}"
    cell_candidate.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    cell_units = meta_table.cell(0, 1)
    cell_units.text = f"Units: {units_summary}"
    cell_units.vertical_alignment = WD_ALIGN_VERTICAL.CENTER


    # --- INSTRUCTION BLOCK ---
    instr = doc.add_paragraph("\nThis form can be used for Assessor’s observation of practical workplace activities or Candidates statement of practical activities. NB: Assessor may wish to ask a candidate some questions relating to the activity and record the question and the answer in this form also.")
    instr.italic = True
    instr.paragraph_format.space_after = Pt(10)

    # Clean report text: Strip any unsupported criteria, criteria guidance, or summary block
    clean_report = split_report_sections(report_text)["narrative"]

    # Parse the clean report into chunks (sentence + mapping pairs)
    chunks = parse_report_chunks(clean_report)

    # --- MAIN ACTIVITY GRID (Table 3) ---
    # We create a table with 3 header rows + one row for every chunk
    num_data_rows = max(1, len(chunks))
    main_table = doc.add_table(rows=3 + num_data_rows, cols=5)
    main_table.style = 'Table Grid'
    main_table.autofit = False
    main_table.width = Inches(7.0)

    # Force fixed table layout at XML level to ensure widths are strictly respected
    tbl = main_table._tbl
    tblPr = tbl.tblPr
    if tblPr is None:
        tblPr = OxmlElement('w:tblPr')
        tbl.insert(0, tblPr)
    tblLayout = tblPr.find(qn('w:tblLayout'))
    if tblLayout is None:
        tblLayout = OxmlElement('w:tblLayout')
        tblPr.append(tblLayout)
    tblLayout.set(qn('w:type'), 'fixed')

    # Set column widths (Unit: 0.58, LO: 1.50, Sub-columns: 1.64 each)
    # Total width sums to exactly 7.0" to fit perfectly within 0.75" margins
    col_widths = [0.58, 1.50, 1.64, 1.64, 1.64]
    for i, width in enumerate(col_widths):
        main_table.columns[i].width = Inches(width)
        for cell in main_table.columns[i].cells:
            cell.width = Inches(width)

    # Header Row 1: Merging for "Tick which evidence method"
    main_table.cell(0, 0).text = "Unit"
    main_table.cell(0, 1).text = "LO/Assessment criteria"
    tick_header = main_table.cell(0, 2).merge(main_table.cell(0, 4))
    tick_header.text = "Tick which evidence method"
    tick_header.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Header Row 2 & 3: Merging Unit and LO vertically across header rows
    main_table.cell(0, 0).merge(main_table.cell(2, 0))
    main_table.cell(0, 1).merge(main_table.cell(2, 1))

    # Evidence Checkboxes
    check_obs = "☑" if evidence_type == "observation" else "☐"
    check_wit = "☑" if evidence_type == "witness" else "☐"
    check_per = "☑" if evidence_type == "personal" else "☐"
    
    main_table.cell(1, 2).text = f"{check_obs} Observation"
    main_table.cell(1, 3).text = f"{check_wit} Witness statement"
    main_table.cell(1, 4).text = f"{check_per} Personal statement"

    # Record Label
    record_label = main_table.cell(2, 2).merge(main_table.cell(2, 4))
    record_label.text = "Record of observed activity and performance."
    record_label.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    # --- STYLE HEADER ROWS (Bold + Shading) ---
    for row_idx in range(3):
        for cell in main_table.rows[row_idx].cells:
            set_cell_background(cell, 'EFEFEF') # Light gray shading
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.bold = True

    # --- DATA ROWS ---
    if not chunks:
        row = main_table.rows[3]
        row.cells[0].text = units_summary
        row.cells[1].text = criteria_summary
        row.cells[2].merge(row.cells[4]).text = clean_report
    else:
        for i, chunk in enumerate(chunks):
            row = main_table.rows[3 + i]
            
            row.cells[0].text = chunk['unit']
            row.cells[1].text = chunk['mapping']
            
            # 6. Dynamic Font Sizing for long LOs
            if len(chunk['mapping']) > 25:
                for p in row.cells[1].paragraphs:
                    for run in p.runs:
                        run.font.size = Pt(10)
            
            # Merge the narrative cells and insert text
            content_cell = row.cells[2].merge(row.cells[4])
            content_cell.text = chunk['narrative']

            # Add space after each entry. 
            # If it's the last chunk of a paragraph, use 12pt space. Otherwise 6pt for connected sentences.
            space = Pt(12) if chunk['is_last_in_paragraph'] else Pt(6)
            row.cells[0].paragraphs[0].paragraph_format.space_after = space
            row.cells[1].paragraphs[0].paragraph_format.space_after = space
            content_cell.paragraphs[0].paragraph_format.space_after = space

            # Adjust borders to make multiple rows look like one continuous box
            # We remove the internal horizontal lines between chunks
            if len(chunks) > 1:
                # If not the last chunk, remove bottom border
                if i < len(chunks) - 1:
                    for cell in row.cells:
                        set_cell_border(cell, bottom={"val": "nil"})
                # If not the first chunk, remove top border
                if i > 0:
                    for cell in row.cells:
                        set_cell_border(cell, top={"val": "nil"})

    # Apply top vertical alignment to all data rows
    for row in main_table.rows[3:]:
        for cell in row.cells:
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP

    # --- DECLARATION ---
    doc.add_paragraph("\nI confirm that the evidence listed above is true record of the performed activities observed during this assessment.")

    # --- SIGNATURES GRID (Table 4) ---
    sig_table = doc.add_table(rows=4, cols=2)
    sig_table.style = 'Table Grid'
    
    sigs = [
        "Work base Assessor / witness Signature:",
        "Candidate's Signature:",
        "Assessor's Signature:",
        "Internal Verifier's Signature:"
    ]
    
    for i, label in enumerate(sigs):
        row = sig_table.rows[i]
        row.height = Inches(0.6) # 3. Make signature rows taller
        
        # Add labels and vertical alignment
        cell_left = sig_table.cell(i, 0)
        cell_right = sig_table.cell(i, 1)
        
        cell_left.text = f"{label} __________________"
        cell_right.text = f"Date: {date}"
        
        cell_left.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        cell_right.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

def export_to_word(name, date, report_text, assessor_name, timeline="N/A", atmosphere="N/A", selected_pcs=None):
    """
    Generates a standardized NSQ Word report.
    """
    doc = Document()
    
    clean_report = split_report_sections(report_text)["narrative"]
    chunks = parse_report_chunks(clean_report)

    units_list = []
    criteria_list = []

    if selected_pcs and isinstance(selected_pcs, list):
        for pc_str in selected_pcs:
            parts = pc_str.split(' - ')
            if len(parts) >= 3:
                units_list.append(parts[0].strip())
                criteria_list.append(f"LO{parts[1]}:{parts[2].split(':')[0]}")
    elif isinstance(selected_pcs, str) and selected_pcs:
        units_list = [u.strip() for u in selected_pcs.split(',') if u.strip()]

    # If chunks are present, prefer chunk-derived unit numbers so the header
    # precisely reflects the evidenced activities in the document table.
    if chunks:
        chunk_units = [c['unit'] for c in chunks if c.get('unit')]
        if chunk_units:
            units_summary = ", ".join(dict.fromkeys(chunk_units))
        else:
            units_summary = ", ".join(dict.fromkeys([get_unit_number(u) for u in units_list]))
    else:
        units_summary = ", ".join(dict.fromkeys([get_unit_number(u) for u in units_list]))

    criteria_summary = "; ".join(criteria_list)

    _create_official_nsq_template(
        doc=doc,
        candidate_name=name,
        date=date,
        report_text=clean_report,
        units_summary=units_summary,
        criteria_summary=criteria_summary,
        evidence_type="observation"
    )
    
    bio = BytesIO()
    doc.save(bio)
    return bio.getvalue()

def export_witness_to_word(witness_name, witness_role, candidate_name, date, statement_text, selected_pcs=None):
    """
    Generates a standardized NSQ Witness Statement Word document.
    """
    doc = Document()
    
    units_list = []
    criteria_list = []

    if selected_pcs and isinstance(selected_pcs, list):
        for pc_str in selected_pcs:
            parts = pc_str.split(' - ')
            if len(parts) >= 3:
                units_list.append(parts[0].strip())
                criteria_list.append(f"LO{parts[1]}:{parts[2].split(':')[0]}")
    else:
        if isinstance(selected_pcs, str) and selected_pcs:
            units_list = [u.strip() for u in selected_pcs.split(',') if u.strip()]
        criteria_list = ["Refer to narrative"]

    units_summary = ", ".join(dict.fromkeys([get_unit_number(u) for u in units_list]))
    criteria_summary = "; ".join(criteria_list)

    _create_official_nsq_template(
        doc=doc,
        candidate_name=candidate_name,
        date=date,
        report_text=statement_text,
        units_summary=units_summary,
        criteria_summary=criteria_summary,
        evidence_type="witness"
    )

    bio = BytesIO()
    doc.save(bio)
    return bio.getvalue()

def export_personal_statement_to_word(name, date, statement_text, selected_pcs=None):
    """
    Generates a standardized NSQ Personal Statement Word document.
    """
    doc = Document()
    
    units_list = []
    criteria_list = []

    if selected_pcs and isinstance(selected_pcs, list):
        for pc_str in selected_pcs:
            parts = pc_str.split(' - ')
            if len(parts) >= 3:
                units_list.append(parts[0].strip())
                criteria_list.append(f"LO{parts[1]}:{parts[2].split(':')[0]}")
    else:
        if isinstance(selected_pcs, str) and selected_pcs:
            units_list = [u.strip() for u in selected_pcs.split(',') if u.strip()]
        criteria_list = ["Refer to narrative"]

    units_summary = ", ".join(dict.fromkeys([get_unit_number(u) for u in units_list]))
    criteria_summary = "; ".join(criteria_list)

    _create_official_nsq_template(
        doc=doc,
        candidate_name=name,
        date=date,
        report_text=statement_text,
        units_summary=units_summary,
        criteria_summary=criteria_summary,
        evidence_type="personal"
    )

    bio = BytesIO()
    doc.save(bio)
    return bio.getvalue()


def _add_workbook_header(doc, trade_name, level, student_name):
    """Add the shared workbook metadata and cover page."""
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run("NATIONAL SKILLS QUALIFICATION\n").bold = True
    title.add_run("NOS ASSESSMENT WORKBOOK").bold = True
    doc.add_paragraph()
    for label, value in (("Trade Name", trade_name), ("Level", level), ("Student Name", student_name or "____________________________")):
        paragraph = doc.add_paragraph()
        paragraph.add_run(f"{label}: ").bold = True
        paragraph.add_run(str(value))


def _add_answer_lines(doc, count=8):
    doc.add_paragraph("Answer:").runs[0].bold = True
    for _ in range(count):
        doc.add_paragraph("________________________________________________________________________")


def export_student_workbook_to_word(trade_name, level, student_name, assessment_items):
    """Generate a question-only workbook with fixed answer space."""
    doc = Document()
    _add_workbook_header(doc, trade_name, level, student_name)
    doc.add_page_break()
    current_unit = None
    current_lo = None
    question_number = 0
    for item in assessment_items:
        if item["unit_code"] != current_unit:
            if current_unit is not None:
                doc.add_page_break()
            current_unit = item["unit_code"]
            current_lo = None
            doc.add_heading(f"Unit {item['unit_code']}: {item['unit_title']}", level=1)
        lo_key = (item["lo_num"], item["lo_description"])
        if lo_key != current_lo:
            current_lo = lo_key
            doc.add_heading(f"Learning Outcome {item['lo_num']}: {item['lo_description']}", level=2)
        question_number += 1
        doc.add_paragraph(f"Question {question_number} - PC: {item['pc_code']} ({item['question_type']})").runs[0].bold = True
        doc.add_paragraph(item["question"])
        _add_answer_lines(doc)
    bio = BytesIO()
    doc.save(bio)
    return bio.getvalue()


def export_instructor_guide_to_word(trade_name, level, student_name, assessment_items):
    """Generate an instructor guide from the same canonical item list."""
    doc = Document()
    _add_workbook_header(doc, trade_name, level, student_name)
    doc.add_paragraph("INSTRUCTOR GUIDE").runs[0].bold = True
    doc.add_page_break()
    current_unit = None
    current_lo = None
    total_marks = 0
    question_number = 0
    for item in assessment_items:
        if item["unit_code"] != current_unit:
            if current_unit is not None:
                doc.add_page_break()
            current_unit = item["unit_code"]
            current_lo = None
            doc.add_heading(f"Unit {item['unit_code']}: {item['unit_title']}", level=1)
        lo_key = (item["lo_num"], item["lo_description"])
        if lo_key != current_lo:
            current_lo = lo_key
            doc.add_heading(f"Learning Outcome {item['lo_num']}: {item['lo_description']}", level=2)
        question_number += 1
        total_marks += item["weight"]
        doc.add_paragraph(f"Question {question_number} - PC: {item['pc_code']} ({item['question_type']})").runs[0].bold = True
        doc.add_paragraph(item["question"])
        doc.add_paragraph("Ideal Answer:").runs[0].bold = True
        for answer in item["ideal_answer"]:
            doc.add_paragraph(answer, style="List Bullet")
        doc.add_paragraph("Marking Scheme:").runs[0].bold = True
        for mark in item["marking_scheme"]:
            doc.add_paragraph(mark, style="List Bullet")
    doc.add_paragraph(f"Total Marks: {total_marks}").runs[0].bold = True
    doc.add_paragraph("Assessor Score: ______ / ______")
    doc.add_paragraph("Assessor Comments:")
    for _ in range(5):
        doc.add_paragraph("________________________________________________________________________")
    bio = BytesIO()
    doc.save(bio)
    return bio.getvalue()

def create_zip_from_reports(reports, table_type):
    """
    Takes a list of fetched report dictionaries (with full text) and the table_type.
    Returns a ZIP file containing the Word documents as bytes.
    """
    bio = BytesIO()
    with zipfile.ZipFile(bio, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for r in reports:
            raw_date = r.get('assessment_date') or r.get('created_at', 'N/A')
            display_date = raw_date.split('T')[0] if 'T' in str(raw_date) else raw_date
            
            assessor_name = (r.get('user_profiles') or {}).get('full_name', 'Unknown Assessor')
            student_name = r.get('student_name') or r.get('candidate_name', 'Student')
            unit_codes = r.get('unit_codes', 'N/A')
            text_content = r.get('text_content', '')
            
            if table_type == "Assessment Reports":
                doc_bytes = export_to_word(
                    name=student_name, 
                    date=display_date, 
                    report_text=text_content, 
                    assessor_name=assessor_name,
                    selected_pcs=unit_codes
                )
            elif table_type == "Personal Statements":
                doc_bytes = export_personal_statement_to_word(
                    name=student_name,
                    date=display_date,
                    statement_text=text_content,
                    selected_pcs=unit_codes
                )
            elif table_type == "Witness Statements":
                witness_name = r.get('witness_name', 'Witness')
                witness_role = r.get('witness_role', 'Supervisor')
                doc_bytes = export_witness_to_word(
                    witness_name=witness_name,
                    witness_role=witness_role,
                    candidate_name=student_name,
                    date=display_date,
                    statement_text=text_content,
                    selected_pcs=unit_codes
                )
            else:
                continue
                
            safe_name = re.sub(r'[^A-Za-z0-9_\-\.]', '_', student_name)
            report_id = r.get('id', '')
            filename = f"NSQ_{safe_name}_{report_id}.docx"
            zipf.writestr(filename, doc_bytes)
            
    return bio.getvalue()


def export_oral_qa_to_word(candidate_name, assessor_name, date_str, knowledge_pcs, units_str="", counter_signing_assessor=""):
    """
    Generates a Word (.docx) document modeled on Ref: ARF04A Oral Question and Answer Form.
    Each question row includes the specific [Unit, LO, PC Number] prefix.
    """
    doc = Document()

    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)

    # Title & Reference Header
    ref_p = doc.add_paragraph()
    ref_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run_ref = ref_p.add_run("Ref: ARF04A")
    run_ref.font.name = "Calibri"
    run_ref.font.size = Pt(9)
    run_ref.font.bold = True

    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_title = title_p.add_run("Oral Question and Answer Form")
    run_title.font.name = "Calibri"
    run_title.font.size = Pt(16)
    run_title.font.bold = True

    # Candidate / Assessor Info Table
    info_table = doc.add_table(rows=4, cols=2)
    _set_fixed_col_widths(info_table, [2.5, 4.5])

    # Units checked should only list units that have oral (knowledge) PCs, as a
    # compact "Unit N" label — not every unit assessed.
    units_checked = units_str or ""
    if knowledge_pcs:
        unit_labels = []
        for pc in knowledge_pcs:
            u_code = str(pc).split(" - ")[0].strip()
            lbl = _short_unit_label(u_code)
            if lbl not in unit_labels:
                unit_labels.append(lbl)
        units_checked = ", ".join(unit_labels)

    info_rows = [
        ("Candidate's Name", candidate_name or ""),
        ("Trainee Assessor's Name", assessor_name or ""),
        ("Counter Signing Assessor", counter_signing_assessor or ""),
        ("Units and Elements counter checked", units_checked),
    ]

    for i, (label, val) in enumerate(info_rows):
        c0 = info_table.cell(i, 0)
        c1 = info_table.cell(i, 1)

        p0 = c0.paragraphs[0]
        r0 = p0.add_run(label)
        r0.font.name = "Calibri"
        r0.font.size = Pt(10)
        r0.font.bold = True

        p1 = c1.paragraphs[0]
        r1 = p1.add_run(val)
        r1.font.name = "Calibri"
        r1.font.size = Pt(10)

        set_cell_border(c0, top={"val": "single", "sz": "4", "color": "BFBFBF"},
                            bottom={"val": "single", "sz": "4", "color": "BFBFBF"},
                            left={"val": "single", "sz": "4", "color": "BFBFBF"},
                            right={"val": "single", "sz": "4", "color": "BFBFBF"})
        set_cell_border(c1, top={"val": "single", "sz": "4", "color": "BFBFBF"},
                            bottom={"val": "single", "sz": "4", "color": "BFBFBF"},
                            left={"val": "single", "sz": "4", "color": "BFBFBF"},
                            right={"val": "single", "sz": "4", "color": "BFBFBF"})
        set_cell_background(c0, "F2F2F2")

    doc.add_paragraph()  # Spacing

    # Questions & Answers Table
    qa_table = doc.add_table(rows=1, cols=2)
    qa_widths = [2.7, 4.3]

    # Table Header
    hdr_cells = qa_table.rows[0].cells
    hdr_titles = ["Questions", "Answer"]
    for idx, title in enumerate(hdr_titles):
        p = hdr_cells[idx].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(title)
        r.font.name = "Calibri"
        r.font.size = Pt(11)
        r.font.bold = True
        set_cell_border(hdr_cells[idx], top={"val": "single", "sz": "6", "color": "1F4E79"},
                                        bottom={"val": "single", "sz": "6", "color": "1F4E79"},
                                        left={"val": "single", "sz": "6", "color": "1F4E79"},
                                        right={"val": "single", "sz": "6", "color": "1F4E79"})

    # Populate question rows for knowledge PCs
    pcs_to_render = knowledge_pcs or []
    render_items = pcs_to_render if pcs_to_render else [""]

    for pc_item in render_items:
        row = qa_table.add_row()
        for idx, width in enumerate(qa_widths):
            row.cells[idx].width = Inches(width)
            set_cell_border(row.cells[idx],
                            top={"val": "single", "sz": "4", "color": "BFBFBF"},
                            bottom={"val": "single", "sz": "4", "color": "BFBFBF"},
                            left={"val": "single", "sz": "4", "color": "BFBFBF"},
                            right={"val": "single", "sz": "4", "color": "BFBFBF"})

        q_cell = row.cells[0]
        q_p = q_cell.paragraphs[0]

        if pc_item:
            parts = str(pc_item).split(" - ")
            if len(parts) >= 3:
                u_code = parts[0].strip()
                lo_num = parts[1].strip().replace("LO", "").strip()
                pc_part = parts[2].strip()
                pc_code = pc_part.split(":")[0].replace("PC", "").strip()
                desc = pc_part.split(":", 1)[1].strip() if ":" in pc_part else pc_part
                prefix_label = f"[{_short_unit_label(u_code)} - LO{lo_num}:PC {pc_code}]"
            else:
                prefix_label = f"[{pc_item}]"
                desc = ""

            r_pref = q_p.add_run(f"{prefix_label}\n")
            r_pref.font.name = "Calibri"
            r_pref.font.size = Pt(10)
            r_pref.font.bold = True

            question_text = desc or "Describe the process and technical requirements."
            r_desc = q_p.add_run(question_text)
            r_desc.font.name = "Calibri"
            r_desc.font.size = Pt(9.5)
        else:
            r_blank = q_p.add_run("Describe and explain:")
            r_blank.font.name = "Calibri"
            r_blank.font.size = Pt(9.5)

        # Empty paragraph in Answer column with space for learner response
        ans_cell = row.cells[1]
        ans_p = ans_cell.paragraphs[0]
        ans_p.add_run("\n\n\n\n")

    # Apply fixed column widths now that all rows exist.
    _set_fixed_col_widths(qa_table, qa_widths)

    # Important Note Callout
    doc.add_paragraph()
    note_p = doc.add_paragraph()
    r_note_lbl = note_p.add_run("Note:\n")
    r_note_lbl.font.name = "Calibri"
    r_note_lbl.font.size = Pt(9.5)
    r_note_lbl.font.bold = True
    r_note_txt = note_p.add_run("Please avoid using close or leading questions i.e. questions that will generate Yes and No answer.")
    r_note_txt.font.name = "Calibri"
    r_note_txt.font.size = Pt(9)
    r_note_txt.font.italic = True

    # Sign-off Table
    doc.add_paragraph()
    sign_table = doc.add_table(rows=3, cols=2)
    sign_table.autofit = False
    for row in sign_table.rows:
        row.cells[0].width = Inches(4.5)
        row.cells[1].width = Inches(2.5)

    sign_rows = [
        "Learner's Signature: _______________________",
        "Assessor's Signature: ______________________",
        "IQAM's Signature: _________________________",
    ]

    for idx, label in enumerate(sign_rows):
        c0 = sign_table.cell(idx, 0)
        c1 = sign_table.cell(idx, 1)

        p0 = c0.paragraphs[0]
        r0 = p0.add_run(label)
        r0.font.name = "Calibri"
        r0.font.size = Pt(9.5)

        p1 = c1.paragraphs[0]
        r1 = p1.add_run(f"Date: {date_str or '________________'}")
        r1.font.name = "Calibri"
        r1.font.size = Pt(9.5)

        set_cell_border(c0, top={"val": "nil"}, bottom={"val": "nil"}, left={"val": "nil"}, right={"val": "nil"})
        set_cell_border(c1, top={"val": "nil"}, bottom={"val": "nil"}, left={"val": "nil"}, right={"val": "nil"})

    bio = BytesIO()
    doc.save(bio)
    return bio.getvalue()
