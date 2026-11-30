"""Monday Stage 1 checks: shared topics and Jaccard similarity."""

from copy import deepcopy
from math import isclose

from main import jaccard, rank_resources, shared_count, weighted_similarity, catalog_digest
from resource_data import PROFILE, RESOURCES, WEIGHTS
from resource_support import tags_for


def test_shared_count():
    left = ["queues", "collections"]
    right = ["queues", "stacks"]
    assert shared_count(left, right) == 1
    assert shared_count([], []) == 0

    repeated_left = ["queues", "queues", "collections"]
    repeated_right = ["queues", "queues", "stacks"]
    assert shared_count(repeated_left, repeated_right) == 1


def test_jaccard():
    left = ["queues", "collections"]
    right = ["queues", "stacks"]
    assert isclose(jaccard(left, right), 1 / 3)
    assert jaccard([], []) == 0
    assert jaccard(["queues"], ["stacks"]) == 0


def test_stage_1_tag_boundaries():
    left = {"id": "left", "tags": ["queues", "queues", "collections"]}
    right = {"id": "right", "tags": ["queues", "queues", "stacks"]}
    missing = {"id": "missing"}
    none_tags = {"id": "none", "tags": None}

    left_before = deepcopy(left)
    right_before = deepcopy(right)

    assert tags_for(left) == {"queues", "collections"}
    assert tags_for(right) == {"queues", "stacks"}
    assert tags_for(missing) == set()
    assert tags_for(none_tags) == set()
    assert jaccard(tags_for(left), tags_for(right)) == 1 / 3
    assert jaccard(tags_for(missing), tags_for(right)) == 0

    assert left == left_before
    assert right == right_before


def main():
    test_shared_count()
    test_jaccard()
    test_stage_1_tag_boundaries()
    print("Monday Stage 1 checks passed.")
    test_stage_2_rankings()
    test_stage_2_boundaries()
    print("Tuesday Stage 2 checks passed.")
    test_stage_3_catalog_digest()
    print("Monday Stage 3 checks passed.")

def test_stage_2_rankings():
    """Check independent scores, the exact cutoff tie and changed preferences."""
    resources_before = deepcopy(RESOURCES)
    profile_before = deepcopy(PROFILE)
    weights_before = deepcopy(WEIGHTS)
    equal_weights = {
        tag: 1
        for resource in RESOURCES
        for tag in tags_for(resource) | PROFILE
    }

    equal_top_two = rank_resources(RESOURCES, PROFILE, equal_weights, 2)
    assert [result["id"] for result in equal_top_two] == ["LR013", "LR002"]

    weighted_top_two = rank_resources(RESOURCES, PROFILE, WEIGHTS, 2)
    assert [result["id"] for result in weighted_top_two] == ["LR013", "LR003"]

    lr003 = next(resource for resource in RESOURCES if resource["id"] == "LR003")
    score, contributions, union_weight = weighted_similarity(
        tags_for(lr003), PROFILE, WEIGHTS
    )
    assert contributions == {"queues": 4}
    assert union_weight == 6
    assert isclose(score, 4 / 6)

    equal_top_three = rank_resources(RESOURCES, PROFILE, equal_weights, 3)
    assert [result["id"] for result in equal_top_three] == [
        "LR013",
        "LR002",
        "LR003",
    ]

    reversed_resources = deepcopy(RESOURCES)
    reversed_resources.reverse()
    reversed_results = rank_resources(
        reversed_resources, PROFILE, WEIGHTS, len(reversed_resources)
    )
    original_results = rank_resources(
        RESOURCES, PROFILE, WEIGHTS, len(RESOURCES)
    )
    assert reversed_results == original_results

    all_weighted_results = rank_resources(
        RESOURCES, PROFILE, equal_weights, len(RESOURCES)
    )
    expected_jaccard = {
        resource["id"]: jaccard(tags_for(resource), PROFILE)
        for resource in RESOURCES
    }
    weighted_scores = {
        result["id"]: result["score"] for result in all_weighted_results
    }
    assert weighted_scores.keys() == expected_jaccard.keys()
    assert all(
        isclose(weighted_scores[resource_id], expected_score)
        for resource_id, expected_score in expected_jaccard.items()
    )

    assert RESOURCES == resources_before
    assert PROFILE == profile_before
    assert WEIGHTS == weights_before


def test_stage_2_boundaries():
    """Check limits, tag policies, zero weight and independent result records."""
    resources_before = deepcopy(RESOURCES)
    profile_before = deepcopy(PROFILE)
    weights_before = deepcopy(WEIGHTS)

    assert rank_resources(RESOURCES, PROFILE, WEIGHTS, 0) == []
    assert rank_resources([], PROFILE, WEIGHTS, 5) == []
    all_results = rank_resources(RESOURCES, PROFILE, WEIGHTS, len(RESOURCES) + 10)
    assert len(all_results) == len(RESOURCES)

    resources = [
        {"id": "LR100", "title": "Missing tags", "url": "https://example.test/100"},
        {
            "id": "LR101",
            "title": "None tags",
            "url": "https://example.test/101",
            "tags": None,
        },
        {
            "id": "LR102",
            "title": "Repeated tags",
            "url": "https://example.test/102",
            "tags": ["queues", "queues", "stacks", "stacks"],
        },
    ]
    profile = {"queues", "stacks"}
    weights = {"queues": 4}
    resources_copy = deepcopy(resources)
    profile_copy = deepcopy(profile)
    weights_copy = deepcopy(weights)

    results = rank_resources(resources, profile, weights, 10)
    by_id = {result["id"]: result for result in results}
    assert by_id["LR100"]["matched"] == []
    assert by_id["LR100"]["score"] == 0
    assert by_id["LR101"]["matched"] == []
    assert by_id["LR101"]["score"] == 0
    assert by_id["LR102"]["matched"] == ["queues", "stacks"]
    assert by_id["LR102"]["contributions"] == {"queues": 4, "stacks": 1}
    assert by_id["LR102"]["union_weight"] == 5
    assert isclose(by_id["LR102"]["score"], 1)

    required_fields = {
        "id",
        "title",
        "url",
        "score",
        "matched",
        "contributions",
        "union_weight",
    }
    assert all(required_fields <= result.keys() for result in results)

    empty_score, empty_contributions, empty_union_weight = weighted_similarity(
        [], [], {}
    )
    assert empty_score == 0
    assert empty_contributions == {}
    assert empty_union_weight == 0

    zero_score, zero_contributions, zero_union_weight = weighted_similarity(
        {"queues", "stacks"},
        {"queues", "stacks"},
        {"queues": 0, "stacks": 0},
    )
    assert zero_score == 0
    assert zero_contributions == {"queues": 0, "stacks": 0}
    assert zero_union_weight == 0

    by_id["LR102"]["title"] = "Changed result"
    by_id["LR102"]["matched"].append("changed")
    by_id["LR102"]["contributions"]["queues"] = 99
    assert resources == resources_copy
    assert profile == profile_copy
    assert weights == weights_copy
    assert RESOURCES == resources_before
    assert PROFILE == profile_before
    assert WEIGHTS == weights_before

def test_stage_3_catalog_digest(): 
    resources = [
        {"id": "LR200", "title": "Resource 200", "url": "https://example.test/200", "tags": ["a", "b"]},
        {"id": "LR201", "title": "Resource 201", "url": "https://example.test/201", "tags": ["b", "c"]},
    ]
    resources_copy = deepcopy(resources)
    digest1 = catalog_digest(resources)
  
    digest2 = catalog_digest(resources)
    assert digest1 == digest2

    assert resources == resources_copy

    reordered = deepcopy(resources)
    reordered.reverse()
    for resource in reordered:
        resource["tags"].reverse()
    assert catalog_digest(reordered) == digest1

    renamed = deepcopy(resources)
    renamed[0]["title"] = "Different title"
    assert catalog_digest(renamed) != digest1

    resources.append({"id": "LR202", "title": "Resource 202", "url": "https://example.test/202", "tags": ["d"]})
    digest3 = catalog_digest(resources)
    assert digest3 != digest1
    original = deepcopy(RESOURCES)
    baseline = rank_resources(RESOURCES, PROFILE, {}, 2)

    missing = deepcopy(RESOURCES)
    for resource in missing:
        if resource["id"] == "LR013":
            resource["tags"] = []

    missing_ranking = rank_resources(missing, PROFILE, {}, 2)
    assert [result["id"] for result in missing_ranking] == ["LR002", "LR003"]

    renamed_catalog = deepcopy(RESOURCES)
    for resource in renamed_catalog:
        if resource["id"] == "LR013":
            resource["title"] += "edited title"

    renamed_ranking = rank_resources(renamed_catalog, PROFILE, {}, 2)
    assert catalog_digest(renamed_catalog) != catalog_digest(RESOURCES)
    assert [(r["id"], r["score"]) for r in renamed_ranking] == [
        (r["id"], r["score"]) for r in baseline
    ]
    assert RESOURCES == original

# Parker

if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run tests without Python optimization (-O).")
    main()