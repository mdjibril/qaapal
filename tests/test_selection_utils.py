import unittest

from selection_utils import group_selected_criteria


class GroupSelectedCriteriaTest(unittest.TestCase):
    def test_groups_selected_criteria_by_unit_and_assessment_type(self):
        practical = "AGR/AEM/L2/004 - 1 - 1.1: Select the correct tool"
        oral_qa = "ICT/CNT/007/L2 - 3 - 3.2: Explain the network design"

        grouped = group_selected_criteria(
            {oral_qa, practical},
            {oral_qa: "knowledge"}
        )

        self.assertEqual(
            grouped,
            {
                "AGR/AEM/L2/004": {
                    "Practical": ["LO 1: 1.1: Select the correct tool"],
                    "Oral Q&A": [],
                },
                "ICT/CNT/007/L2": {
                    "Practical": [],
                    "Oral Q&A": ["LO 3: 3.2: Explain the network design"],
                },
            }
        )

    def test_preserves_delimiters_inside_criterion_descriptions(self):
        selected = "AGR/AEM/L2/004 - 1 - 1.1: Inspect tools - then record findings"

        grouped = group_selected_criteria({selected}, {})

        self.assertEqual(
            grouped["AGR/AEM/L2/004"]["Practical"],
            ["LO 1: 1.1: Inspect tools - then record findings"]
        )

    def test_keeps_unrecognized_selection_visible(self):
        grouped = group_selected_criteria({"unexpected format"}, {})

        self.assertEqual(
            grouped["Other"]["Practical"],
            ["unexpected format"]
        )


if __name__ == "__main__":
    unittest.main()
