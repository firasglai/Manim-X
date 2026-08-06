import json

from renderer_agent.planning.evals import AUDIT_PATH, BASELINE_PATH, load_suite, split_judge_result


def test_phase5_prompt_suite_has_required_release_and_smoke_cases():
    suite = load_suite()
    assert len(suite["cases"]) == 6
    assert len([case for case in suite["cases"] if "smoke" in case["tiers"]]) == 2
    assert len([case for case in suite["cases"] if "release" in case["tiers"]]) == 6
    assert len([case for case in suite["cases"] if case["manualAudit"]]) == 2


def test_release_thresholds_are_frozen():
    thresholds = load_suite()["thresholds"]
    assert thresholds == {
        "subjectiveAverage": 0.80,
        "subjectiveMinimum": 0.60,
        "maximumRegression": 0.10,
    }
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    assert baseline == {
        "suiteVersion": 2,
        "generatorPromptVersion": "phase5-v3-single-scene",
        "scores": {},
    }
    audits = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
    assert audits == {"suiteVersion": 1, "results": {}}


def test_judge_scores_exclude_critical_failure_text():
    scores, critical = split_judge_result({
        "conceptCoverage": 0.8,
        "prerequisiteOrdering": 0.9,
        "visualFeasibility": 0.7,
        "narrativeAlignment": 1.0,
        "criticalFailures": ["one issue"],
    })
    assert list(scores) == [
        "conceptCoverage", "prerequisiteOrdering", "visualFeasibility", "narrativeAlignment"
    ]
    assert critical == ["one issue"]
