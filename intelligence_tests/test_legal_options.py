from gl_engine.intelligence.spell_intelligence import legal_options


def reference(ids, used, last, over, overs):
    cap = overs // 5
    left = overs - over - 1
    result = []
    for i in ids:
        if i == last or used.get(i, 0) >= cap:
            continue
        remaining = {j: cap - used.get(j, 0) - (j == i) for j in ids}
        capacity = sum(min(r, left // 2 if j == i else (left + 1) // 2)
                       for j, r in remaining.items())
        if capacity >= left:
            result.append(i)
    return result


def test_legal_options_matches_reference_for_caps_and_split_overs():
    ids = ["a", "b", "c", "d", "e", "f"]
    for over in range(20):
        for used_a in range(5):
            used = {"a": used_a, "b": 2, "c": 1}
            for last in (None, "a", "b"):
                assert legal_options(ids, used, last, over, 20) == reference(ids, used, last, over, 20)
