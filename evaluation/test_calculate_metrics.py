import unittest

from evaluation.calculate_metrics import calculate_metrics


class CalculateMetricsTests(unittest.TestCase):
    def test_computes_all_metrics_with_exact_numerators_and_denominators(self) -> None:
        gold = [
            {"item_id": "i1", "adjudicated_label": "supports", "review_time_seconds": 30},
            {"item_id": "i2", "adjudicated_label": "contradicts", "review_time_seconds": 50},
            {"item_id": "i3", "adjudicated_label": "mentions_only"},
            {"item_id": "i4", "adjudicated_label": None},  # pending, must be ignored
        ]
        preds = [
            {
                "relation_predictions": [
                    {"item_id": "i1", "predicted_label": "supports"},
                    {"item_id": "i2", "predicted_label": "contradicts"},
                    {"item_id": "i3", "predicted_label": "supports"},  # false positive support
                ],
                "report": {
                    "sections": [
                        {
                            "blocks": [
                                {"block_type": "claim", "claim_id": "c1", "claim_status": "supported"},
                                {"block_type": "claim", "claim_id": "c2", "claim_status": "unsupported"},
                                {"block_type": "claim", "claim_id": None, "claim_status": "supported"},
                                {"block_type": "paragraph", "text": "intro"},
                            ]
                        }
                    ]
                },
                "gap_search_summary": {
                    "rounds": [
                        {"round_number": 0, "new_sources_found": 5},
                        {"round_number": 1, "new_sources_found": 2},
                        {"round_number": 2, "new_sources_found": 0},
                    ]
                },
            }
        ]

        res = calculate_metrics(gold, preds, dataset_version="1.0.0-test")
        m = res["metrics"]

        self.assertEqual(res["gold_items_evaluated"], 3)
        self.assertEqual(m["evidence_traceability_rate"]["numerator"], 2)
        self.assertEqual(m["evidence_traceability_rate"]["denominator"], 3)
        self.assertAlmostEqual(m["citation_support_precision"]["value"], 0.5)
        self.assertAlmostEqual(m["contradiction_detection_recall"]["value"], 1.0)
        self.assertEqual(m["unsupported_claim_rate"]["numerator"], 1)
        self.assertEqual(m["unsupported_claim_rate"]["denominator"], 3)
        self.assertAlmostEqual(m["gap_search_yield"]["value"], 1.0)  # 2 sources / 2 rounds
        self.assertAlmostEqual(m["human_review_time_seconds"]["value"], 40.0)
        self.assertIsNotNone(m["verification_macro_f1"]["value"])

    def test_zero_denominators_and_missing_review_time_return_none(self) -> None:
        res = calculate_metrics([], [])
        m = res["metrics"]
        self.assertIsNone(m["evidence_traceability_rate"]["value"])
        self.assertIsNone(m["citation_support_precision"]["value"])
        self.assertIsNone(m["verification_macro_f1"]["value"])
        self.assertIsNone(m["contradiction_detection_recall"]["value"])
        self.assertIsNone(m["unsupported_claim_rate"]["value"])
        self.assertIsNone(m["gap_search_yield"]["value"])
        self.assertIsNone(m["human_review_time_seconds"]["value"])


if __name__ == "__main__":
    unittest.main()
