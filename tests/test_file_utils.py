# Tests report parsing, normalization, section splitting, and Word export in file_utils.
from io import BytesIO
import unittest
from docx import Document

from file_utils import (
    get_unit_number,
    parse_report_chunks,
    normalize_pc_mappings,
    extract_inline_pc_mappings,
    categorize_selected_pcs,
    parse_evidence_mapping,
    format_pc_summary,
    split_report_sections,
    export_to_word,
)


class FileUtilsParsingTest(unittest.TestCase):
    def test_get_unit_number_supports_fish_farming_codes(self):
        self.assertEqual(get_unit_number("AqCS/FFA/007/L3"), "7")
        self.assertEqual(get_unit_number("AqCS/FFA/010/L2"), "10")

    def test_parse_report_chunks_supports_mixed_case_unit_codes(self):
        text = (
            "The candidate prepared the pond and measured water quality. "
            "(AqCS/FFA/007/L3 - LO 1:PC 1.1: Prepare pond conditions)"
            "\n"
            "The candidate stocked the fingerlings and recorded the feed plan. "
            "(AqCS/FFA/007/L3 - LO 1:PC 1.2: Stock fingerlings safely)"
        )

        chunks = parse_report_chunks(text)

        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0]["unit"], "7")
        self.assertEqual(chunks[0]["mapping"], "LO 1:PC 1.1: Prepare pond conditions")
        self.assertEqual(chunks[1]["unit"], "7")
        self.assertEqual(chunks[1]["mapping"], "LO 1:PC 1.2: Stock fingerlings safely")

    def test_normalize_pc_mappings_various_formats(self):
        cases = [
            ("(ICT/SMC/004/L2 - 1:PC 1.2)", "(ICT/SMC/004/L2 - LO1:PC 1.2)"),
            ("(ICT/SMC/004/L2 - LO 1:PC 1.2)", "(ICT/SMC/004/L2 - LO1:PC 1.2)"),
            ("(ICT/SMC/004/L2 - LO1 : PC 1.2)", "(ICT/SMC/004/L2 - LO1:PC 1.2)"),
            ("(ICT/SMC/004/L2 - LO1 PC 1.2)", "(ICT/SMC/004/L2 - LO1:PC 1.2)"),
            ("(ICT/SMC/004/L2 - LO1:1.2)", "(ICT/SMC/004/L2 - LO1:PC 1.2)"),
            ("(ICT/SMC/004/L2 - LO1:PC1.2)", "(ICT/SMC/004/L2 - LO1:PC 1.2)"),
            ("(ICT/SMC/004/L2 - LO1:PC 1.2.)", "(ICT/SMC/004/L2 - LO1:PC 1.2)."),
        ]
        for raw, expected in cases:
            self.assertEqual(normalize_pc_mappings(raw), expected)

    def test_extract_inline_pc_mappings(self):
        text = (
            "Candidate tightened screws (AGR/AEM/L2/004 - LO1:PC 1.1). "
            "Then tested hydraulic pressure (AGR/AEM/L2/004 - LO1:PC 1.2; LO1:PC 1.3)."
        )
        mappings = extract_inline_pc_mappings(text)
        self.assertEqual(len(mappings), 3)
        self.assertIn(("AGR/AEM/L2/004", "1", "1.1"), mappings)
        self.assertIn(("AGR/AEM/L2/004", "1", "1.2"), mappings)
        self.assertIn(("AGR/AEM/L2/004", "1", "1.3"), mappings)

    def test_categorize_selected_pcs(self):
        selected_pcs = [
            "AGR/AEM/L2/004 - 1 - 1.1: Work in line with organizational standard.",
            "AGR/AEM/L2/004 - 1 - 1.2: Follow safety rules.",
            "AGR/AEM/L2/005 - 2 - 2.1: Check oil levels.",
        ]
        narrative = "The candidate put on PPE and checked the circuit breaker before starting the tractor (AGR/AEM/L2/004 - LO1:PC 1.2)."

        supported, unsupported = categorize_selected_pcs(selected_pcs, narrative)
        self.assertEqual(supported, ["AGR/AEM/L2/004 - 1 - 1.2: Follow safety rules."])
        self.assertEqual(
            unsupported,
            [
                "AGR/AEM/L2/004 - 1 - 1.1: Work in line with organizational standard.",
                "AGR/AEM/L2/005 - 2 - 2.1: Check oil levels.",
            ],
        )

    def test_format_pc_summary_does_not_label_as_achieved(self):
        pcs = [
            "AGR/AEM/L2/004 - 1 - 1.2: Follow safety rules.",
            "AGR/AEM/L2/004 - 1 - 1.3: Safe storage.",
        ]
        summary = format_pc_summary(pcs)
        self.assertIn("Unit AGR/AEM/L2/004 - LO 1:PC 1.2, PC 1.3", summary)
        self.assertNotIn("achieved", summary.lower())

    def test_split_report_sections(self):
        full_text = (
            "Narrative paragraph 1 (ICT/SMC/004/L2 - LO1:PC 1.2).\n"
            "\n----- UNSUPPORTED SELECTED CRITERIA -----\n"
            "- ICT/SMC/004/L2 - LO1:PC 1.1\n"
            "\n----- SUMMARY OF PERFORMANCE CRITERIA -----\n"
            "Supported Criteria:\nUnit ICT/SMC/004/L2 - LO 1:PC 1.2\n"
        )
        sections = split_report_sections(full_text)
        self.assertEqual(sections["narrative"], "Narrative paragraph 1 (ICT/SMC/004/L2 - LO1:PC 1.2).")
        self.assertIn("ICT/SMC/004/L2 - LO1:PC 1.1", sections["unsupported"])
        self.assertIn("Supported Criteria:", sections["summary"])

    def test_export_to_word_excludes_unsupported_and_summary_sections(self):
        report_text = (
            "Ada began the workshop session at 9:00AM in the quiet bay. "
            "She gripped the torque wrench firmly and secured the bolts on the housing "
            "(ICT/SMC/004/L2 - LO1:PC 1.2). The session completed at 12:00PM.\n\n"
            "----- UNSUPPORTED SELECTED CRITERIA -----\n"
            "The following selected criteria were not supported by documented evidence in this session:\n"
            "- ICT/SMC/004/L2 - LO1:PC 1.1\n\n"
            "----- SUMMARY OF PERFORMANCE CRITERIA -----\n"
            "Supported Criteria:\nUnit ICT/SMC/004/L2 - LO 1:PC 1.2\n\n"
            "Unsupported Criteria (Not Evidenced in Session):\nUnit ICT/SMC/004/L2 - LO 1:PC 1.1\n"
        )
        doc_bytes = export_to_word(
            name="Ada Lovelace",
            date="November 10, 2026",
            report_text=report_text,
            assessor_name="Assessor Jibril",
            selected_pcs=["ICT/SMC/004/L2 - 1 - 1.2: Bolt housing"],
        )
        doc = Document(BytesIO(doc_bytes))
        main_table = doc.tables[2]  # Performance evidence table
        all_grid_text = " ".join([cell.text for row in main_table.rows for cell in row.cells])
        self.assertNotIn("UNSUPPORTED", all_grid_text)
        self.assertNotIn("SUMMARY OF PERFORMANCE CRITERIA", all_grid_text)
        self.assertIn("LO1:PC 1.2", all_grid_text)
        self.assertNotIn("LO1:PC 1.1", all_grid_text)

    def test_normalize_pc_mappings_resolves_truncated_ordinal_pc_codes(self):
        sample = (
            "Salmanu executed physical component checks on the network interface cards and inspected router ports for hardware degradation (ICT/CNT/007/L2 - LO3:PC 1). "
            "He uploaded new operating system binary images to the switch flash memory to perform regular firmware updates (ICT/CNT/007/L2 - LO3:PC 2). "
            "He downloaded and installed software patch packages across the core routing devices to maintain system integrity (ICT/CNT/007/L2 - LO3:PC 3.4)."
        )
        selected_pcs = [
            "ICT/CNT/007/L2 - 3 - 3.1: Perform regular hardware inspections.",
            "ICT/CNT/007/L2 - 3 - 3.2: Perform regular firmware updates.",
            "ICT/CNT/007/L2 - 3 - 3.4: Conduct scheduled system updates and patches.",
        ]

        normalized = normalize_pc_mappings(sample, selected_pcs)
        self.assertIn("(ICT/CNT/007/L2 - LO3:PC 3.1)", normalized)
        self.assertIn("(ICT/CNT/007/L2 - LO3:PC 3.2)", normalized)
        self.assertIn("(ICT/CNT/007/L2 - LO3:PC 3.4)", normalized)
        self.assertNotIn("LO3:PC 1)", normalized)
        self.assertNotIn("LO3:PC 2)", normalized)

        supported, unsupported = categorize_selected_pcs(selected_pcs, sample)
        self.assertEqual(len(supported), 3)
        self.assertEqual(len(unsupported), 0)
        self.assertIn(selected_pcs[0], supported)
        self.assertIn(selected_pcs[1], supported)
        self.assertIn(selected_pcs[2], supported)

    def test_export_oral_qa_to_word_generates_valid_arf04a_docx(self):
        from file_utils import export_oral_qa_to_word
        knowledge_pcs = [
            "ICT/CNT/007/L2 - 3 - 3.4: Describe methods for network fault diagnosis.",
            "ICT/CNT/006/L2 - 2 - 2.3: Explain the function of VLAN segmentation.",
        ]
        doc_bytes = export_oral_qa_to_word(
            candidate_name="Salmanu Kabir",
            assessor_name="Assessor Jibril",
            date_str="July 21, 2026",
            knowledge_pcs=knowledge_pcs,
            units_str="ICT/CNT/007/L2, ICT/CNT/006/L2"
        )
        self.assertIsInstance(doc_bytes, bytes)
        self.assertGreater(len(doc_bytes), 1000)

        doc = Document(BytesIO(doc_bytes))
        full_text = " ".join([p.text for p in doc.paragraphs] + [cell.text for t in doc.tables for r in t.rows for cell in r.cells])
        self.assertIn("Ref: ARF04A", full_text)
        self.assertIn("Oral Question and Answer Form", full_text)
        self.assertIn("Salmanu Kabir", full_text)
        self.assertNotIn("Assessor Jibril", full_text)  # trainee assessor name is left blank
        self.assertIn("Unit 7 - LO3:PC 3.4", full_text)
        self.assertIn("Unit 6 - LO2:PC 2.3", full_text)
        self.assertIn("Unit 7, Unit 6", full_text)
        self.assertIn("Describe methods for network fault diagnosis.", full_text)
        self.assertNotIn("Explain the principles, methodology, and key considerations", full_text)
        self.assertIn("avoid using close or leading questions", full_text)

    def test_parse_evidence_mapping_classifies_and_falls_back(self):
        selected = [
            "ICT/FED/006/L3 - 1 - 1.1: Define key network security concepts",
            "ICT/FED/006/L3 - 3 - 3.2: Build a contact form",
            "ICT/FED/007/L3 - 1 - 1.1: Apply CSS selectors",
        ]
        resp = (
            '{"supported": ["ICT/FED/006/L3 - LO1:PC 1.1", "ICT/FED/007/L3 - LO1:PC 1.1"], '
            '"unsupported": ["ICT/FED/006/L3 - LO3:PC 3.2"]}'
        )
        supported, unsupported = parse_evidence_mapping(resp, selected)
        self.assertEqual(len(supported), 2)
        self.assertIn(selected[0], supported)
        self.assertIn(selected[2], supported)
        self.assertEqual(unsupported, [selected[1]])

        # Fallback: no JSON -> all supported (avoid under-mapping).
        supported, unsupported = parse_evidence_mapping("no json here", selected)
        self.assertEqual(supported, selected)
        self.assertEqual(unsupported, [])


if __name__ == "__main__":
    unittest.main()
