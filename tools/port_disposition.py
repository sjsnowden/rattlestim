# Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
"""Where each of Stim's functions is in the port, function by function.

`port_inventory.py` finds the Stim functions with no `fn` of the same name in the matching file, and the methods
`doc/stim.pyi` offers. This file says what became of each of them. A place is written "file:name", the file
relative to src/stim without `.rt`, and the script checks that it is there:

  file:name            a `fn name` in that file
  file:derive T Trait  the type T in that file derives Trait
  file:field name      a field (or constant) of that name
  file:arm GATE        `GateType::GATE` in that file (an arm of a `match`)
  lang:what            Rattle's own language or library does it; nothing to name
  none:why             not in the port on purpose (diagrams, Python only)
  port                 still to port

Several places are separated by commas. Whatever no line decides is "undecided" and the script fails."""
import glob
import os
import re

SRC = "src/stim"
DIAGRAM = "none:diagrams are not in the port; `diagram` is refused"
PY = "none:Python only"

_texts = {}


def text_of(stem):
    if stem not in _texts:
        try:
            _texts[stem] = open(f"{SRC}/{stem}.rt").read()
        except OSError:
            _texts[stem] = None
    return _texts[stem]


def derives(stem, type_name, trait):
    text = text_of(stem) or ""
    m = re.search(r"#\[derive\(([^)]*)\)\]\s*(?:#\[[^\]]*\]\s*)*(?:pub(?:\([a-z]+\))?\s+)?(?:struct|enum)\s+"
                  + type_name + r"\b", text)
    return bool(m) and trait in [t.strip() for t in m.group(1).split(",")]


def has_fn(stem, name):
    return bool(re.search(r"\bfn\s+(?:r#)?" + name + r"\b", text_of(stem) or ""))


def exists(place):
    if place == "port" or place.startswith(("lang:", "none:")):
        return True
    stem, _, what = place.partition(":")
    text = text_of(stem)
    if text is None:
        return False
    words = what.split()
    if words[0] == "derive":
        return derives(stem, words[1], words[2])
    if words[0] == "field":
        return bool(re.search(r"\b" + words[1] + r"\s*:", text))
    if words[0] == "arm":
        return bool(re.search(r"\bGateType::" + words[1] + r"\b", text))
    return has_fn(stem, what)


def normal(key):
    """ctags writes `operator +`; the tables may write it with or without the space."""
    return key.replace("operator ", "operator")


def table(block):
    """Lines `key = place[, place]`."""
    out = {}
    for line in block.strip().split("\n"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.rpartition(" = ")
        out[normal(key.strip())] = value.strip()
    return out


# Stim functions with no `fn` of their name. Keys are `stem:Class.name` as the inventory writes them.
NAMED = table("""
circuit/circuit:add_saturate = circuit/circuit_instruction:add_stats_to
circuit/circuit:mul_saturate = circuit/circuit_instruction:repeated
circuit/circuit:mono_extend = circuit/circuit:append
circuit/circuit:flattened_helper = port
circuit/circuit:fuse_data = circuit/circuit:try_fuse_last_two_ops
circuit/circuit:get_detector_coordinates_helper = circuit/circuit:detector_coordinates_helper
circuit/circuit:get_final_qubit_coords_helper = circuit/circuit:final_qubit_coords_helper
circuit/circuit:print_circuit = circuit/circuit:print
circuit/circuit:read_arbitrary_targets_into = circuit/circuit:circuit_read_single_operation
circuit/circuit:read_result_targets64_into = circuit/circuit:circuit_read_single_operation
circuit/circuit:Circuit.append_from_file = circuit/circuit:append_from_text
circuit/circuit:Circuit.from_file = port
circuit/circuit:Circuit.flattened = port
circuit/circuit:Circuit.inverse = circuit/circuit_inverse:circuit_inverse
circuit/circuit:Circuit.count_detectors = circuit/circuit:compute_stats
circuit/circuit:Circuit.count_measurements = circuit/circuit:compute_stats
circuit/circuit:Circuit.count_observables = circuit/circuit:compute_stats
circuit/circuit:Circuit.count_sweep_bits = circuit/circuit:compute_stats
circuit/circuit:Circuit.count_ticks = circuit/circuit:compute_stats
circuit/circuit:Circuit.max_lookback = circuit/circuit:compute_stats
circuit/circuit:Circuit.max_operation_property = circuit/circuit:compute_stats
circuit/circuit:Circuit.flat_count_operations = port
circuit/circuit:Circuit.approx_equals = port
circuit/circuit:Circuit.py_get_slice = port
circuit/circuit:Circuit.safe_append_ua = circuit/circuit:safe_append_u
circuit/circuit:Circuit.safe_insert = port
circuit/circuit:Circuit.safe_insert_repeat_block = port
circuit/circuit:Circuit.try_fuse_after = port
circuit/circuit:Circuit.without_tags = port
circuit/circuit:Circuit.operator = = circuit/circuit:derive Circuit Clone
circuit/circuit:Circuit.operator+ = circuit/circuit:append
circuit/circuit:Circuit.operator+= = circuit/circuit:append
circuit/circuit:Circuit.operator* = circuit/circuit:repeated
circuit/circuit:Circuit.operator*= = circuit/circuit:repeated
circuit/circuit_instruction:CircuitInstruction.approx_equals = port
circuit/circuit_instruction:CircuitInstruction.for_combined_target_groups = circuit/circuit_instruction:for_combined_target_groups
circuit/circuit_instruction:CircuitInstruction.operator== = circuit/circuit:derive Operation PartialEq
circuit/circuit_instruction:CircuitInstruction.operator!= = circuit/circuit:derive Operation PartialEq
dem/dem_instruction:DemInstruction.operator< = dem/dem_instruction:less_than
simulators/error_analyzer:ErrorEquivalenceClass.operator== = lang:the equality of the `(Vec<DemTarget>, String)` tuple that `ErrorKey` is
simulators/error_analyzer:ErrorEquivalenceClass.operator!= = lang:the equality of the `(Vec<DemTarget>, String)` tuple that `ErrorKey` is
simulators/error_analyzer:ErrorEquivalenceClass.operator< = lang:the order of the `(Vec<DemTarget>, String)` tuple that `ErrorKey` is
circuit/gate_decomposition:accumulate_next_obs_terms_to_pauli_string_helper = circuit/gate_decomposition:accumulate_next_obs_terms
circuit/gate_decomposition:decompose_spp_or_spp_dag_operation_helper = circuit/gate_decomposition:decompose_spp_or_spp_dag_operation
circuit/gate_target:read_inverted_target = circuit/gate_target:read_single_gate_target
circuit/gate_target:read_measurement_record_target = circuit/gate_target:read_bit_target
circuit/gate_target:read_sweep_bit_target = circuit/gate_target:read_bit_target
circuit/gate_target:read_raw_qubit_target = circuit/gate_target:read_uint24_t
circuit/gate_target:write_targets = circuit/gate_target:targets_str
circuit/gate_target:GateTarget.pauli_xz = circuit/gate_target:pauli_type
circuit/gate_target:GateTarget.rec_offset = circuit/gate_target:value
circuit/gate_target:GateTarget.repr = circuit/gate_target:repr
circuit/gate_target:GateTarget.str = circuit/gate_target:str
circuit/gate_target:GateTarget.operator! = circuit/gate_target:not
circuit/gate_target:GateTarget.write_succinct = port
cmd/command_help:generate_command_help_topics = cmd/command_help:help_for
cmd/command_help:generate_format_help_markdown = cmd/command_help:format_help
cmd/command_help:generate_gate_help_markdown = cmd/command_help:gate_help
cmd/command_help:to_upper_case = lang:str::to_ascii_uppercase
cmd/command_help:Acc.operator<< = cmd/command_help:put
cmd/command_sample:command_repl_help = cmd/command_help_data:command_repl_help
cmd/command_repl:command_repl = cmd/command_sample:command_repl
cmd/command_repl:command_repl_help = cmd/command_help_data:command_repl_help
dem/dem_instruction:DemInstruction.str = dem/dem_instruction:text
dem/dem_instruction:DemTarget.str = dem/dem_instruction:text
dem/detector_error_model:get_detector_coordinates_helper = port
dem/detector_error_model:DetectorErrorModel.get_detector_coordinates = port
dem/detector_error_model:DetectorErrorModel.append_from_file = dem/detector_error_model:append_from_text
dem/detector_error_model:DetectorErrorModel.from_file = port
dem/detector_error_model:DetectorErrorModel.iter_flatten_error_instructions_helper = dem/detector_error_model:iter_flatten_helper
dem/detector_error_model:DetectorErrorModel.str = dem/detector_error_model:text
dem/detector_error_model:DetectorErrorModel.operator = = dem/detector_error_model:derive DetectorErrorModel Clone
dem/detector_error_model:DetectorErrorModel.operator+ = dem/detector_error_model:add
dem/detector_error_model:DetectorErrorModel.operator+= = dem/detector_error_model:add_assign
dem/detector_error_model:DetectorErrorModel.operator* = dem/detector_error_model:mul
dem/detector_error_model:DetectorErrorModel.operator*= = dem/detector_error_model:mul_assign
dem/detector_error_model:DetectorErrorModel.py_get_slice = port
dem/detector_error_model:DetectorErrorModel.without_tags = port
gates/gates:_case_insensitive_mismatch = gates/gates:case_insensitive_mismatch
gates/gates:GateDataMap.operator[] = gates/gates:get
gates/gates:Gate.flows = port
gates/gates:Gate.tableau = port
gates/gates:Gate.unitary = port
gates/gates:Gate.operator== = gates/gate_type:derive GateType PartialEq
gates/gates:Gate.operator!= = gates/gate_type:derive GateType PartialEq
gen/gen_color_code:color_coord.operator+ = gen/gen_color_code:add
gen/gen_color_code:color_coord.operator- = gen/gen_color_code:add
gen/gen_color_code:color_coord.operator< = lang:the order of the `(i32, i32)` tuple that `Coord` is
gen/gen_color_code:color_coord.operator== = lang:equality of the `(i32, i32)` tuple that `Coord` is
gen/gen_surface_code:surface_coord.operator+ = gen/gen_surface_code:add
gen/gen_surface_code:surface_coord.operator- = gen/gen_surface_code:add
gen/gen_surface_code:surface_coord.operator< = lang:the order of the `(i32, i32)` tuple that `Coord` is
gen/gen_surface_code:surface_coord.operator== = lang:equality of the `(i32, i32)` tuple that `Coord` is
gen/gen_surface_code:_finish_surface_code_circuit = gen/gen_surface_code:finish_surface_code_circuit
gen/gen_surface_code:_generate_rotated_surface_code_circuit = gen/gen_surface_code:rotated_lattice
gen/gen_surface_code:_generate_unrotated_surface_code_circuit = gen/gen_surface_code:unrotated_lattice
io/measure_record_batch:MeasureRecordBatch.destructive_resize = io/measure_record_batch:new
io/measure_record_reader:MeasureRecordReaderFormat01.start_and_read_entire_record_helper = io/measure_record_reader:start_and_read_entire_record
io/measure_record_reader:MeasureRecordReaderFormatDets.start_and_read_entire_record_helper = io/measure_record_reader:start_and_read_entire_record
io/measure_record_reader:MeasureRecordReaderFormatHits.start_and_read_entire_record_helper = io/measure_record_reader:start_and_read_entire_record
io/measure_record_reader:MeasureRecordReaderFormatR8.start_and_read_entire_record_helper = io/measure_record_reader:start_and_read_entire_record
io/raii_file:RaiiFile.open = io/raii_file:create
io/stim_data_formats:format_name_to_enum_map = io/stim_data_formats:format_from_name
io/sparse_shot:SparseShot.operator== = io/sparse_shot:equals
io/sparse_shot:SparseShot.operator!= = io/sparse_shot:equals
mem/bit_ref:bit_ref.operator&= = mem/bit_ref:and_assign
mem/bit_ref:bit_ref.operator= = mem/bit_ref:set
mem/bit_ref:bit_ref.operator^= = mem/bit_ref:xor_assign
mem/bit_ref:bit_ref.operator bool = mem/bit_ref:get
mem/bit_ref:bit_ref.operator|= = mem/bit_ref:or_assign
mem/bit_ref:bit_ref.swap_with = port
mem/simd_bit_table:simd_bit_table.num_major_u8_padded = mem/simd_bit_table:num_major_bits_padded
mem/simd_bit_table:simd_bit_table.num_major_u16_padded = mem/simd_bit_table:num_major_bits_padded
mem/simd_bit_table:simd_bit_table.num_major_u32_padded = mem/simd_bit_table:num_major_bits_padded
mem/simd_bit_table:simd_bit_table.num_major_u64_padded = mem/simd_bit_table:num_major_bits_padded
mem/simd_bit_table:simd_bit_table.num_minor_u8_padded = mem/simd_bit_table:num_minor_bits_padded
mem/simd_bit_table:simd_bit_table.num_minor_u16_padded = mem/simd_bit_table:num_minor_bits_padded
mem/simd_bit_table:simd_bit_table.num_minor_u32_padded = mem/simd_bit_table:num_minor_bits_padded
mem/simd_bit_table:simd_bit_table.num_minor_u64_padded = mem/simd_bit_table:num_minor_bits_padded
mem/simd_bit_table:simd_bit_table.operator[] = mem/simd_bit_table:row,mem/simd_bit_table:row_mut
mem/simd_bit_table:simd_bit_table.operator== = mem/simd_bit_table:equals
mem/simd_bit_table:simd_bit_table.operator!= = mem/simd_bit_table:equals
mem/simd_bits:malloc_aligned_padded_zeroed = mem/simd_bits:new
mem/simd_bits:operator& = mem/simd_bits:and
mem/simd_bits:operator^ = mem/simd_bits:xor
mem/simd_bits:operator| = mem/simd_bits:or
mem/simd_bits:simd_bits.for_each_set_bit = mem/simd_bits_range_ref:for_each_set_bit
mem/simd_bits:simd_bits.num_u16_padded = mem/simd_bits:num_u64_padded
mem/simd_bits:simd_bits.num_u32_padded = mem/simd_bits:num_u64_padded
mem/simd_bits:simd_bits.operator&= = mem/simd_bits:and_assign
mem/simd_bits:simd_bits.operator+= = mem/simd_bits:add_assign
mem/simd_bits:simd_bits.operator-= = mem/simd_bits:sub_assign
mem/simd_bits:simd_bits.operator<<= = mem/simd_bits:shl_assign
mem/simd_bits:simd_bits.operator>>= = mem/simd_bits:shr_assign
mem/simd_bits:simd_bits.operator^= = mem/simd_bits:xor_assign
mem/simd_bits:simd_bits.operator|= = mem/simd_bits:or_assign
mem/simd_bits:simd_bits.operator = = mem/simd_bits:derive SimdBits Clone
mem/simd_bits:simd_bits.operator[] = mem/simd_bits:get
mem/simd_bits:simd_bits.operator== = mem/simd_bits:equals
mem/simd_bits:simd_bits.operator!= = mem/simd_bits:equals
mem/simd_bits:simd_bits.operator< = mem/simd_bits:less_than
mem/simd_bits:simd_bits.operator simd_bits_range_ref<W> = mem/simd_bits:word_range_mut
mem/simd_bits:simd_bits.operator const simd_bits_range_ref<W> = mem/simd_bits:word_range_ref
mem/simd_bits:simd_bits.str = mem/simd_bits:to_string
mem/simd_bits_range_ref:min_bits_to_num_bits_padded = mem/simd_word:min_bits_to_num_bits_padded
mem/simd_bits_range_ref:min_bits_to_num_simd_words = mem/simd_word:min_bits_to_num_simd_words
mem/simd_bits_range_ref:simd_bits_range_ref.for_each_word = mem/simd_bits_range_ref:xor_assign
mem/simd_bits_range_ref:simd_bits_range_ref.num_bits_padded = mem/simd_bits:num_bits_padded
mem/simd_bits_range_ref:simd_bits_range_ref.num_u8_padded = mem/simd_bits:num_u8_padded
mem/simd_bits_range_ref:simd_bits_range_ref.num_u16_padded = mem/simd_bits:num_u64_padded
mem/simd_bits_range_ref:simd_bits_range_ref.num_u32_padded = mem/simd_bits:num_u64_padded
mem/simd_bits_range_ref:simd_bits_range_ref.num_u64_padded = mem/simd_bits:num_u64_padded
mem/simd_bits_range_ref:simd_bits_range_ref.operator&= = mem/simd_bits_range_ref:and_assign
mem/simd_bits_range_ref:simd_bits_range_ref.operator+= = mem/simd_bits_range_ref:add_assign
mem/simd_bits_range_ref:simd_bits_range_ref.operator-= = mem/simd_bits_range_ref:sub_assign
mem/simd_bits_range_ref:simd_bits_range_ref.operator<<= = mem/simd_bits_range_ref:shl_assign
mem/simd_bits_range_ref:simd_bits_range_ref.operator>>= = mem/simd_bits_range_ref:shr_assign
mem/simd_bits_range_ref:simd_bits_range_ref.operator^= = mem/simd_bits_range_ref:xor_assign
mem/simd_bits_range_ref:simd_bits_range_ref.operator|= = mem/simd_bits_range_ref:or_assign
mem/simd_bits_range_ref:simd_bits_range_ref.operator = = mem/simd_bits_range_ref:assign
mem/simd_bits_range_ref:simd_bits_range_ref.operator[] = mem/simd_bits_range_ref:get
mem/simd_bits_range_ref:simd_bits_range_ref.operator== = mem/simd_bits_range_ref:equals
mem/simd_bits_range_ref:simd_bits_range_ref.operator!= = mem/simd_bits_range_ref:equals
mem/simd_bits_range_ref:simd_bits_range_ref.prefix_ref = mem/simd_bits:prefix_ref
mem/simd_bits_range_ref:simd_bits_range_ref.word_range_ref = mem/simd_bits:word_range_ref
mem/simd_bits_range_ref:simd_bits_range_ref.str = mem/simd_bits_range_ref:to_string
mem/sparse_xor_vec:xor_item_into_sorted_vec = mem/sparse_xor_vec:xor_item
mem/sparse_xor_vec:xor_merge_sort_temp_buffer_callback = mem/sparse_xor_vec:xor_merge_sort
mem/sparse_xor_vec:SparseXorVec.set_to_xor_merge_sort = mem/sparse_xor_vec:inplace_xor_sort
mem/sparse_xor_vec:SparseXorVec.begin = lang:`iter` of the `Vec` that holds the items
mem/sparse_xor_vec:SparseXorVec.end = lang:`iter` of the `Vec` that holds the items
mem/sparse_xor_vec:SparseXorVec.size = mem/sparse_xor_vec:len
mem/sparse_xor_vec:SparseXorVec.empty = mem/sparse_xor_vec:is_empty
mem/sparse_xor_vec:SparseXorVec.check_invariants = port
mem/sparse_xor_vec:SparseXorVec.str = port
mem/sparse_xor_vec:SparseXorVec.operator^ = mem/sparse_xor_vec:xor_sorted_items
mem/sparse_xor_vec:SparseXorVec.operator^= = mem/sparse_xor_vec:xor_sorted_items
search/graphlike/search_state:hash_combine = search/graphlike/search_state:search_state_hash
search/graphlike/search_state:SearchStateHash.operator() = search/graphlike/search_state:search_state_hash
search/sat/wcnf:BoolRef.False = search/sat/wcnf:constant_false
search/sat/wcnf:BoolRef.True = search/sat/wcnf:not
search/sat/wcnf:BoolRef.operator~ = search/sat/wcnf:not
search/sat/wcnf:Clause.add_var = search/sat/wcnf:add_clause
simulators/dem_sampler:DemSampler.set_min_stripes = simulators/dem_sampler:new
simulators/error_analyzer:comma_sep_workaround = simulators/error_analyzer:gauge_message
simulators/error_analyzer:inplace_xor_tail = simulators/error_analyzer:xored
simulators/error_analyzer:ErrorAnalyzer.add_error_in_sorted_jagged_tail = simulators/error_analyzer:add_error
simulators/error_analyzer:ErrorAnalyzer.add_xored_error = simulators/error_analyzer:add_error
simulators/error_analyzer:ErrorAnalyzer.mono_dedupe_store = simulators/error_analyzer:add_error
simulators/error_analyzer:ErrorAnalyzer.mono_dedupe_store_tail = simulators/error_analyzer:add_error
simulators/error_analyzer:ErrorAnalyzer.operator = = lang:moving or cloning the value
simulators/error_matcher:ErrorMatcher.resolve_paulis_into = simulators/error_matcher:resolve_paulis
simulators/force_streaming:should_use_streaming_because_bit_count_is_too_large_to_store = simulators/frame_simulator_util:should_use_streaming_because_bit_count_is_too_large_to_store
simulators/frame_simulator:FrameSimulator.configure_for = simulators/frame_simulator:new
simulators/frame_simulator:FrameSimulator.safe_do_circuit = simulators/frame_simulator:do_circuit
simulators/frame_simulator:FrameSimulator.xor_control_bit_into = simulators/frame_simulator:xor_control_bit_into_x,simulators/frame_simulator:xor_control_bit_into_z
simulators/frame_simulator:FrameSimulator.get_frame = port
simulators/frame_simulator:FrameSimulator.set_frame = port
simulators/frame_simulator_util:rerun_frame_sim_in_memory_and_write_dets_to_disk = simulators/frame_simulator_util:sample_batch_detection_events_writing_results_to_disk
simulators/frame_simulator_util:rerun_frame_sim_in_memory_and_write_measurements_to_disk = simulators/frame_simulator_util:sample_batch_measurements_writing_results_to_disk
simulators/frame_simulator_util:rerun_frame_sim_while_streaming_measurements_to_disk = simulators/frame_simulator_util:sample_batch_measurements_writing_results_to_disk
simulators/graph_simulator:GraphSimulator.str = port
simulators/matched_error:print_circuit_error_loc_indent = simulators/matched_error:write_indented
simulators/matched_error:print_pauli_product = simulators/matched_error:pauli_product_str
simulators/matched_error:vec_less_than = simulators/matched_error:less_than
simulators/measurements_to_detection_events:stream_measurements_to_detection_events_helper = simulators/measurements_to_detection_events:stream_measurements_to_detection_events
simulators/sparse_rev_frame_tracker:_det_vec_is_equal_to_after_shift = simulators/sparse_rev_frame_tracker:equal_after_shift
simulators/sparse_rev_frame_tracker:_rec_to_det_is_equal_to_after_shift = simulators/sparse_rev_frame_tracker:all_equal_after_shift
simulators/sparse_rev_frame_tracker:_vec_to_det_is_equal_to_after_shift = simulators/sparse_rev_frame_tracker:all_equal_after_shift
simulators/sparse_rev_frame_tracker:SparseUnsignedRevFrameTracker.handle_gauge = simulators/sparse_rev_frame_tracker:record_anticommutations
simulators/sparse_rev_frame_tracker:SparseUnsignedRevFrameTracker.handle_xor_gauge = simulators/sparse_rev_frame_tracker:record_anticommutations
simulators/sparse_rev_frame_tracker:SparseUnsignedRevFrameTracker.undo_I = simulators/sparse_rev_frame_tracker:arm I
simulators/sparse_rev_frame_tracker:SparseUnsignedRevFrameTracker.undo_MXX_disjoint_segment = simulators/sparse_rev_frame_tracker:undo_disjoint_segment
simulators/sparse_rev_frame_tracker:SparseUnsignedRevFrameTracker.undo_MYY_disjoint_segment = simulators/sparse_rev_frame_tracker:undo_disjoint_segment
simulators/sparse_rev_frame_tracker:SparseUnsignedRevFrameTracker.undo_MZZ_disjoint_segment = simulators/sparse_rev_frame_tracker:undo_disjoint_segment
simulators/sparse_rev_frame_tracker:SparseUnsignedRevFrameTracker.current_error_sensitivity_for = port
simulators/sparse_rev_frame_tracker:SparseUnsignedRevFrameTracker.str = port
simulators/sparse_rev_frame_tracker:SparseUnsignedRevFrameTracker.undo_tableau = port
simulators/sparse_rev_frame_tracker:SparseUnsignedRevFrameTracker.operator== = simulators/sparse_rev_frame_tracker:equals
simulators/sparse_rev_frame_tracker:SparseUnsignedRevFrameTracker.operator!= = simulators/sparse_rev_frame_tracker:equals
simulators/tableau_simulator:perform_pauli_errors_via_correlated_errors = simulators/tableau_simulator:pauli_channel
simulators/vector_simulator:mat_vec_mul = simulators/vector_simulator:apply
stabilizers/clifford_string:operator* = stabilizers/clifford_string:mul
stabilizers/clifford_string:CliffordString.operator* = stabilizers/clifford_string:mul
stabilizers/clifford_string:CliffordString.operator*= = stabilizers/clifford_string:mul_assign
stabilizers/clifford_string:CliffordString.operator+ = stabilizers/clifford_string:concat
stabilizers/clifford_string:CliffordString.operator+= = stabilizers/clifford_string:concat
stabilizers/clifford_string:CliffordString.operator== = stabilizers/clifford_string:equals
stabilizers/clifford_string:CliffordString.operator!= = stabilizers/clifford_string:equals
stabilizers/flex_pauli_string:parse_size_of_pauli_string_shorthand_if_sparse = stabilizers/flex_pauli_string:sparse_size_of
stabilizers/flex_pauli_string:FlexPauliString.operator* = stabilizers/flex_pauli_string:mul_assign
stabilizers/flex_pauli_string:FlexPauliString.operator*= = stabilizers/flex_pauli_string:mul_assign,stabilizers/flex_pauli_string:scale_assign
stabilizers/flex_pauli_string:FlexPauliString.operator+ = stabilizers/flex_pauli_string:concat_assign
stabilizers/flex_pauli_string:FlexPauliString.operator+= = stabilizers/flex_pauli_string:concat_assign
stabilizers/flex_pauli_string:FlexPauliString.operator/ = stabilizers/flex_pauli_string:divide_assign
stabilizers/flex_pauli_string:FlexPauliString.operator/= = stabilizers/flex_pauli_string:divide_assign
stabilizers/flex_pauli_string:FlexPauliString.operator== = stabilizers/flex_pauli_string:equals
stabilizers/flex_pauli_string:FlexPauliString.operator!= = stabilizers/flex_pauli_string:equals
stabilizers/flow:Flow.operator* = stabilizers/flow:mul
stabilizers/flow:Flow.operator== = stabilizers/flow:equals
stabilizers/flow:Flow.operator!= = stabilizers/flow:equals
stabilizers/flow:Flow.operator< = stabilizers/flow:less_than
stabilizers/pauli_string:PauliString.operator = = stabilizers/pauli_string:from_view
stabilizers/pauli_string:PauliString.operator PauliStringRef<W> = stabilizers/pauli_string:ref_mut
stabilizers/pauli_string:PauliString.operator const PauliStringRef<W> = stabilizers/pauli_string:view
stabilizers/pauli_string:PauliString.ref = stabilizers/pauli_string:ref_mut
stabilizers/pauli_string:PauliString.operator== = stabilizers/pauli_string:equals
stabilizers/pauli_string:PauliString.operator!= = stabilizers/pauli_string:equals
stabilizers/pauli_string:PauliString.operator< = stabilizers/pauli_string:less_than
stabilizers/pauli_string_ref:PauliStringRef.operator*= = stabilizers/pauli_string_ref:mul_assign
stabilizers/pauli_string_ref:PauliStringRef.operator = = stabilizers/pauli_string_ref:assign
stabilizers/pauli_string_ref:PauliStringRef.operator== = stabilizers/pauli_string_ref:equals
stabilizers/pauli_string_ref:PauliStringRef.operator!= = stabilizers/pauli_string_ref:equals
stabilizers/pauli_string_ref:PauliStringRef.operator< = stabilizers/pauli_string_ref:less_than
stabilizers/pauli_string_ref:PauliStringRef.after = stabilizers/pauli_string_ref:after_circuit,stabilizers/pauli_string_ref:after_instruction
stabilizers/pauli_string_ref:PauliStringRef.before = stabilizers/pauli_string_ref:before_circuit,stabilizers/pauli_string_ref:before_instruction
stabilizers/pauli_string_ref:PauliStringRef.do_tableau = stabilizers/tableau:do_tableau
stabilizers/pauli_string_ref:PauliStringRef.str = stabilizers/pauli_string_ref:text
stabilizers/tableau:truncated_bits_equals = stabilizers/tableau:equals
stabilizers/tableau:truncated_tableau_equals = stabilizers/tableau:equals
stabilizers/tableau:Tableau.operator() = stabilizers/tableau:eval
stabilizers/tableau:Tableau.operator+ = stabilizers/tableau:add
stabilizers/tableau:Tableau.operator+= = stabilizers/tableau:add_assign
stabilizers/tableau:Tableau.operator== = stabilizers/tableau:equals
stabilizers/tableau:Tableau.operator!= = stabilizers/tableau:equals
stabilizers/tableau:TableauHalf.operator[] = stabilizers/tableau:row
stabilizers/tableau_iter:TableauIterator.constraints_for_pauli_iterator = stabilizers/tableau_iter:restart_iter
stabilizers/tableau_iter:TableauIterator.operator = = stabilizers/tableau_iter:derive TableauIterator Clone
stabilizers/tableau_specialized_prepend:operator*= = stabilizers/tableau:mul_then_swap
util_bot/arg_parse:find_open_file_argument = cmd/command_io:read_path_or_stdin
util_bot/arg_parse:find_output_stream_argument = cmd/command_io:new
util_bot/arg_parse:split_view = stabilizers/flow:split_on
util_bot/arg_parse:parse_exact_double_from_null_terminated = util_bot/arg_parse:strtof
util_bot/arg_parse:parse_exact_double_from_string = util_bot/arg_parse:strtof
util_bot/arg_parse:parse_exact_uint64_t_from_string = util_bot/arg_parse:parse_int64
util_bot/arg_parse:try_parse_exact_uint64_t_from_string = util_bot/arg_parse:parse_int64
util_bot/arg_parse:write_indented = cmd/command_help:write_indented
util_bot/arg_parse:ostream_else_cout.stream = cmd/command_io:new
util_bot/arg_parse:SubCommandHelp.write_help = cmd/command_help:str_help
util_bot/arg_parse:SubCommandHelp.str_help = cmd/command_help:str_help
util_bot/probability_util:externally_seeded_rng = cmd/command_sample:optionally_seeded_rng
util_bot/probability_util:optionally_seeded_rng = cmd/command_sample:optionally_seeded_rng
util_bot/probability_util:sample_hit_indices = util_bot/probability_util:for_samples
util_bot/str_util:comma_sep = port
util_bot/str_util:CommaSep.str = util_bot/str_util:comma_sep
util_bot/str_util:operator<< = util_bot/str_util:comma_sep
util_top/circuit_flow_generators:CircuitFlowGeneratorSolver.rows_with = util_top/circuit_flow_generators:rows_with_term
util_top/circuit_inverse_qec:CircuitFlowReverser.build_and_move_final_inverted_circuit = util_top/circuit_inverse_qec:circuit_inverse_qec
util_top/circuit_inverse_qec:CircuitFlowReverser.do_feedback_capable_instruction = util_top/circuit_inverse_qec:do_instruction
util_top/circuit_inverse_qec:CircuitFlowReverser.recompute_active_terms = util_top/circuit_inverse_qec:active_terms
util_top/circuit_inverse_qec:CircuitFlowReverser.xor_flow_ends_into_tracker = util_top/circuit_inverse_qec:build_inverted_flows,util_top/circuit_inverse_qec:xor_pauli_string_into_tracker
util_top/circuit_inverse_qec:CircuitFlowReverser.xor_flow_starts_into_tracker = util_top/circuit_inverse_qec:build_inverted_flows,util_top/circuit_inverse_qec:xor_pauli_string_into_tracker
util_top/circuit_inverse_qec:CircuitFlowReverser.xor_pauli_string_into_tracker_as_target = util_top/circuit_inverse_qec:xor_pauli_string_into_tracker
util_top/export_crumble_url:write_crumble_name_with_args = util_top/export_crumble_url:write_name_with_args
util_top/has_flow:_pauli_string_controlled_not = util_top/has_flow:pauli_string_controlled_not
util_top/has_flow:_sample_if_noiseless_circuit_has_stabilizer_flow = util_top/has_flow:sample_if_noiseless_circuit_has_stabilizer_flow
util_top/reference_sample_tree:ReferenceSampleTree.empty = util_top/reference_sample_tree:is_empty
util_top/reference_sample_tree:ReferenceSampleTree.operator[] = util_top/reference_sample_tree:bit
util_top/transform_without_feedback:WithoutFeedbackHelper.anticommuting_sensitivity_at = util_top/transform_without_feedback:undo_gate
""")


def by_rule(stem, cls, name):
    """The families, each still checked function by function against the port's text."""
    op = name.replace("operator ", "").replace("operator", "") if name.startswith("operator") else None
    if stem == "cmd/command_diagram":
        return DIAGRAM
    if name.endswith("_help") and stem.startswith("cmd/"):
        return f"cmd/command_help_data:{name}"
    if stem.startswith("mem/bitword"):
        if name in ("popcount", "shifted", "inplace_transpose_square", "not_zero"):
            return f"mem/simd_word:{name}"
        if name == "inplace_transpose_block_pass_64_and_128":
            return "mem/simd_word:transpose_four_lanes"
        if name == "inplace_transpose_block_pass64":
            # The exchange of whole lanes, for words of two.
            return "mem/simd_word:inplace_transpose_square"
        if name == "inplace_transpose_block_pass":
            return "mem/simd_word:transpose_two_passes"
        if name.startswith("tile"):
            return "mem/simd_util:tile64_helper"
        return "lang:`core::simd::Simd`, which the port's word is, has its operators, casts and memory"
    if stem.startswith(("mem/fixed_cap_vector", "mem/monotonic_buffer", "mem/span_ref")):
        return "lang:`Vec` and slices replace the whole container"
    if stem == "stabilizers/tableau_specialized_prepend" and name.startswith("prepend_"):
        return f"stabilizers/tableau:{name}"
    if stem == "gates/gates" and name.startswith("add_gate_data_"):
        return f"gates/{name[len('add_'):]}:{name}"
    if stem.startswith("simulators/"):
        arm = re.match(r"(?:do|undo)_(.*?)(_disjoint_controls_segment)?$", name)
        if arm and cls in ("FrameSimulator", "ErrorAnalyzer"):
            file = stem
            # The port calls `CORRELATED_ERROR` by its short name, and the analyzer hands the unitary gates to
            # the tracker.
            gate = "E" if arm.group(1) == "CORRELATED_ERROR" else arm.group(1)
            found = f"{file}:arm {gate}"
            if exists(found):
                return found
            tracker = "simulators/sparse_rev_frame_tracker"
            if cls == "ErrorAnalyzer" and has_fn(tracker, f"undo_{gate.lower()}"):
                return f"{file}:undo_gate,{tracker}:undo_{gate.lower()}"
            return "port"
    if op == "<<":
        for n in ("str", "text", "write_indented", "show"):
            if has_fn(stem, n):
                return f"{stem}:{n}"
        if cls and derives(stem, cls, "Debug"):
            return f"{stem}:derive {cls} Debug"
        return "lang:no `fn` of that name; nothing outside Stim's tests prints this type"
    if op in ("==", "!=", "<"):
        trait = "PartialOrd" if op == "<" else "PartialEq"
        types = [cls] if cls else []
        for t in types:
            if derives(stem, t, trait):
                return f"{stem}:derive {t} {trait}"
        for n in (("less_than", "cmp") if op == "<" else ("equals", "eq")):
            if has_fn(stem, n):
                return f"{stem}:{n}"
        return "port"
    return None


def decide(stem, cls, name):
    key = f"{stem}:{cls + '.' if cls else ''}{name}"
    if normal(key) in NAMED:
        return NAMED[normal(key)]
    return by_rule(stem, cls, name)


# ---------------------------------------------------------------- what `doc/stim.pyi` offers

PYI_CLASSES = ["Circuit", "CircuitErrorLocation", "CircuitErrorLocationStackFrame", "CircuitInstruction",
               "CircuitRepeatBlock", "CircuitTargetsInsideInstruction", "CliffordString", "CompiledDemSampler",
               "CompiledDetectorSampler", "CompiledMeasurementSampler", "CompiledMeasurementsToDetectionEventsConverter",
               "DemInstruction", "DemRepeatBlock", "DemTarget", "DemTargetWithCoords", "DetectorErrorModel",
               "ExplainedError", "FlipSimulator", "FlippedMeasurement", "Flow", "GateData", "GateTarget",
               "GateTargetWithCoords", "PauliString", "PauliStringIterator", "Tableau", "TableauIterator",
               "TableauSimulator", ""]

# `Class.method = place`. `__init__`, `__repr__`, `diagram` and the NumPy and pickling forms are decided by rule.
PYI = table("""
Circuit.__add__ = circuit/circuit:append
Circuit.__iadd__ = circuit/circuit:append
Circuit.__mul__ = circuit/circuit:repeated
Circuit.__rmul__ = circuit/circuit:repeated
Circuit.__imul__ = circuit/circuit:repeated
Circuit.__eq__ = circuit/circuit:equals
Circuit.__ne__ = circuit/circuit:equals
Circuit.__str__ = circuit/circuit:str
Circuit.__len__ = circuit/circuit:field operations
Circuit.__getitem__ = circuit/circuit:py_get_slice
Circuit.append = circuit/circuit:safe_append,circuit/circuit:append_repeat_block,circuit/circuit:append
Circuit.append_operation = circuit/circuit:safe_append
Circuit.append_from_stim_program_text = circuit/circuit:append_from_text
Circuit.approx_equals = circuit/circuit:approx_equals
Circuit.clear = circuit/circuit:clear
Circuit.compile_detector_sampler = simulators/frame_simulator_util:sample_batch_detection_events
Circuit.compile_m2d_converter = simulators/measurements_to_detection_events:measurements_to_detection_events
Circuit.compile_sampler = simulators/frame_simulator_util:sample_batch_measurements
Circuit.copy = circuit/circuit:derive Circuit Clone
Circuit.count_determined_measurements = util_top/count_determined_measurements:count_determined_measurements
Circuit.decomposed = util_top/simplified_circuit:simplified_circuit
Circuit.detecting_regions = util_top/circuit_to_detecting_regions:circuit_to_detecting_regions
Circuit.detector_error_model = util_top/circuit_to_dem:circuit_to_dem
Circuit.explain_detector_error_model_errors = simulators/error_matcher:explain_errors_from_circuit
Circuit.flattened = circuit/circuit:flattened
Circuit.flattened_operations = circuit/circuit:for_each_operation
Circuit.flow_generators = util_top/circuit_flow_generators:circuit_flow_generators
Circuit.from_file = circuit/circuit:from_file
Circuit.generated = cmd/command_gen:generate_circuit
Circuit.get_detector_coordinates = circuit/circuit:get_detector_coordinates
Circuit.get_final_qubit_coordinates = circuit/circuit:get_final_qubit_coords
Circuit.has_all_flows = util_top/has_flow:sample_if_circuit_has_stabilizer_flows,util_top/has_flow:check_if_circuit_has_unsigned_stabilizer_flows
Circuit.has_flow = util_top/has_flow:sample_if_circuit_has_stabilizer_flows
Circuit.insert = circuit/circuit:safe_insert,circuit/circuit:safe_insert_circuit,circuit/circuit:safe_insert_repeat_block
Circuit.inverse = circuit/circuit_inverse:circuit_inverse
Circuit.likeliest_error_sat_problem = search/sat/wcnf:likeliest_error_sat_problem
Circuit.missing_detectors = util_top/missing_detectors:missing_detectors
Circuit.num_detectors = circuit/circuit:compute_stats
Circuit.num_measurements = circuit/circuit:compute_stats
Circuit.num_observables = circuit/circuit:compute_stats
Circuit.num_qubits = circuit/circuit:count_qubits
Circuit.num_sweep_bits = circuit/circuit:compute_stats
Circuit.num_ticks = circuit/circuit:compute_stats
Circuit.pop = circuit/circuit:pop
Circuit.reference_detector_and_observable_signs = cmd/command_sample:reference_detector_and_observable_signs
Circuit.reference_sample = cmd/command_sample:reference_sample
Circuit.search_for_undetectable_logical_errors = search/hyper/algo:find_undetectable_logical_error
Circuit.shortest_error_sat_problem = search/sat/wcnf:shortest_error_sat_problem
Circuit.shortest_graphlike_error = search/graphlike/algo:shortest_graphlike_undetectable_logical_error
Circuit.solve_flow_measurements = util_top/circuit_flow_generators:solve_for_flow_measurements
Circuit.time_reversed_for_flows = util_top/circuit_inverse_qec:circuit_inverse_qec
Circuit.to_crumble_url = util_top/export_crumble_url:export_crumble_url
Circuit.to_file = circuit/circuit:to_file
Circuit.to_qasm = util_top/export_qasm:export_open_qasm
Circuit.to_quirk_url = util_top/export_quirk_url:export_quirk_url
Circuit.to_tableau = util_top/circuit_vs_tableau:circuit_to_tableau
Circuit.with_inlined_feedback = util_top/transform_without_feedback:circuit_with_inlined_feedback
Circuit.without_noise = circuit/circuit:without_noise
Circuit.without_tags = circuit/circuit:without_tags
CircuitErrorLocation.flipped_measurement = simulators/matched_error:field flipped_measurement
CircuitErrorLocation.flipped_pauli_product = simulators/matched_error:field flipped_pauli_product
CircuitErrorLocation.instruction_targets = simulators/matched_error:field instruction_targets
CircuitErrorLocation.noise_tag = simulators/matched_error:field noise_tag
CircuitErrorLocation.stack_frames = simulators/matched_error:field stack_frames
CircuitErrorLocation.tick_offset = simulators/matched_error:field tick_offset
CircuitErrorLocationStackFrame.instruction_offset = simulators/matched_error:field instruction_offset
CircuitErrorLocationStackFrame.instruction_repetitions_arg = simulators/matched_error:field instruction_repetitions_arg
CircuitErrorLocationStackFrame.iteration_index = simulators/matched_error:field iteration_index
CircuitInstruction.__eq__ = circuit/circuit:derive Operation PartialEq
CircuitInstruction.__ne__ = circuit/circuit:derive Operation PartialEq
CircuitInstruction.__str__ = circuit/circuit_instruction:str
CircuitInstruction.gate_args_copy = circuit/circuit:field args
CircuitInstruction.name = gates/gates:field name
CircuitInstruction.num_measurements = circuit/circuit_instruction:count_measurement_results
CircuitInstruction.tag = circuit/circuit:field tag
CircuitInstruction.target_groups = circuit/circuit_instruction:target_groups
CircuitInstruction.targets_copy = circuit/circuit:field targets
CircuitRepeatBlock.__eq__ = circuit/circuit:equals
CircuitRepeatBlock.__ne__ = circuit/circuit:equals
CircuitRepeatBlock.body_copy = circuit/circuit_instruction:repeat_block_body
CircuitRepeatBlock.name = gates/gates:field name
CircuitRepeatBlock.num_measurements = circuit/circuit_instruction:count_measurement_results
CircuitRepeatBlock.repeat_count = circuit/circuit_instruction:repeat_block_rep_count
CircuitRepeatBlock.tag = circuit/circuit:field tag
CircuitTargetsInsideInstruction.args = simulators/matched_error:field args
CircuitTargetsInsideInstruction.gate = simulators/matched_error:field gate_type
CircuitTargetsInsideInstruction.tag = simulators/matched_error:field noise_tag,simulators/matched_error:field gate_tag
CircuitTargetsInsideInstruction.target_range_end = simulators/matched_error:field target_range_end
CircuitTargetsInsideInstruction.target_range_start = simulators/matched_error:field target_range_start
CircuitTargetsInsideInstruction.targets_in_range = simulators/matched_error:field targets_in_range
CliffordString.__add__ = stabilizers/clifford_string:concat
CliffordString.__iadd__ = stabilizers/clifford_string:concat
CliffordString.__mul__ = stabilizers/clifford_string:mul,stabilizers/clifford_string:repeat
CliffordString.__rmul__ = stabilizers/clifford_string:mul,stabilizers/clifford_string:repeat
CliffordString.__imul__ = stabilizers/clifford_string:mul_assign,stabilizers/clifford_string:repeat
CliffordString.__pow__ = stabilizers/clifford_string:ipow
CliffordString.__ipow__ = stabilizers/clifford_string:ipow
CliffordString.__eq__ = stabilizers/clifford_string:equals
CliffordString.__ne__ = stabilizers/clifford_string:equals
CliffordString.__str__ = stabilizers/clifford_string:py_str
CliffordString.__len__ = stabilizers/clifford_string:field num_qubits
CliffordString.__getitem__ = stabilizers/clifford_string:py_get_slice,stabilizers/clifford_string:gate_at
CliffordString.__setitem__ = stabilizers/clifford_string:set_gate_at
CliffordString.all_cliffords_string = stabilizers/clifford_string:all_cliffords_string
CliffordString.copy = stabilizers/clifford_string:derive CliffordString Clone
CliffordString.random = stabilizers/clifford_string:random
CliffordString.x_outputs = stabilizers/clifford_string:x_outputs
CliffordString.y_outputs = stabilizers/clifford_string:y_outputs_and_signs
CliffordString.z_outputs = stabilizers/clifford_string:z_outputs
CompiledDemSampler.sample = simulators/dem_sampler:resample_shots
CompiledDemSampler.sample_write = simulators/dem_sampler:sample_write
CompiledDetectorSampler.sample = simulators/frame_simulator_util:sample_batch_detection_events
CompiledDetectorSampler.sample_bit_packed = simulators/frame_simulator_util:sample_batch_detection_events
CompiledDetectorSampler.sample_write = simulators/frame_simulator_util:sample_batch_detection_events_writing_results_to_disk
CompiledMeasurementSampler.sample = simulators/frame_simulator_util:sample_batch_measurements
CompiledMeasurementSampler.sample_bit_packed = simulators/frame_simulator_util:sample_batch_measurements
CompiledMeasurementSampler.sample_write = simulators/frame_simulator_util:sample_batch_measurements_writing_results_to_disk
CompiledMeasurementsToDetectionEventsConverter.convert = simulators/measurements_to_detection_events:measurements_to_detection_events
CompiledMeasurementsToDetectionEventsConverter.convert_file = simulators/measurements_to_detection_events:stream_measurements_to_detection_events
DemInstruction.__eq__ = dem/dem_instruction:equals
DemInstruction.__ne__ = dem/dem_instruction:equals
DemInstruction.__str__ = dem/dem_instruction:text
DemInstruction.args_copy = dem/detector_error_model:field args
DemInstruction.tag = dem/detector_error_model:field tag
DemInstruction.target_groups = dem/dem_instruction:for_separated_targets
DemInstruction.targets_copy = dem/detector_error_model:field targets
DemInstruction.type = dem/dem_instruction:field kind
DemRepeatBlock.__eq__ = dem/detector_error_model:derive DetectorErrorModel PartialEq
DemRepeatBlock.__ne__ = dem/detector_error_model:derive DetectorErrorModel PartialEq
DemRepeatBlock.body_copy = dem/dem_instruction:repeat_block_body
DemRepeatBlock.repeat_count = dem/dem_instruction:repeat_block_rep_count
DemRepeatBlock.type = dem/dem_instruction:derive DemInstructionType PartialEq
DemTarget.__eq__ = dem/dem_instruction:derive DemTarget PartialEq
DemTarget.__ne__ = dem/dem_instruction:derive DemTarget PartialEq
DemTarget.__str__ = dem/dem_instruction:text
DemTarget.is_logical_observable_id = dem/dem_instruction:is_observable_id
DemTarget.is_relative_detector_id = dem/dem_instruction:is_relative_detector_id
DemTarget.is_separator = dem/dem_instruction:is_separator
DemTarget.logical_observable_id = dem/dem_instruction:observable_id
DemTarget.relative_detector_id = dem/dem_instruction:relative_detector_id
DemTarget.separator = dem/dem_instruction:separator
DemTarget.val = dem/dem_instruction:val
DemTargetWithCoords.coords = simulators/matched_error:field coords
DemTargetWithCoords.dem_target = simulators/matched_error:field dem_target
DetectorErrorModel.__add__ = dem/detector_error_model:add
DetectorErrorModel.__iadd__ = dem/detector_error_model:add_assign
DetectorErrorModel.__mul__ = dem/detector_error_model:mul
DetectorErrorModel.__rmul__ = dem/detector_error_model:mul
DetectorErrorModel.__imul__ = dem/detector_error_model:mul_assign
DetectorErrorModel.__eq__ = dem/detector_error_model:derive DetectorErrorModel PartialEq
DetectorErrorModel.__ne__ = dem/detector_error_model:derive DetectorErrorModel PartialEq
DetectorErrorModel.__str__ = dem/detector_error_model:text
DetectorErrorModel.__len__ = dem/detector_error_model:field instructions
DetectorErrorModel.__getitem__ = dem/detector_error_model:py_get_slice
DetectorErrorModel.append = dem/detector_error_model:try_append_dem_instruction,dem/detector_error_model:append_repeat_block
DetectorErrorModel.approx_equals = dem/detector_error_model:approx_equals
DetectorErrorModel.clear = dem/detector_error_model:clear
DetectorErrorModel.compile_sampler = simulators/dem_sampler:new
DetectorErrorModel.copy = dem/detector_error_model:derive DetectorErrorModel Clone
DetectorErrorModel.flattened = dem/detector_error_model:flattened
DetectorErrorModel.from_file = dem/detector_error_model:from_file
DetectorErrorModel.get_detector_coordinates = dem/detector_error_model:get_detector_coordinates
DetectorErrorModel.num_detectors = dem/detector_error_model:count_detectors
DetectorErrorModel.num_errors = dem/detector_error_model:count_errors
DetectorErrorModel.num_observables = dem/detector_error_model:count_observables
DetectorErrorModel.rounded = dem/detector_error_model:rounded
DetectorErrorModel.shortest_graphlike_error = search/graphlike/algo:shortest_graphlike_undetectable_logical_error
DetectorErrorModel.to_file = dem/detector_error_model:to_file
DetectorErrorModel.without_tags = dem/detector_error_model:without_tags
ExplainedError.circuit_error_locations = simulators/matched_error:field circuit_error_locations
ExplainedError.dem_error_terms = simulators/matched_error:field dem_error_terms
FlipSimulator.append_measurement_flips = simulators/frame_simulator:append_measurement_flips
FlipSimulator.batch_size = simulators/frame_simulator:field batch_size
FlipSimulator.broadcast_pauli_errors = simulators/frame_simulator:broadcast_pauli_errors
FlipSimulator.clear = simulators/frame_simulator:reset_all
FlipSimulator.copy = simulators/frame_simulator:derive FrameSimulator Clone
FlipSimulator.do = simulators/frame_simulator:safe_do_instruction,simulators/frame_simulator:do_circuit
FlipSimulator.generate_bernoulli_samples = util_bot/probability_util:biased_randomize_bits
FlipSimulator.get_detector_flips = simulators/frame_simulator:field det_record
FlipSimulator.get_measurement_flips = simulators/frame_simulator:field m_record
FlipSimulator.get_observable_flips = simulators/frame_simulator:field obs_record
FlipSimulator.num_detectors = simulators/frame_simulator:field det_record
FlipSimulator.num_measurements = simulators/frame_simulator:field m_record
FlipSimulator.num_observables = simulators/frame_simulator:field obs_record
FlipSimulator.num_qubits = simulators/frame_simulator:field num_qubits
FlipSimulator.peek_pauli_flips = simulators/frame_simulator:get_frame
FlipSimulator.set_pauli_flip = simulators/frame_simulator:set_pauli_flip
FlippedMeasurement.observable = simulators/matched_error:field measured_observable
FlippedMeasurement.record_index = simulators/matched_error:field measurement_record_index
Flow.__eq__ = stabilizers/flow:equals
Flow.__ne__ = stabilizers/flow:equals
Flow.__mul__ = stabilizers/flow:mul
Flow.__str__ = stabilizers/flow:str
Flow.included_observables_copy = stabilizers/flow:field observables
Flow.input_copy = stabilizers/flow:field input
Flow.measurements_copy = stabilizers/flow:field measurements
Flow.output_copy = stabilizers/flow:field output
GateData.__eq__ = gates/gate_type:derive GateType PartialEq
GateData.__ne__ = gates/gate_type:derive GateType PartialEq
GateData.__str__ = none:Python's description text, a NumPy matrix in it
GateData.aliases = gates/gates:aliases
GateData.flows = gates/gates:flows
GateData.generalized_inverse = gates/gates:generalized_inverse
GateData.hadamard_conjugated = gates/gates:hadamard_conjugated
GateData.inverse = gates/gates:inverse
GateData.is_noisy_gate = gates/gate_type:field GATE_IS_NOISY
GateData.is_reset = gates/gate_type:field GATE_IS_RESET
GateData.is_single_qubit_gate = gates/gate_type:field GATE_IS_SINGLE_QUBIT_GATE
GateData.is_symmetric_gate = gates/gates:is_symmetric
GateData.is_two_qubit_gate = gates/gate_type:field GATE_TARGETS_PAIRS
GateData.is_unitary = gates/gate_type:field GATE_IS_UNITARY
GateData.name = gates/gates:field name
GateData.num_parens_arguments_range = gates/gates:field arg_count
GateData.produces_measurements = gates/gate_type:field GATE_PRODUCES_RESULTS
GateData.tableau = gates/gates:tableau
GateData.takes_measurement_record_targets = gates/gate_type:field GATE_CAN_TARGET_BITS,gates/gate_type:field GATE_ONLY_TARGETS_MEASUREMENT_RECORD
GateData.takes_pauli_targets = gates/gate_type:field GATE_TARGETS_PAULI_STRING
GateData.unitary_matrix = gates/gates:unitary
GateTarget.__eq__ = circuit/gate_target:derive GateTarget PartialEq
GateTarget.__ne__ = circuit/gate_target:derive GateTarget PartialEq
GateTarget.is_combiner = circuit/gate_target:is_combiner
GateTarget.is_inverted_result_target = circuit/gate_target:is_inverted_result_target
GateTarget.is_measurement_record_target = circuit/gate_target:is_measurement_record_target
GateTarget.is_qubit_target = circuit/gate_target:is_qubit_target
GateTarget.is_sweep_bit_target = circuit/gate_target:is_sweep_bit_target
GateTarget.is_x_target = circuit/gate_target:is_x_target
GateTarget.is_y_target = circuit/gate_target:is_y_target
GateTarget.is_z_target = circuit/gate_target:is_z_target
GateTarget.pauli_type = circuit/gate_target:pauli_type
GateTarget.qubit_value = circuit/gate_target:qubit_value
GateTarget.value = circuit/gate_target:value
GateTargetWithCoords.coords = simulators/matched_error:field coords
GateTargetWithCoords.gate_target = simulators/matched_error:field gate_target
PauliString.__add__ = stabilizers/flex_pauli_string:concat_assign
PauliString.__iadd__ = stabilizers/flex_pauli_string:concat_assign
PauliString.__mul__ = stabilizers/flex_pauli_string:mul_assign,stabilizers/flex_pauli_string:repeat_assign
PauliString.__rmul__ = stabilizers/flex_pauli_string:scale_assign,stabilizers/flex_pauli_string:repeat_assign
PauliString.__imul__ = stabilizers/flex_pauli_string:mul_assign,stabilizers/flex_pauli_string:repeat_assign
PauliString.__truediv__ = stabilizers/flex_pauli_string:divide_assign
PauliString.__itruediv__ = stabilizers/flex_pauli_string:divide_assign
PauliString.__neg__ = stabilizers/flex_pauli_string:scale_assign
PauliString.__pos__ = stabilizers/flex_pauli_string:derive FlexPauliString Clone
PauliString.__eq__ = stabilizers/flex_pauli_string:equals
PauliString.__ne__ = stabilizers/flex_pauli_string:equals
PauliString.__str__ = stabilizers/flex_pauli_string:str
PauliString.__len__ = stabilizers/pauli_string:field num_qubits
PauliString.__getitem__ = stabilizers/pauli_string:py_get_item,stabilizers/pauli_string:py_get_slice
PauliString.__setitem__ = stabilizers/pauli_string_ref:set
PauliString.after = stabilizers/pauli_string_ref:after_circuit,stabilizers/pauli_string_ref:after_instruction,stabilizers/tableau:after_tableau
PauliString.before = stabilizers/pauli_string_ref:before_circuit,stabilizers/pauli_string_ref:before_instruction,stabilizers/tableau:before_tableau
PauliString.commutes = stabilizers/pauli_string_ref:commutes
PauliString.copy = stabilizers/pauli_string:derive PauliString Clone
PauliString.extended_product = stabilizers/flex_pauli_string:extended_product
PauliString.from_unitary_matrix = stabilizers/flex_pauli_string:from_unitary_matrix
PauliString.iter_all = stabilizers/pauli_string_iter:new
PauliString.pauli_indices = stabilizers/pauli_string_ref:pauli_indices
PauliString.random = stabilizers/pauli_string:random
PauliString.sign = stabilizers/pauli_string:field sign
PauliString.to_tableau = stabilizers/tableau:from_pauli_string
PauliString.to_unitary_matrix = stabilizers/flex_pauli_string:to_unitary_matrix
PauliString.weight = stabilizers/pauli_string_ref:weight
PauliStringIterator.__iter__ = stabilizers/pauli_string_iter:iter_next
PauliStringIterator.__next__ = stabilizers/pauli_string_iter:iter_next
Tableau.__add__ = stabilizers/tableau:add
Tableau.__iadd__ = stabilizers/tableau:add_assign
Tableau.__call__ = stabilizers/tableau:eval
Tableau.__mul__ = stabilizers/tableau:then
Tableau.__pow__ = stabilizers/tableau:raised_to
Tableau.__eq__ = stabilizers/tableau:equals
Tableau.__ne__ = stabilizers/tableau:equals
Tableau.__str__ = stabilizers/tableau:str
Tableau.__len__ = stabilizers/tableau:field num_qubits
Tableau.append = stabilizers/tableau:inplace_scatter_append
Tableau.prepend = stabilizers/tableau:inplace_scatter_prepend
Tableau.then = stabilizers/tableau:then
Tableau.copy = stabilizers/tableau:derive Tableau Clone
Tableau.from_circuit = util_top/circuit_vs_tableau:circuit_to_tableau
Tableau.from_conjugated_generators = stabilizers/tableau:from_conjugated_generators
Tableau.from_named_gate = stabilizers/tableau:gate_tableau
Tableau.from_stabilizers = util_top/stabilizers_to_tableau:stabilizers_to_tableau
Tableau.from_state_vector = util_top/circuit_vs_amplitudes:stabilizer_state_vector_to_circuit,util_top/circuit_vs_tableau:circuit_to_tableau
Tableau.from_unitary_matrix = util_top/stabilizers_vs_amplitudes:unitary_to_tableau
Tableau.inverse = stabilizers/tableau:inverse
Tableau.inverse_x_output = stabilizers/tableau:inverse_x_output
Tableau.inverse_y_output = stabilizers/tableau:inverse_y_output
Tableau.inverse_z_output = stabilizers/tableau:inverse_z_output
Tableau.inverse_x_output_pauli = stabilizers/tableau:inverse_x_output_pauli_xyz
Tableau.inverse_y_output_pauli = stabilizers/tableau:inverse_y_output_pauli_xyz
Tableau.inverse_z_output_pauli = stabilizers/tableau:inverse_z_output_pauli_xyz
Tableau.iter_all = stabilizers/tableau_iter:new
Tableau.random = stabilizers/tableau:random
Tableau.to_circuit = util_top/circuit_vs_tableau:tableau_to_circuit
Tableau.to_pauli_string = stabilizers/tableau:to_pauli_string
Tableau.to_stabilizers = stabilizers/tableau:stabilizers
Tableau.to_state_vector = util_top/circuit_vs_tableau:tableau_to_circuit,util_top/circuit_vs_amplitudes:circuit_to_output_state_vector
Tableau.to_unitary_matrix = stabilizers/tableau:to_flat_unitary_matrix
Tableau.x_output = stabilizers/tableau:field xs
Tableau.z_output = stabilizers/tableau:field zs
Tableau.y_output = stabilizers/tableau:y_output
Tableau.x_output_pauli = stabilizers/tableau:x_output_pauli_xyz
Tableau.y_output_pauli = stabilizers/tableau:y_output_pauli_xyz
Tableau.z_output_pauli = stabilizers/tableau:z_output_pauli_xyz
Tableau.x_sign = stabilizers/tableau:field xs
Tableau.y_sign = stabilizers/tableau:y_output
Tableau.z_sign = stabilizers/tableau:field zs
TableauIterator.__iter__ = stabilizers/tableau_iter:iter_next
TableauIterator.__next__ = stabilizers/tableau_iter:iter_next
TableauSimulator.c_xyz = simulators/tableau_simulator:do_C_XYZ
TableauSimulator.c_zyx = simulators/tableau_simulator:do_C_ZYX
TableauSimulator.canonical_stabilizers = simulators/tableau_simulator:canonical_stabilizers
TableauSimulator.cnot = simulators/tableau_simulator:do_ZCX
TableauSimulator.cx = simulators/tableau_simulator:do_ZCX
TableauSimulator.cy = simulators/tableau_simulator:do_ZCY
TableauSimulator.cz = simulators/tableau_simulator:do_ZCZ
TableauSimulator.copy = simulators/tableau_simulator:derive TableauSimulator Clone
TableauSimulator.current_inverse_tableau = simulators/tableau_simulator:field inv_state
TableauSimulator.current_measurement_record = simulators/tableau_simulator:field measurement_record
TableauSimulator.depolarize1 = simulators/tableau_simulator:do_DEPOLARIZE1
TableauSimulator.depolarize2 = simulators/tableau_simulator:do_DEPOLARIZE2
TableauSimulator.do = simulators/tableau_simulator:do_gate,simulators/tableau_simulator:safe_do_circuit
TableauSimulator.do_circuit = simulators/tableau_simulator:safe_do_circuit
TableauSimulator.do_pauli_string = simulators/tableau_simulator:paulis
TableauSimulator.do_tableau = simulators/tableau_simulator:apply_tableau
TableauSimulator.h = simulators/tableau_simulator:do_H_XZ
TableauSimulator.h_xy = simulators/tableau_simulator:do_H_XY
TableauSimulator.h_xz = simulators/tableau_simulator:do_H_XZ
TableauSimulator.h_yz = simulators/tableau_simulator:do_H_YZ
TableauSimulator.iswap = simulators/tableau_simulator:do_ISWAP
TableauSimulator.iswap_dag = simulators/tableau_simulator:do_ISWAP_DAG
TableauSimulator.measure = simulators/tableau_simulator:do_MZ
TableauSimulator.measure_kickback = simulators/tableau_simulator:measure_kickback_z
TableauSimulator.measure_many = simulators/tableau_simulator:do_MZ
TableauSimulator.measure_observable = simulators/tableau_simulator:measure_pauli_string
TableauSimulator.num_qubits = simulators/tableau_simulator:field num_qubits,simulators/tableau_simulator:field inv_state
TableauSimulator.peek_bloch = simulators/tableau_simulator:peek_bloch
TableauSimulator.peek_observable_expectation = simulators/tableau_simulator:peek_observable_expectation
TableauSimulator.peek_x = simulators/tableau_simulator:peek_x
TableauSimulator.peek_y = simulators/tableau_simulator:peek_y
TableauSimulator.peek_z = simulators/tableau_simulator:peek_z
TableauSimulator.postselect_observable = simulators/tableau_simulator:postselect_observable
TableauSimulator.postselect_x = simulators/tableau_simulator:postselect_x
TableauSimulator.postselect_y = simulators/tableau_simulator:postselect_y
TableauSimulator.postselect_z = simulators/tableau_simulator:postselect_z
TableauSimulator.reset = simulators/tableau_simulator:do_RZ
TableauSimulator.reset_x = simulators/tableau_simulator:do_RX
TableauSimulator.reset_y = simulators/tableau_simulator:do_RY
TableauSimulator.reset_z = simulators/tableau_simulator:do_RZ
TableauSimulator.s = simulators/tableau_simulator:do_SQRT_Z
TableauSimulator.s_dag = simulators/tableau_simulator:do_SQRT_Z_DAG
TableauSimulator.set_inverse_tableau = simulators/tableau_simulator:field inv_state
TableauSimulator.set_num_qubits = simulators/tableau_simulator:set_num_qubits
TableauSimulator.set_state_from_stabilizers = util_top/stabilizers_to_tableau:stabilizers_to_tableau,simulators/tableau_simulator:field inv_state
TableauSimulator.set_state_from_state_vector = util_top/circuit_vs_amplitudes:stabilizer_state_vector_to_circuit,simulators/tableau_simulator:safe_do_circuit
TableauSimulator.sqrt_x = simulators/tableau_simulator:do_SQRT_X
TableauSimulator.sqrt_x_dag = simulators/tableau_simulator:do_SQRT_X_DAG
TableauSimulator.sqrt_y = simulators/tableau_simulator:do_SQRT_Y
TableauSimulator.sqrt_y_dag = simulators/tableau_simulator:do_SQRT_Y_DAG
TableauSimulator.state_vector = simulators/tableau_simulator:to_state_vector
TableauSimulator.swap = simulators/tableau_simulator:do_SWAP
TableauSimulator.x = simulators/tableau_simulator:do_X
TableauSimulator.y = simulators/tableau_simulator:do_Y
TableauSimulator.z = simulators/tableau_simulator:do_Z
TableauSimulator.x_error = simulators/tableau_simulator:do_X_ERROR
TableauSimulator.y_error = simulators/tableau_simulator:do_Y_ERROR
TableauSimulator.z_error = simulators/tableau_simulator:do_Z_ERROR
TableauSimulator.xcx = simulators/tableau_simulator:do_XCX
TableauSimulator.xcy = simulators/tableau_simulator:do_XCY
TableauSimulator.xcz = simulators/tableau_simulator:do_XCZ
TableauSimulator.ycx = simulators/tableau_simulator:do_YCX
TableauSimulator.ycy = simulators/tableau_simulator:do_YCY
TableauSimulator.ycz = simulators/tableau_simulator:do_YCZ
TableauSimulator.zcx = simulators/tableau_simulator:do_ZCX
TableauSimulator.zcy = simulators/tableau_simulator:do_ZCY
TableauSimulator.zcz = simulators/tableau_simulator:do_ZCZ
.gate_data = gates/gates:at
.main = main_namespaced:main
.read_shot_data_file = io/measure_record_reader:read_file_data_into_shot_table
.write_shot_data_file = io/measure_record_writer:write_table_data
.target_combined_paulis = circuit/gate_target:target_combined_paulis
.target_combiner = circuit/gate_target:combiner
.target_inv = circuit/gate_target:target_inv
.target_logical_observable_id = dem/dem_instruction:observable_id
.target_pauli = circuit/gate_target:x,circuit/gate_target:y,circuit/gate_target:z
.target_rec = circuit/gate_target:rec
.target_relative_detector_id = dem/dem_instruction:relative_detector_id
.target_separator = dem/dem_instruction:separator
.target_sweep_bit = circuit/gate_target:sweep_bit
.target_x = circuit/gate_target:x
.target_y = circuit/gate_target:y
.target_z = circuit/gate_target:z
""")


def decide_pyi(cls, name):
    key = f"{cls}.{name}"
    if key in PYI:
        return PYI[key]
    if name == "diagram":
        return DIAGRAM
    if name in ("__init__", "__repr__"):
        return "none:Python's constructor or repr form"
    if "numpy" in name:
        return "none:NumPy arrays"
    return None


def pyi_names(path):
    """`(class, method)` for every `def` of `stim.pyi`; the class of a module function is ""."""
    out, cls = [], ""
    for line in open(path):
        m = re.match(r"class (\w+)", line)
        if m:
            cls = m.group(1)
            continue
        m = re.match(r"def (\w+)", line)
        if m:
            cls = ""
        m = m or re.match(r"    def (\w+)", line)
        if m and (cls, m.group(1)) not in out:
            out.append((cls, m.group(1)))
    return out
