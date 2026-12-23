#!/usr/bin/env python3
# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Writes error_matcher_test.rt from Stim's error_matcher.test.cc: each test's circuits, filters, flags and asserted
texts, taken from the source.   python3 -I tools/gen_matcher_tests.py STIM_SOURCE OUT"""
import pathlib
import re
import sys

source = (pathlib.Path(sys.argv[1]) / "src/stim/simulators/error_matcher.test.cc").read_text()


def lit(text):
    return 'r#"' + text + '"#'


X_STRUCT = '''    let expected = ExplainedError {
        dem_error_terms: vec![DemTargetWithCoords { dem_target: DemTarget::relative_detector_id(0), coords: vec![2.0, 3.0] }],
        circuit_error_locations: vec![CircuitErrorLocation {
            noise_tag: String::new(),
            tick_offset: 0,
            flipped_pauli_product: vec![GateTargetWithCoords { gate_target: GateTarget::x(0, false), coords: vec![5.0, 6.0] }],
            flipped_measurement: FlippedMeasurement::none(),
            instruction_targets: CircuitTargetsInsideInstruction {
                gate_type: GateType::X_ERROR,
                gate_name: "X_ERROR",
                gate_tag: String::new(),
                args: vec![0.25],
                target_range_start: 0,
                target_range_end: 1,
                targets_in_range: vec![GateTargetWithCoords {
                    gate_target: GateTarget::qubit(0, false),
                    coords: vec![5.0, 6.0],
                }],
            },
            stack_frames: vec![CircuitErrorLocationStackFrame {
                instruction_offset: 1,
                iteration_index: 0,
                instruction_repetitions_arg: 0,
            }],
        }],
    };
    assert!(actual == vec![expected]);
'''

tests = re.split(r"^TEST\(ErrorMatcher, (\w+)\) \{\n", source, flags=re.M)[1:]
out = []
for name, body in zip(tests[0::2], tests[1::2]):
    f = [f'    t.start("ErrorMatcher.{name}");']
    filters = re.findall(r'DetectorErrorModel filter\(R"MODEL\((.*?)\)MODEL"\)', body, re.S)
    if filters:
        f.append(f"    let filter = DetectorErrorModel::from_text({lit(filters[0])}).unwrap();")
    own = re.search(r'    Circuit circuit\(R"CIRCUIT\((.*?)\)CIRCUIT"\);', body, re.S)
    if own:
        f.append(f"    let circuit = Circuit::from_text(data, {lit(own.group(1))}).unwrap();")
    params = re.search(r'CircuitGenParameters params\((\d+), (\d+), "(\w+)"\);', body)
    if params:
        r, d, task = params.groups()
        f.append(f'    let mut params = CircuitGenParameters::new({r}, {d}, "{task}");')
        for field, value in re.findall(r"params\.(\w+) = ([\d.]+);", body):
            f.append(f"    params.{field} = {value};")
        gen = re.search(r"generate_(rep|surface)_code_circuit", body).group(1)
        f.append(f"    let circuit = generate_{gen}_code_circuit(data, &params).unwrap().circuit;")
    if "generate_test_circuit_with_all_operations" in body:
        f.append("    let circuit = Circuit::from_text(data, ALL_OPERATIONS).unwrap();")
    calls = list(re.finditer(r"ErrorMatcher::explain_errors_from_circuit\(", body))
    for n, call in enumerate(calls):
        part = body[call.end() : calls[n + 1].start() if n + 1 < len(calls) else len(body)]
        args = part[: part.index(");\n")]
        inline = re.search(r'Circuit\(R"CIRCUIT\((.*?)\)CIRCUIT"\),', args, re.S)
        circuit = f"&Circuit::from_text(data, {lit(inline.group(1))}).unwrap()" if inline else "&circuit"
        given = "Some(&filter)" if "&filter" in args else "None"
        reduce = re.search(r"(true|false)\s*$", args).group(1)
        f.append(f"    let actual = ErrorMatcher::explain_errors_from_circuit(data, {circuit}, {given}, {reduce}).unwrap();")
        checked = 0
        if "ASSERT_EQ(actual, expected)" in part:
            assert name == "X_ERROR"
            f.append(X_STRUCT.rstrip("\n"))
        for size in re.findall(r"ASSERT_EQ\(actual\.size\(\), (\d+)\);", part):
            f.append(f"    assert_eq!(actual.len(), {size});")
            checked += 1
        for index, text in re.findall(r'ASSERT_EQ\(actual\[(\d+)\]\.str\(\), R"RESULT\((.*?)\)RESULT"\);', part, re.S):
            f.append(f"    assert_eq!(actual[{index}].str(), {lit(text)});")
            checked += 1
        for text in re.findall(r'ASSERT_EQ\(ss\.str\(\), R"RESULT\((.*?)\)RESULT"\);', part, re.S):
            f.append(f"    assert_eq!(joined(&actual), {lit(text)});")
            checked += 1
        for size in re.findall(r"ASSERT_EQ\(actual\[0\]\.circuit_error_locations\.size\(\), (\d+)\);", part):
            f.append(f"    assert_eq!(actual[0].circuit_error_locations.len(), {size});")
        product = re.search(r"flipped_pauli_product,\s*\(std::vector<GateTargetWithCoords>\{(.*?)\}\)\);", part, re.S)
        if product:
            made = re.findall(r"GateTarget::(\w)\((\d+)\)", product.group(1))
            want = ", ".join(f"GateTarget::{p}({q}, false)" for p, q in made)
            f.append(f"    assert_eq!(products(&actual[0]), vec![{want}]);")
            checked += 1
        assert checked, (name, n)
    out.append(f"fn {name.lower()}(t: &mut Runner, data: &GateDataMap) {{\n" + "\n".join(f) + "\n}\n")

header = '''//! Ported from Stim's `error_matcher.test.cc` by `tools/gen_matcher_tests.py`.

#![dialect(Rust)]

use crate::circuit::circuit::Circuit;
use crate::circuit::gate_target::GateTarget;
use crate::dem::dem_instruction::DemTarget;
use crate::dem::detector_error_model::DetectorErrorModel;
use crate::gates::gate_type::GateType;
use crate::gates::gates::GateDataMap;
use crate::r#gen::circuit_gen_params::CircuitGenParameters;
use crate::r#gen::gen_rep_code::generate_rep_code_circuit;
use crate::r#gen::gen_surface_code::generate_surface_code_circuit;
use crate::simulators::error_matcher::ErrorMatcher;
use crate::simulators::matched_error::*;
use crate::simulators::tableau_simulator_test::ALL_OPERATIONS;
use crate::util_bot::test_util::Runner;

fn joined(errors: &[ExplainedError]) -> String {
    let mut out = String::new();
    for e in errors.iter() {
        out.push('\\n');
        out.push_str(&e.str());
        out.push('\\n');
    }
    out
}

fn products(e: &ExplainedError) -> Vec<GateTarget> {
    e.circuit_error_locations[0].flipped_pauli_product.iter().map(|p| p.gate_target).collect()
}

'''
run = "pub fn run(t: &mut Runner, data: &GateDataMap) {\n" + "".join(f"    {n.lower()}(t, data);\n" for n in tests[0::2]) + "}\n"
pathlib.Path(sys.argv[2]).write_text(header + "\n".join(out) + "\n" + run)
