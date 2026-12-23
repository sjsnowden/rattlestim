# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Writes the literal cases of Stim's `error_analyzer.test.cc` as a Rattle test file.

    python3 -I tools/gen_dem_tests.py third_party/stim > src/stim/simulators/error_analyzer_test.rt

A case is a call of the analyser on a circuit written out in the test, compared with a model written out in the
test (equal, or approximately equal), or expected to throw. Calls whose circuit,
model or options are not literals are counted and left out; the counts are printed to stderr.

With `--decompose`, the cases that decompose errors are written and no others (to error_analyzer_split_test.rt);
without it, the rest.
"""
import collections
import pathlib
import re
import sys

text = (pathlib.Path(sys.argv[1]) / "src/stim/simulators/error_analyzer.test.cc").read_text()

RAW = re.compile(r'R"([A-Za-z]*)\((.*?)\)\1"', re.S)
strings = []


def stash(m):
    strings.append(m.group(2))
    return f"\x00{len(strings) - 1}\x00"


text = RAW.sub(stash, text)
text = re.sub(r'"((?:[^"\\\n]|\\n)*)"', lambda m: (strings.append(m.group(1).replace("\\n", "\n")), f"\x00{len(strings) - 1}\x00")[1], text)
text = re.sub(r"//[^\n]*", "", text)
LITERAL = r"\x00(\d+)\x00"
CALL = re.compile(r"ErrorAnalyzer::circuit_to_detector_error_model\(|\bcircuit_to_dem\(")


def close(s, start):
    """The index just past the parenthesis that closes the one before `start`."""
    depth = 1
    while depth:
        depth += {"(": 1, "{": 1, ")": -1, "}": -1}.get(s[start], 0)
        start += 1
    return start


def split(s):
    parts, depth, last = [], 0, 0
    for i, c in enumerate(s):
        depth += {"(": 1, "{": 1, ")": -1, "}": -1}.get(c, 0)
        if c == "," and depth == 0:
            parts.append(s[last:i])
            last = i + 1
    parts.append(s[last:])
    return [p.strip() for p in parts if p.strip()]


BOOL = {"false": False, "true": True, "0": False, "1": True}


def options(args):
    try:
        return literal_options(args)
    except (KeyError, ValueError, IndexError):
        return None


def literal_options(args):
    """(decompose, fold, gauge, approximate, ignore, block), or None when an argument is not a literal."""
    if args[0:1] and args[0].startswith("{"):
        given = dict(re.findall(r"\.(\w+)\s*=\s*([\w.]+)", args[0]))
        if not set(given) <= {"decompose_errors", "flatten_loops", "allow_gauge_detectors",
                              "approximate_disjoint_errors_threshold", "ignore_decomposition_failures",
                              "block_decomposition_from_introducing_remnant_edges"}:
            return None
        return (BOOL[given.get("decompose_errors", "false")], not BOOL[given.get("flatten_loops", "true")],
                BOOL[given.get("allow_gauge_detectors", "false")],
                float(given.get("approximate_disjoint_errors_threshold", 0)),
                BOOL[given.get("ignore_decomposition_failures", "false")],
                BOOL[given.get("block_decomposition_from_introducing_remnant_edges", "false")])
    if not args:
        return (False, False, False, 0.0, False, False)
    threshold = float(BOOL[args[3]]) if args[3] in ("false", "true") else float(args[3])
    return (BOOL[args[0]], BOOL[args[1]], BOOL[args[2]], threshold,
            BOOL[args[4]] if len(args) > 4 else False, BOOL[args[5]] if len(args) > 5 else False)


splitting = sys.argv[2:] == ["--decompose"]
counts = collections.Counter()
cases = []
tests = list(re.finditer(r"^TEST(?:_EACH_WORD_SIZE_W)?\(\s*ErrorAnalyzer,\s*(\w+)", text, re.M))
for n, test in enumerate(tests):
    name = test.group(1)
    body = text[test.end():tests[n + 1].start() if n + 1 < len(tests) else len(text)]
    k = 0
    for call in CALL.finditer(body):
        k += 1
        end = close(body, call.end())
        args = split(body[call.end():end - 1])
        circuit = re.fullmatch(r"Circuit\(\s*" + LITERAL + r"\s*\)", args[0])
        opts = options(args[1:])
        before = body[:call.start()].rstrip()
        after = body[end:].lstrip()
        if opts is not None and opts[0] != splitting:
            continue
        if not circuit or opts is None:
            counts["circuit or options not literal"] += 1
            continue
        circuit = strings[int(circuit.group(1))]
        model = r"\s*DetectorErrorModel\(\s*" + LITERAL + r"\s*\)"
        equal = re.match(r"," + model + r"\s*\)\s*;", after)
        approx = re.match(r"\.approx_equals\(" + model + r",\s*([\d.e-]+)\s*\)", after)
        if before.endswith("ASSERT_EQ(") and equal:
            cases.append((name, k, circuit, opts, strings[int(equal.group(1))], None))
        elif before.endswith("ASSERT_TRUE(") and approx:
            cases.append((name, k, circuit, opts, strings[int(approx.group(1))], approx.group(2)))
        elif re.search(r"ASSERT_(ANY_THROW|THROW)\(\s*\{$", before):
            cases.append((name, k, circuit, opts, None, None))
        else:
            counts["result not compared with a literal model"] += 1


def lit(s):
    assert '"#' not in s
    return f'r#"{s}"#'


out = ["""//! `error_analyzer.test.cc`, the cases written as a literal circuit and a literal model or a refusal.
//! Written by tools/gen_dem_tests.py; do not edit. Cases that build their circuit or model in code are not
//! here.

use crate::circuit::circuit::Circuit;
use crate::dem::detector_error_model::DetectorErrorModel;
use crate::gates::gates::GateDataMap;
use crate::simulators::error_analyzer::{ErrorAnalyzer, ErrorAnalyzerOptions};
use crate::util_bot::test_util::Runner;

fn analyse(circuit: &str, how: [bool; 5], threshold: f64) -> Result<DetectorErrorModel, String> {
    let gate_data = GateDataMap::new();
    let parsed = Circuit::from_text(&gate_data, circuit).unwrap();
    let options = ErrorAnalyzerOptions {
        decompose_errors: how[0],
        fold_loops: how[1],
        allow_gauge_detectors: how[2],
        ignore_decomposition_failures: how[3],
        block_decomposition_from_introducing_remnant_edges: how[4],
        approximate_disjoint_errors_threshold: threshold,
        ..ErrorAnalyzerOptions::default()
    };
    ErrorAnalyzer::circuit_to_detector_error_model(&gate_data, &parsed, options)
}

fn equal(got: Result<DetectorErrorModel, String>, want: &str) {
    assert_eq!(got.unwrap().text(), DetectorErrorModel::from_text(want).unwrap().text());
}

fn close(got: Result<DetectorErrorModel, String>, want: &str, atol: f64) {
    let got = got.unwrap();
    assert!(got.approx_equals(&DetectorErrorModel::from_text(want).unwrap(), atol), "{}", got.text());
}
"""]
for name, k, circuit, (decompose, fold, gauge, threshold, ignore, block), want, tol in cases:
    call = f"analyse({lit(circuit)}, [{', '.join(str(b).lower() for b in (decompose, fold, gauge, ignore, block))}], {float(threshold)!r})"
    if want is None:
        check = f"assert!({call}.is_err());"
    elif tol is None:
        check = f"equal({call}, {lit(want)});"
    else:
        check = f"close({call}, {lit(want)}, {float(tol)!r});"
    out.append(f'pub fn {name.lower()}_{k}(t: &mut Runner) {{\n    t.start("ErrorAnalyzer.{name} {k}");\n    {check}\n}}\n')
out.append("pub fn run(t: &mut Runner) {\n" + "".join(f"    {n.lower()}_{k}(t);\n" for n, k, *_ in cases) + "}\n")
print("\n".join(out), end="")
print(f"{len(tests)} tests in Stim's file; {len(cases)} cases written, from "
      f"{len({c[0] for c in cases})} tests; left out: {dict(counts)}", file=sys.stderr)
