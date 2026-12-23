# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Writes the tests of src/stim/gen from the hard-coded comparisons of Stim's gen_*.test.cc.

    python3 -I tools/gen_gen_tests.py third_party/stim src/stim/gen
"""
import pathlib
import re
import sys

STIM = pathlib.Path(sys.argv[1]) / "src/stim/gen"
OUT = pathlib.Path(sys.argv[2])

FUNCTIONS = {"gen_rep_code": "generate_rep_code_circuit", "gen_surface_code": "generate_surface_code_circuit",
             "gen_color_code": "generate_color_code_circuit"}

STATEMENT = re.compile(
    r'CircuitGenParameters params\((?P<new>[^;]*)\);'
    r'|params\.(?P<field>\w+) = (?P<value>[^;]*);'
    r'|(?:auto )?(?P<out>out2?) = (?P<gen>generate_\w+)\(params\);'
    r'|ASSERT_EQ\(\s*(?P<lo>out2?)\.layout_str\(\),(?P<layout>.*?)\);\n'
    r'|ASSERT_EQ\(\s*(?P<co>out2?)\.circuit\.str\(\),\s*Circuit\(R"CIRCUIT\((?P<circuit>.*?)\)CIRCUIT"\)\s*\.str\(\)\);',
    re.DOTALL)


def rust_string(text):
    assert '"###' not in text
    return f'r###"{text}"###'


for name, function in FUNCTIONS.items():
    source = (STIM / f"{name}.test.cc").read_text()
    blocks = re.findall(r"^TEST\((\w+), (\w+)\) \{\n(.*?)^\}\n", source, re.MULTILINE | re.DOTALL)
    body = []
    for suite, test, text in blocks:
        body.append(f'    t.start("{suite}.{test}");')
        body.append("    {")
        declared = set()
        asserted = 0
        for m in STATEMENT.finditer(text):
            if m["new"]:
                rounds, distance, task = [x.strip() for x in m["new"].split(",")]
                body.append(f"        let mut params = CircuitGenParameters::new({rounds}, {distance}, {task});")
            elif m["field"]:
                value = m["value"]
                if m["field"] == "task":
                    value += ".to_string()"
                body.append(f"        params.{m['field']} = {value};")
            elif m["out"]:
                body.append(f"        let {m['out']} = {m['gen']}(&data, &params).unwrap();")
            elif m["lo"]:
                pieces = re.findall(r'R"LAYOUT\((.*?)\)LAYOUT"|"((?:[^"\\]|\\.)*)"', m["layout"], re.DOTALL)
                layout = "".join(raw or plain.replace("\\n", "\n") for raw, plain in pieces)
                body.append(f"        assert!({m['lo']}.layout_str() == {rust_string(layout)});")
                asserted += 1
            else:
                body.append(f"        check(&data, &{m['co']}.circuit, {rust_string(m['circuit'])});")
                asserted += 1
        assert asserted == text.count("ASSERT_EQ("), (name, test, asserted)
        body.append("    }")
    out = f"""//! Written by `tools/gen_gen_tests.py` from Stim's `{name}.test.cc`. Do not edit.

#![dialect(Rust)]

use crate::circuit::circuit::Circuit;
use crate::gates::gates::GateDataMap;
use crate::r#gen::circuit_gen_params::CircuitGenParameters;
use crate::r#gen::{name}::{function};
use crate::util_bot::test_util::Runner;

/// The circuit's text is the text of the circuit written out.
fn check(data: &GateDataMap, circuit: &Circuit, expected: &str) {{
    assert!(circuit.str(data) == Circuit::from_text(data, expected).unwrap().str(data));
}}

pub fn run(t: &mut Runner) {{
    let data = GateDataMap::new();
""" + "\n".join(body) + "\n}\n"
    (OUT / f"{name}_test.rt").write_text(out)
