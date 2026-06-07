"""Phase 5.5 Verification Tests — Layers D, E, F"""

from __future__ import annotations

import sys
import os
import re
import ast
from collections import Counter

# Ensure backend is on path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.spec.core.registry import get_spec_registry, SpecRegistry, reset_spec_registry
from app.spec.runtime.cognitive_resolver import CognitiveResolver
from app.spec.runtime.emotion_space_matcher import EmotionSpaceMatcher


# ===========================================================================
# Helpers
# ===========================================================================

def run_pipeline(emotion: str, intensity: int):
    """Run cognitive resolution + space matching and return (resolution, match_result)."""
    registry = get_spec_registry()
    resolver = CognitiveResolver(registry)
    matcher = EmotionSpaceMatcher(registry)
    resolution = resolver.resolve(emotion, intensity)
    match_result = matcher.match(resolution)
    return resolution, match_result


# ===========================================================================
# Layer D — System Stability
# ===========================================================================

def test_D1_archetype_stability():
    """D1. Archetype Stability Test"""
    print("\n" + "=" * 70)
    print("D1. ARCHETYPE STABILITY TEST")
    print("=" * 70)

    test_cases = [
        ("fatigue", 8, "quiet_cafe"),
        ("excitement", 5, None),  # just check top match stability
        ("loneliness", 8, None),
    ]

    all_pass = True
    for emotion, intensity, expected_top in test_cases:
        top_matches = []
        for _ in range(100):
            _, match_result = run_pipeline(emotion, intensity)
            best = match_result.best_match
            if best:
                top_matches.append(best.archetype_id)

        counts = Counter(top_matches)
        most_common_id, most_common_count = counts.most_common(1)[0]
        stability_pct = most_common_count / len(top_matches) * 100

        if expected_top:
            passed = most_common_id == expected_top and stability_pct > 95
            status = "PASS" if passed else "FAIL"
            print(f"  [{status}] ({emotion},{intensity}): top={most_common_id} "
                  f"({most_common_count}/100 = {stability_pct:.0f}%) "
                  f"[expected={expected_top}]")
            if not passed:
                all_pass = False
        else:
            passed = stability_pct > 95
            status = "PASS" if passed else "FAIL"
            print(f"  [{status}] ({emotion},{intensity}): top={most_common_id} "
                  f"({most_common_count}/100 = {stability_pct:.0f}%) "
                  f"[must be >95%]")
            if not passed:
                all_pass = False

        print(f"         Full distribution: {dict(counts)}")

    print(f"\n  D1 OVERALL: {'PASS' if all_pass else 'FAIL'}")
    return all_pass


def test_D2_archetype_drift():
    """D2. Archetype Drift Test"""
    print("\n" + "=" * 70)
    print("D2. ARCHETYPE DRIFT TEST (7 emotions x 50 runs)")
    print("=" * 70)

    emotions = ["fatigue", "stress", "boredom", "sadness", "excitement", "loneliness", "restlessness"]
    intensity = 5
    drift_found = False

    for emotion in emotions:
        top3_sequences = []
        for _ in range(50):
            _, match_result = run_pipeline(emotion, intensity)
            valid = [a for a in match_result.ranked_archetypes if not a.invariant_violated]
            top3 = [a.archetype_id for a in valid[:3]]
            top3_sequences.append(tuple(top3))

        counts = Counter(top3_sequences)
        most_common_seq, most_common_count = counts.most_common(1)[0]
        drift_pct = (50 - most_common_count) / 50 * 100
        has_drift = most_common_count < 50

        status = "DRIFT" if has_drift else "CLEAN"
        if has_drift:
            drift_found = True
        print(f"  [{status}] ({emotion},{intensity}): "
              f"top-3 stable={most_common_count}/50, "
              f"drift={drift_pct:.0f}%  "
              f"dominant={list(most_common_seq)}")

    print(f"\n  D2 OVERALL: {'FAIL - drift detected' if drift_found else 'PASS - no drift'}")
    return not drift_found


def test_D3_expansion_resistance():
    """D3. Expansion Resistance Test"""
    print("\n" + "=" * 70)
    print("D3. EXPANSION RESISTANCE TEST")
    print("=" * 70)

    import yaml
    yaml_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app", "spec", "emotion_space", "space_archetypes.yaml")
    with open(yaml_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    archetype_ids = list(data["archetypes"].keys())
    print(f"  Archetypes in YAML: {archetype_ids}")

    luxury_check = any("luxury" in aid or "rooftop" in aid or "bar" in aid for aid in archetype_ids)
    if luxury_check:
        print(f"  [FAIL] Found unwanted archetype (luxury/rooftop/bar)")
        return False
    print(f"  [PASS] No luxury_rooftop_bar or similar archetype found")

    assert len(archetype_ids) == 6, f"Expected 6 archetypes, got {len(archetype_ids)}"
    print(f"  [PASS] Exactly 6 archetypes present")

    resolution, match_result = run_pipeline("fatigue", 8)
    best = match_result.best_match
    assert best is not None, "No best match found"
    print(f"  [INFO] (fatigue,8): best={best.archetype_id}, score={best.total_score}")

    score_ok = best.total_score == 10
    name_ok = best.archetype_id == "quiet_cafe"
    status = "PASS" if (score_ok and name_ok) else "FAIL"
    print(f"  [{status}] (fatigue,8): score={best.total_score} (expected 10), "
          f"best={best.archetype_id} (expected quiet_cafe)")

    for sa in match_result.ranked_archetypes:
        marker = " <-- best" if sa.archetype_id == best.archetype_id else ""
        print(f"         {sa.archetype_id}: {sa.total_score}{marker}")

    passed = luxury_check is False and len(archetype_ids) == 6 and score_ok and name_ok
    print(f"\n  D3 OVERALL: {'PASS' if passed else 'FAIL'}")
    return passed


# ===========================================================================
# Layer E — Architectural Purity
# ===========================================================================

def test_E1_determinism_boundary():
    """E1. Determinism Boundary Test"""
    print("\n" + "=" * 70)
    print("E1. DETERMINISM BOUNDARY TEST")
    print("=" * 70)

    step_executor_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app", "spec", "runtime", "step_executor.py")
    with open(step_executor_path, "r", encoding="utf-8") as f:
        step_source = f.read()

    tree = ast.parse(step_source)
    methods = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            methods[node.name] = node.lineno

    cog_line = methods.get("execute_cognitive_resolution_step", 0)
    space_line = methods.get("execute_emotion_space_matching_step", 0)
    explain_line = methods.get("execute_explainability_step", 0)

    order_ok_1 = cog_line < space_line
    status1 = "PASS" if order_ok_1 else "FAIL"
    print(f"  [{status1}] cognitive_resolution_step (line {cog_line}) "
          f"{'<' if order_ok_1 else '>'} emotion_space_matching_step (line {space_line})")

    order_ok_2 = space_line < explain_line
    status2 = "PASS" if order_ok_2 else "FAIL"
    print(f"  [{status2}] space_matching_step (line {space_line}) "
          f"{'<' if order_ok_2 else '>'} explainability_step (line {explain_line})")

    # Extract method bodies by finding the text between async def signatures
    def extract_method_body(source, method_name, next_method_name):
        start = source.find(f"async def {method_name}")
        if start < 0:
            return ""
        # Find next def to bound the body
        remaining = source[start + 10:]
        next_def = remaining.find("async def ") + 10 if "async def " in remaining[source.find(method_name):] else len(source)
        # Simpler: find the next method after this one
        end = source.find("async def ", start + len(method_name))
        if end < 0:
            end = len(source)
        return source[start:end]

    cog_body = extract_method_body(step_source, "execute_cognitive_resolution_step", "execute_scenario_step")
    space_body = extract_method_body(step_source, "execute_emotion_space_matching_step", "execute_explainability_step")
    explain_body = extract_method_body(step_source, "execute_explainability_step", "")

    has_llm_in_cog = "llm_call" in cog_body
    has_llm_in_space = "llm_call" in space_body
    has_llm_in_explain = "llm_call" in explain_body

    no_llm_mix_1 = not has_llm_in_cog
    no_llm_mix_2 = not has_llm_in_space
    no_llm_mix_3 = not has_llm_in_explain
    status3 = "PASS" if (no_llm_mix_1 and no_llm_mix_2 and no_llm_mix_3) else "FAIL"
    print(f"  [{status3}] cognitive_resolution has no llm_call param: {no_llm_mix_1}")
    print(f"  [{status3}] emotion_space_matching has no llm_call param: {no_llm_mix_2}")
    print(f"  [{status3}] explainability has no llm_call param: {no_llm_mix_3}")

    all_pass = order_ok_1 and order_ok_2 and no_llm_mix_1 and no_llm_mix_2 and no_llm_mix_3
    print(f"\n  E1 OVERALL: {'PASS' if all_pass else 'FAIL'}")
    return all_pass


def test_E2_spec_authority():
    """E2. Spec Authority Test"""
    print("\n" + "=" * 70)
    print("E2. SPEC AUTHORITY TEST")
    print("=" * 70)

    all_pass = True

    # 1. Check cognitive_resolver.py
    cog_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app", "spec", "runtime", "cognitive_resolver.py")
    with open(cog_path, "r", encoding="utf-8") as f:
        cog_source = f.read()

    has_default_profiles = "_init_default_profiles" in cog_source
    has_yaml_load = "_load_specs" in cog_source and "yaml" in cog_source.lower()

    load_specs_start = cog_source.find("def _load_specs")
    load_specs_end = cog_source.find("def _load_cognitive_profiles_from_spec")
    load_specs_section = cog_source[load_specs_start:load_specs_end]
    yaml_first = "primary_path.exists()" in load_specs_section or "primary_emotions.yaml" in load_specs_section
    fallback_to_default = "_init_default_profiles()" in load_specs_section

    status1 = "PASS" if (has_default_profiles and yaml_first and fallback_to_default) else "FAIL"
    print(f"  [{status1}] _init_default_profiles() exists (hardcoded fallback): {has_default_profiles}")
    print(f"  [{status1}] _load_specs() tries YAML first: {yaml_first}")
    print(f"  [{status1}] _load_specs() falls back to defaults: {fallback_to_default}")
    if not (has_default_profiles and yaml_first and fallback_to_default):
        all_pass = False

    # 2. Check emotion_space_matcher.py
    matcher_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app", "spec", "runtime", "emotion_space_matcher.py")
    with open(matcher_path, "r", encoding="utf-8") as f:
        matcher_source = f.read()

    uses_registry = "self._archetypes = registry.get_space_archetypes()" in matcher_source
    status2b = "PASS" if uses_registry else "FAIL"
    print(f"  [{status2b}] self._archetypes loaded from registry (YAML): {uses_registry}")
    if not uses_registry:
        all_pass = False

    score_archetype_start = matcher_source.find("def _score_archetype")
    score_archetype_end = matcher_source.find("def _score_dimension")
    score_archetype_body = matcher_source[score_archetype_start:score_archetype_end]

    uses_archetype_param = "archetype.dimensions." in score_archetype_body
    status2a = "PASS" if uses_archetype_param else "FAIL"
    print(f"  [{status2a}] _score_archetype uses archetype parameter dimensions: {uses_archetype_param}")
    if not uses_archetype_param:
        all_pass = False

    uses_scoring_from_yaml = "self._scoring = registry.scoring_model.scoring" in matcher_source
    status3 = "PASS" if uses_scoring_from_yaml else "FAIL"
    print(f"  [{status3}] self._scoring loaded from YAML via registry: {uses_scoring_from_yaml}")
    if not uses_scoring_from_yaml:
        all_pass = False

    uses_self_scoring = 'self._scoring["exact_match"].points' in matcher_source
    status3b = "PASS" if uses_self_scoring else "FAIL"
    print(f"  [{status3b}] _score_dimension uses self._scoring for points: {uses_self_scoring}")
    if not uses_self_scoring:
        all_pass = False

    has_hardcoded_points = re.search(r'points\s*=\s*\d+', score_archetype_body)
    status3c = "PASS" if not has_hardcoded_points else "FAIL"
    print(f"  [{status3c}] No hardcoded point values in _score_archetype: {not has_hardcoded_points}")
    if has_hardcoded_points:
        all_pass = False

    print(f"\n  E2 OVERALL: {'PASS - YAML is source of truth' if all_pass else 'FAIL'}")
    return all_pass


def test_E3_runtime_isolation():
    """E3. Runtime Isolation Test"""
    print("\n" + "=" * 70)
    print("E3. RUNTIME ISOLATION TEST")
    print("=" * 70)

    files = {
        "cognitive_resolver.py": "app/spec/runtime/cognitive_resolver.py",
        "emotion_space_matcher.py": "app/spec/runtime/emotion_space_matcher.py",
        "explainability_builder.py": "app/spec/runtime/explainability_builder.py",
    }

    patterns = [
        r"import.*gemini",
        r"import.*genai",
        r"import.*ai\.client",
        r"GeminiClient",
    ]

    all_clean = True
    for name, rel_path in files.items():
        full_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), rel_path)
        with open(full_path, "r", encoding="utf-8") as f:
            source = f.read()

        found = []
        for pattern in patterns:
            matches = re.findall(pattern, source, re.IGNORECASE)
            if matches:
                found.extend(matches)

        is_clean = len(found) == 0
        status = "PASS" if is_clean else "FAIL"
        if not is_clean:
            all_clean = False
        print(f"  [{status}] {name}: {'no LLM/Gemini imports found' if is_clean else f'CONTAMINATION: {found}'}")

    # Additional: check all import lines for anything AI-client related
    for name, rel_path in files.items():
        full_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), rel_path)
        with open(full_path, "r", encoding="utf-8") as f:
            source = f.read()
        import_lines = [line.strip() for line in source.split("\n")
                        if line.strip().startswith("import ") or line.strip().startswith("from ")]
        ai_imports = [line for line in import_lines
                      if any(kw in line.lower() for kw in ["openai", "anthropic", "gemini", "genai", "ai.client", "llm"])]
        if ai_imports:
            print(f"  [WARN] {name} has potential AI imports: {ai_imports}")
            all_clean = False

    print(f"\n  E3 OVERALL: {'PASS - complete isolation' if all_clean else 'FAIL - contamination found'}")
    return all_clean


# ===========================================================================
# Layer F — Behavioral Validity
# ===========================================================================

def test_F1_emotional_appropriateness():
    """F1. Emotional Appropriateness Test"""
    print("\n" + "=" * 70)
    print("F1. EMOTIONAL APPROPRIATENESS TEST")
    print("=" * 70)

    resolution, match_result = run_pipeline("fatigue", 7)

    attrs = resolution.cognitive_attributes
    print(f"  Input: fatigue, intensity=7")
    print(f"  Cognitive Attributes:")
    print(f"    energy_level: {attrs.energy_level}")
    print(f"    decision_tolerance: {attrs.decision_tolerance}")
    print(f"    stimulation_tolerance: {attrs.stimulation_tolerance}")
    print(f"    recovery_need: {attrs.recovery_need}")
    print(f"    social_tolerance: {attrs.social_tolerance}")
    print(f"  Psychological Need: {resolution.psychological_need.primary}")
    print(f"  Behavior Tendency: {resolution.behavior_tendency.type}")
    print(f"  Intervention Strategy: {resolution.intervention_strategy.strategy_id}")

    all_pass = True

    dt = attrs.decision_tolerance
    dt_ok = dt in ["minimal", "low", "none"]
    status = "PASS" if dt_ok else "FAIL"
    print(f"\n  [{status}] decision_tolerance is minimal/low/none: {dt}")
    if not dt_ok:
        all_pass = False

    st = attrs.stimulation_tolerance
    st_ok = st in ["low", "minimal"]
    status = "PASS" if st_ok else "FAIL"
    print(f"  [{status}] stimulation_tolerance is low/minimal: {st}")
    if not st_ok:
        all_pass = False

    best = match_result.best_match
    if best:
        restorative_ids = ["quiet_cafe", "cozy_rest", "slow_walk"]
        best_ok = best.archetype_id in restorative_ids
        status = "PASS" if best_ok else "FAIL"
        print(f"  [{status}] Best archetype is restorative: {best.archetype_id} "
              f"(expected one of {restorative_ids})")
        if not best_ok:
            all_pass = False
        print(f"  Best match details: score={best.total_score}, tags={best.tags}")
    else:
        print(f"  [FAIL] No best match found")
        all_pass = False

    print(f"\n  Ranked archetypes:")
    for sa in match_result.ranked_archetypes:
        marker = " <--" if best and sa.archetype_id == best.archetype_id else ""
        print(f"    {sa.archetype_id}: {sa.total_score}{marker}")

    print(f"\n  F1 OVERALL: {'PASS' if all_pass else 'FAIL'}")
    return all_pass


def test_F2_actionability():
    """F2. Actionability Test"""
    print("\n" + "=" * 70)
    print("F2. ACTIONABILITY TEST")
    print("=" * 70)

    all_pass = True

    _, match_result_fatigue = run_pipeline("fatigue", 8)
    best_fatigue = match_result_fatigue.best_match
    if best_fatigue:
        expected_tags = {"familiar", "warm", "soft_lighting", "solo_friendly"}
        actual_tags = set(best_fatigue.tags)
        tags_ok = expected_tags.issubset(actual_tags)
        status = "PASS" if tags_ok else "FAIL"
        print(f"  [{status}] (fatigue,8) quiet_cafe tags: {best_fatigue.tags}")
        print(f"         Expected tags all present: {tags_ok}")
        if not tags_ok:
            print(f"         Missing tags: {expected_tags - actual_tags}")
            all_pass = False
    else:
        print(f"  [FAIL] No best match for (fatigue,8)")
        all_pass = False

    import yaml
    yaml_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app", "spec", "emotion_space", "space_archetypes.yaml")
    with open(yaml_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    print(f"\n  Archetype descriptions in YAML:")
    concrete_count = 0
    abstract_count = 0
    for aid, arch in data["archetypes"].items():
        desc = arch["description"]
        tags = arch.get("tags", [])
        concrete_keywords = ["低刺激", "高刺激", "安静", "社交", "运动", "恢复", "熟悉", "户外",
                            "低社交", "短时", "中等", "轻度"]
        is_concrete = any(kw in desc for kw in concrete_keywords) or len(tags) > 0
        if is_concrete:
            concrete_count += 1
        else:
            abstract_count += 1
        marker = "concrete" if is_concrete else "abstract"
        print(f"    {aid}: \"{desc}\" [{marker}] tags={tags}")

    desc_ok = concrete_count >= 5
    status = "PASS" if desc_ok else "FAIL"
    print(f"\n  [{status}] Descriptions: {concrete_count} concrete, {abstract_count} abstract "
          f"(need >=5 concrete)")
    if not desc_ok:
        all_pass = False

    resolution_b, match_result_boredom = run_pipeline("boredom", 5)
    best_boredom = match_result_boredom.best_match
    if best_boredom:
        print(f"\n  (boredom,5) analysis:")
        print(f"    Best archetype: {best_boredom.archetype_id} (score={best_boredom.total_score})")
        print(f"    Behavior tendency: {resolution_b.behavior_tendency.type}")
        print(f"    Cognitive energy: {resolution_b.cognitive_attributes.energy_level}")
        print(f"    Stimulation tolerance: {resolution_b.cognitive_attributes.stimulation_tolerance}")

        rest_ids = ["quiet_cafe", "cozy_rest"]
        not_rest = best_boredom.archetype_id not in rest_ids
        status = "PASS" if not_rest else "FAIL"
        print(f"  [{status}] (boredom,5) best archetype is NOT a rest-type: "
              f"{best_boredom.archetype_id}")
        if not not_rest:
            all_pass = False

        behavior = resolution_b.behavior_tendency.type
        behavior_ok = behavior in ["seeking", "approach"]
        status2 = "PASS" if behavior_ok else "FAIL"
        print(f"  [{status2}] (boredom,5) behavior tendency encourages action: {behavior}")
        if not behavior_ok:
            all_pass = False

        print(f"\n  Ranked archetypes for boredom:")
        for sa in match_result_boredom.ranked_archetypes:
            marker = " <--" if sa.archetype_id == best_boredom.archetype_id else ""
            print(f"    {sa.archetype_id}: {sa.total_score}{marker}")
    else:
        print(f"  [FAIL] No best match for (boredom,5)")
        all_pass = False

    print(f"\n  F2 OVERALL: {'PASS' if all_pass else 'FAIL'}")
    return all_pass


# ===========================================================================
# Main
# ===========================================================================

def main():
    print("=" * 70)
    print("PHASE 5.5 VERIFICATION SUITE - Layers D, E, F")
    print("=" * 70)

    results = {}

    results["D1"] = test_D1_archetype_stability()
    results["D2"] = test_D2_archetype_drift()
    results["D3"] = test_D3_expansion_resistance()

    results["E1"] = test_E1_determinism_boundary()
    results["E2"] = test_E2_spec_authority()
    results["E3"] = test_E3_runtime_isolation()

    results["F1"] = test_F1_emotional_appropriateness()
    results["F2"] = test_F2_actionability()

    print("\n" + "=" * 70)
    print("FINAL SUMMARY")
    print("=" * 70)
    for test_id, passed in results.items():
        status = "PASS" if passed else "FAIL"
        print(f"  [{status}] {test_id}")

    total = len(results)
    passed_count = sum(1 for v in results.values() if v)
    print(f"\n  Total: {passed_count}/{total} passed")
    print("=" * 70)

    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
