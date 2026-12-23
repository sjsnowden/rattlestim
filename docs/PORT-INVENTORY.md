# Where Stim 1.16.0's functions are in the port

Made by `python3 -I tools/port_inventory.py`; `--check` holds this file against the port. Two lists are
walked: the functions of Stim's C++ source (ctags) that have no `fn` of the same name in the matching file
of the port, and the methods `doc/stim.pyi` offers. Each is given its place in `tools/port_disposition.py`
and the script checks that every place named is there. A place found by name is not a claim that the two
behave the same; the check scripts are for that. Constructors, destructors, anonymous namespaces,
`.pybind.`, `.perf.`, `py/` and `diagram/` files are not counted.

1656 C++ functions, 612 without a `fn` of their name: 0 to port, 612 placed. 438 entries of `stim.pyi`: 0 to port.

## To port

Nothing.

## Placed

**`circuit/circuit`**

- `add_saturate`: circuit/circuit_instruction:add_stats_to
- `fuse_data`: circuit/circuit:try_fuse_last_two_ops
- `get_detector_coordinates_helper`: circuit/circuit:detector_coordinates_helper
- `get_final_qubit_coords_helper`: circuit/circuit:final_qubit_coords_helper
- `mono_extend`, `Circuit.operator +`, `Circuit.operator +=`: circuit/circuit:append
- `mul_saturate`: circuit/circuit_instruction:repeated
- `operator <<`: circuit/circuit:str
- `print_circuit`: circuit/circuit:print
- `read_arbitrary_targets_into`, `read_result_targets64_into`: circuit/circuit:circuit_read_single_operation
- `Circuit.append_from_file`: circuit/circuit:append_from_text
- `Circuit.inverse`: circuit/circuit_inverse:circuit_inverse
- `Circuit.max_operation_property`: circuit/circuit:compute_stats
- `Circuit.operator !=`, `Circuit.operator ==`: circuit/circuit:equals
- `Circuit.operator *`, `Circuit.operator *=`: circuit/circuit:repeated
- `Circuit.operator =`: circuit/circuit:derive Circuit Clone
- `Circuit.safe_append_ua`: circuit/circuit:safe_append_u

**`circuit/circuit_instruction`**

- `operator <<`: circuit/circuit_instruction:str
- `CircuitInstruction.operator !=`, `CircuitInstruction.operator ==`: circuit/circuit:derive Operation PartialEq

**`circuit/gate_decomposition`**

- `accumulate_next_obs_terms_to_pauli_string_helper`: circuit/gate_decomposition:accumulate_next_obs_terms
- `decompose_spp_or_spp_dag_operation_helper`: circuit/gate_decomposition:decompose_spp_or_spp_dag_operation

**`circuit/gate_target`**

- `operator <<`: circuit/gate_target:str
- `read_inverted_target`: circuit/gate_target:read_single_gate_target
- `read_measurement_record_target`, `read_sweep_bit_target`: circuit/gate_target:read_bit_target
- `read_raw_qubit_target`: circuit/gate_target:read_uint24_t
- `write_targets`: circuit/gate_target:targets_str
- `GateTarget.operator !`: circuit/gate_target:not
- `GateTarget.operator !=`, `GateTarget.operator ==`: circuit/gate_target:derive GateTarget PartialEq
- `GateTarget.operator <`: circuit/gate_target:derive GateTarget PartialOrd
- `GateTarget.pauli_xz`: circuit/gate_target:pauli_type
- `GateTarget.rec_offset`: circuit/gate_target:value

**`cmd/command_analyze_errors`**

- `command_analyze_errors_help`: cmd/command_help_data:command_analyze_errors_help

**`cmd/command_convert`**

- `command_convert_help`: cmd/command_help_data:command_convert_help

**`cmd/command_detect`**

- `command_detect_help`: cmd/command_help_data:command_detect_help

**`cmd/command_diagram`**

- `_read_circuit`, `_read_coord_filter`, `_read_dem`, `_read_diagram_type`, `_read_tick`, `command_diagram`, `command_diagram_help`: none:diagrams are not in the port; `diagram` is refused

**`cmd/command_explain_errors`**

- `command_explain_errors_help`: cmd/command_help_data:command_explain_errors_help

**`cmd/command_gen`**

- `command_gen_help`: cmd/command_help_data:command_gen_help

**`cmd/command_help`**

- `generate_command_help_topics`: cmd/command_help:help_for
- `generate_format_help_markdown`: cmd/command_help:format_help
- `generate_gate_help_markdown`: cmd/command_help:gate_help
- `to_upper_case`: lang:str::to_ascii_uppercase
- `Acc.operator <<`: cmd/command_help:put

**`cmd/command_m2d`**

- `command_m2d_help`: cmd/command_help_data:command_m2d_help

**`cmd/command_repl`**

- `command_repl`: cmd/command_sample:command_repl
- `command_repl_help`: cmd/command_help_data:command_repl_help

**`cmd/command_sample`**

- `command_sample_help`: cmd/command_help_data:command_sample_help

**`cmd/command_sample_dem`**

- `command_sample_dem_help`: cmd/command_help_data:command_sample_dem_help

**`dem/dem_instruction`**

- `operator <<`, `DemInstruction.str`, `DemTarget.str`: dem/dem_instruction:text
- `DemInstruction.operator !=`, `DemInstruction.operator ==`: dem/dem_instruction:equals
- `DemInstruction.operator <`: dem/dem_instruction:less_than
- `DemTarget.operator !=`, `DemTarget.operator ==`: dem/dem_instruction:derive DemTarget PartialEq
- `DemTarget.operator <`: dem/dem_instruction:derive DemTarget PartialOrd

**`dem/detector_error_model`**

- `operator <<`, `DetectorErrorModel.str`: dem/detector_error_model:text
- `DetectorErrorModel.append_from_file`: dem/detector_error_model:append_from_text
- `DetectorErrorModel.iter_flatten_error_instructions_helper`: dem/detector_error_model:iter_flatten_helper
- `DetectorErrorModel.operator !=`, `DetectorErrorModel.operator ==`: dem/detector_error_model:derive DetectorErrorModel PartialEq
- `DetectorErrorModel.operator *`: dem/detector_error_model:mul
- `DetectorErrorModel.operator *=`: dem/detector_error_model:mul_assign
- `DetectorErrorModel.operator +`: dem/detector_error_model:add
- `DetectorErrorModel.operator +=`: dem/detector_error_model:add_assign
- `DetectorErrorModel.operator =`: dem/detector_error_model:derive DetectorErrorModel Clone

**`gates/gates`**

- `_case_insensitive_mismatch`: gates/gates:case_insensitive_mismatch
- `Gate.operator !=`, `Gate.operator ==`: gates/gate_type:derive GateType PartialEq
- `GateDataMap.add_gate_data_annotations`: gates/gate_data_annotations:add_gate_data_annotations
- `GateDataMap.add_gate_data_blocks`: gates/gate_data_blocks:add_gate_data_blocks
- `GateDataMap.add_gate_data_collapsing`: gates/gate_data_collapsing:add_gate_data_collapsing
- `GateDataMap.add_gate_data_controlled`: gates/gate_data_controlled:add_gate_data_controlled
- `GateDataMap.add_gate_data_hada`: gates/gate_data_hada:add_gate_data_hada
- `GateDataMap.add_gate_data_heralded`: gates/gate_data_heralded:add_gate_data_heralded
- `GateDataMap.add_gate_data_noisy`: gates/gate_data_noisy:add_gate_data_noisy
- `GateDataMap.add_gate_data_pair_measure`: gates/gate_data_pair_measure:add_gate_data_pair_measure
- `GateDataMap.add_gate_data_pauli`: gates/gate_data_pauli:add_gate_data_pauli
- `GateDataMap.add_gate_data_pauli_product`: gates/gate_data_pauli_product:add_gate_data_pauli_product
- `GateDataMap.add_gate_data_period_3`: gates/gate_data_period_3:add_gate_data_period_3
- `GateDataMap.add_gate_data_period_4`: gates/gate_data_period_4:add_gate_data_period_4
- `GateDataMap.add_gate_data_pp`: gates/gate_data_pp:add_gate_data_pp
- `GateDataMap.add_gate_data_swaps`: gates/gate_data_swaps:add_gate_data_swaps
- `GateDataMap.operator []`: gates/gates:get

**`gen/gen_color_code`**

- `color_coord.operator +`, `color_coord.operator -`: gen/gen_color_code:add
- `color_coord.operator <`: lang:the order of the `(i32, i32)` tuple that `Coord` is
- `color_coord.operator ==`: lang:equality of the `(i32, i32)` tuple that `Coord` is

**`gen/gen_surface_code`**

- `_finish_surface_code_circuit`: gen/gen_surface_code:finish_surface_code_circuit
- `_generate_rotated_surface_code_circuit`: gen/gen_surface_code:rotated_lattice
- `_generate_unrotated_surface_code_circuit`: gen/gen_surface_code:unrotated_lattice
- `surface_coord.operator +`, `surface_coord.operator -`: gen/gen_surface_code:add
- `surface_coord.operator <`: lang:the order of the `(i32, i32)` tuple that `Coord` is
- `surface_coord.operator ==`: lang:equality of the `(i32, i32)` tuple that `Coord` is

**`io/measure_record_batch`**

- `MeasureRecordBatch.destructive_resize`: io/measure_record_batch:new

**`io/measure_record_reader`**

- `MeasureRecordReaderFormat01.start_and_read_entire_record_helper`, `MeasureRecordReaderFormatDets.start_and_read_entire_record_helper`, `MeasureRecordReaderFormatHits.start_and_read_entire_record_helper`, `MeasureRecordReaderFormatR8.start_and_read_entire_record_helper`: io/measure_record_reader:start_and_read_entire_record

**`io/raii_file`**

- `RaiiFile.open`: io/raii_file:create

**`io/sparse_shot`**

- `operator <<`: io/sparse_shot:str
- `SparseShot.operator !=`, `SparseShot.operator ==`: io/sparse_shot:equals

**`io/stim_data_formats`**

- `format_name_to_enum_map`: io/stim_data_formats:format_from_name

**`mem/bit_ref`**

- `bit_ref.operator &=`: mem/bit_ref:and_assign
- `bit_ref.operator =`: mem/bit_ref:set
- `bit_ref.operator ^=`: mem/bit_ref:xor_assign
- `bit_ref.operator bool`: mem/bit_ref:get
- `bit_ref.operator |=`: mem/bit_ref:or_assign

**`mem/bitword`**

- `andnot`, `operator !=`, `operator &`, `operator <`, `operator <<`, `operator <<=`, `operator ==`, `operator >>`, `operator >>=`, `operator ^`, `operator |`: lang:`core::simd::Simd`, which the port's word is, has its operators, casts and memory

**`mem/bitword_128_sse`**

- `bitword.aligned_free`, `bitword.aligned_malloc`, `bitword.andnot`, `bitword.operator &`, `bitword.operator &=`, `bitword.operator ^`, `bitword.operator ^=`, `bitword.operator bool`, `bitword.operator int`, `bitword.operator int64_t`, `bitword.operator uint64_t`, `bitword.operator |`, `bitword.operator |=`, `bitword.operator ~`, `bitword.str`, `bitword.to_u64_array`: lang:`core::simd::Simd`, which the port's word is, has its operators, casts and memory
- `bitword.inplace_transpose_block_pass`: mem/simd_word:transpose_two_passes
- `bitword.inplace_transpose_block_pass64`, `bitword.inplace_transpose_square`: mem/simd_word:inplace_transpose_square
- `bitword.popcount`: mem/simd_word:popcount
- `bitword.shifted`: mem/simd_word:shifted
- `bitword.tile16`, `bitword.tile32`, `bitword.tile64`, `bitword.tile8`: mem/simd_util:tile64_helper

**`mem/bitword_256_avx`**

- `bitword.aligned_free`, `bitword.aligned_malloc`, `bitword.andnot`, `bitword.operator !=`, `bitword.operator &`, `bitword.operator &=`, `bitword.operator ==`, `bitword.operator ^`, `bitword.operator ^=`, `bitword.operator bool`, `bitword.operator int`, `bitword.operator int64_t`, `bitword.operator uint64_t`, `bitword.operator |`, `bitword.operator |=`, `bitword.operator ~`, `bitword.str`, `bitword.to_u64_array`: lang:`core::simd::Simd`, which the port's word is, has its operators, casts and memory
- `bitword.inplace_transpose_block_pass`: mem/simd_word:transpose_two_passes
- `bitword.inplace_transpose_block_pass_64_and_128`: mem/simd_word:transpose_four_lanes
- `bitword.inplace_transpose_square`: mem/simd_word:inplace_transpose_square
- `bitword.popcount`: mem/simd_word:popcount
- `bitword.shifted`: mem/simd_word:shifted
- `bitword.tile16`, `bitword.tile32`, `bitword.tile64`, `bitword.tile8`: mem/simd_util:tile64_helper

**`mem/bitword_64`**

- `bitword.aligned_free`, `bitword.aligned_malloc`, `bitword.andnot`, `bitword.operator &`, `bitword.operator &=`, `bitword.operator ^`, `bitword.operator ^=`, `bitword.operator bool`, `bitword.operator int`, `bitword.operator int64_t`, `bitword.operator uint64_t`, `bitword.operator |`, `bitword.operator |=`, `bitword.operator ~`, `bitword.str`, `bitword.to_u64_array`: lang:`core::simd::Simd`, which the port's word is, has its operators, casts and memory
- `bitword.inplace_transpose_square`: mem/simd_word:inplace_transpose_square
- `bitword.popcount`: mem/simd_word:popcount
- `bitword.shifted`: mem/simd_word:shifted
- `bitword.tile64`, `bitword.tile8`: mem/simd_util:tile64_helper

**`mem/fixed_cap_vector`**

- `operator <<`, `FixedCapVector.back`, `FixedCapVector.begin`, `FixedCapVector.clear`, `FixedCapVector.empty`, `FixedCapVector.end`, `FixedCapVector.find`, `FixedCapVector.front`, `FixedCapVector.operator !=`, `FixedCapVector.operator <`, `FixedCapVector.operator ==`, `FixedCapVector.operator []`, `FixedCapVector.pop_back`, `FixedCapVector.push_back`, `FixedCapVector.size`, `FixedCapVector.str`: lang:`Vec` and slices replace the whole container

**`mem/monotonic_buffer`**

- `MonotonicBuffer._hard_clear`, `MonotonicBuffer._soft_clear`, `MonotonicBuffer.append_tail`, `MonotonicBuffer.clear`, `MonotonicBuffer.commit_tail`, `MonotonicBuffer.discard_tail`, `MonotonicBuffer.ensure_available`, `MonotonicBuffer.operator =`, `MonotonicBuffer.take_copy`, `MonotonicBuffer.total_allocated`: lang:`Vec` and slices replace the whole container

**`mem/simd_bit_table`**

- `operator <<`: mem/simd_bit_table:str
- `simd_bit_table.num_major_u16_padded`, `simd_bit_table.num_major_u32_padded`, `simd_bit_table.num_major_u64_padded`, `simd_bit_table.num_major_u8_padded`: mem/simd_bit_table:num_major_bits_padded
- `simd_bit_table.num_minor_u16_padded`, `simd_bit_table.num_minor_u32_padded`, `simd_bit_table.num_minor_u64_padded`, `simd_bit_table.num_minor_u8_padded`: mem/simd_bit_table:num_minor_bits_padded
- `simd_bit_table.operator !=`, `simd_bit_table.operator ==`: mem/simd_bit_table:equals
- `simd_bit_table.operator []`: mem/simd_bit_table:row,mem/simd_bit_table:row_mut

**`mem/simd_bits`**

- `malloc_aligned_padded_zeroed`: mem/simd_bits:new
- `operator &`: mem/simd_bits:and
- `operator <<`: lang:no `fn` of that name; nothing outside Stim's tests prints this type
- `operator ^`: mem/simd_bits:xor
- `operator |`: mem/simd_bits:or
- `simd_bits.for_each_set_bit`: mem/simd_bits_range_ref:for_each_set_bit
- `simd_bits.num_u16_padded`, `simd_bits.num_u32_padded`: mem/simd_bits:num_u64_padded
- `simd_bits.operator !=`, `simd_bits.operator ==`: mem/simd_bits:equals
- `simd_bits.operator &=`: mem/simd_bits:and_assign
- `simd_bits.operator +=`: mem/simd_bits:add_assign
- `simd_bits.operator -=`: mem/simd_bits:sub_assign
- `simd_bits.operator <`: mem/simd_bits:less_than
- `simd_bits.operator <<=`: mem/simd_bits:shl_assign
- `simd_bits.operator =`: mem/simd_bits:derive SimdBits Clone
- `simd_bits.operator >>=`: mem/simd_bits:shr_assign
- `simd_bits.operator []`: mem/simd_bits:get
- `simd_bits.operator ^=`: mem/simd_bits:xor_assign
- `simd_bits.operator const simd_bits_range_ref<W>`: mem/simd_bits:word_range_ref
- `simd_bits.operator simd_bits_range_ref<W>`: mem/simd_bits:word_range_mut
- `simd_bits.operator |=`: mem/simd_bits:or_assign
- `simd_bits.str`: mem/simd_bits:to_string

**`mem/simd_bits_range_ref`**

- `min_bits_to_num_bits_padded`: mem/simd_word:min_bits_to_num_bits_padded
- `min_bits_to_num_simd_words`: mem/simd_word:min_bits_to_num_simd_words
- `operator <<`: lang:no `fn` of that name; nothing outside Stim's tests prints this type
- `simd_bits_range_ref.for_each_word`, `simd_bits_range_ref.operator ^=`: mem/simd_bits_range_ref:xor_assign
- `simd_bits_range_ref.num_bits_padded`: mem/simd_bits:num_bits_padded
- `simd_bits_range_ref.num_u16_padded`, `simd_bits_range_ref.num_u32_padded`, `simd_bits_range_ref.num_u64_padded`: mem/simd_bits:num_u64_padded
- `simd_bits_range_ref.num_u8_padded`: mem/simd_bits:num_u8_padded
- `simd_bits_range_ref.operator !=`, `simd_bits_range_ref.operator ==`: mem/simd_bits_range_ref:equals
- `simd_bits_range_ref.operator &=`: mem/simd_bits_range_ref:and_assign
- `simd_bits_range_ref.operator +=`: mem/simd_bits_range_ref:add_assign
- `simd_bits_range_ref.operator -=`: mem/simd_bits_range_ref:sub_assign
- `simd_bits_range_ref.operator <<=`: mem/simd_bits_range_ref:shl_assign
- `simd_bits_range_ref.operator =`: mem/simd_bits_range_ref:assign
- `simd_bits_range_ref.operator >>=`: mem/simd_bits_range_ref:shr_assign
- `simd_bits_range_ref.operator []`: mem/simd_bits_range_ref:get
- `simd_bits_range_ref.operator |=`: mem/simd_bits_range_ref:or_assign
- `simd_bits_range_ref.prefix_ref`: mem/simd_bits:prefix_ref
- `simd_bits_range_ref.str`: mem/simd_bits_range_ref:to_string
- `simd_bits_range_ref.word_range_ref`: mem/simd_bits:word_range_ref

**`mem/span_ref`**

- `operator <<`, `SpanRef.back`, `SpanRef.begin`, `SpanRef.empty`, `SpanRef.end`, `SpanRef.front`, `SpanRef.operator !=`, `SpanRef.operator <`, `SpanRef.operator ==`, `SpanRef.operator []`, `SpanRef.operator std::span<T>`, `SpanRef.operator std::span<const T>`, `SpanRef.size`, `SpanRef.str`, `SpanRef.sub`: lang:`Vec` and slices replace the whole container

**`mem/sparse_xor_vec`**

- `operator <<`: mem/sparse_xor_vec:str
- `xor_item_into_sorted_vec`: mem/sparse_xor_vec:xor_item
- `xor_merge_sort_temp_buffer_callback`: mem/sparse_xor_vec:xor_merge_sort
- `SparseXorVec.begin`, `SparseXorVec.end`: lang:`iter` of the `Vec` that holds the items
- `SparseXorVec.empty`: mem/sparse_xor_vec:is_empty
- `SparseXorVec.operator !=`, `SparseXorVec.operator ==`: mem/sparse_xor_vec:derive SparseXorVec PartialEq
- `SparseXorVec.operator <`: mem/sparse_xor_vec:derive SparseXorVec PartialOrd
- `SparseXorVec.operator ^`, `SparseXorVec.operator ^=`: mem/sparse_xor_vec:xor_sorted_items
- `SparseXorVec.set_to_xor_merge_sort`: mem/sparse_xor_vec:inplace_xor_sort
- `SparseXorVec.size`: mem/sparse_xor_vec:len

**`search/graphlike/edge`**

- `operator <<`: search/graphlike/edge:str
- `Edge.operator !=`, `Edge.operator ==`: search/graphlike/edge:equals

**`search/graphlike/graph`**

- `operator <<`: search/graphlike/graph:str
- `Graph.operator !=`, `Graph.operator ==`: search/graphlike/graph:equals

**`search/graphlike/node`**

- `operator <<`: search/graphlike/node:str
- `Node.operator !=`, `Node.operator ==`: search/graphlike/node:equals

**`search/graphlike/search_state`**

- `hash_combine`, `SearchStateHash.operator ()`: search/graphlike/search_state:search_state_hash
- `operator <<`: search/graphlike/search_state:str
- `SearchState.operator !=`, `SearchState.operator ==`: search/graphlike/search_state:eq
- `SearchState.operator <`: search/graphlike/search_state:cmp

**`search/hyper/edge`**

- `operator <<`: search/hyper/edge:str
- `Edge.operator !=`, `Edge.operator ==`: search/hyper/edge:equals

**`search/hyper/graph`**

- `operator <<`: search/hyper/graph:str
- `Graph.operator !=`, `Graph.operator ==`: search/hyper/graph:equals

**`search/hyper/node`**

- `operator <<`: search/hyper/node:str
- `Node.operator !=`, `Node.operator ==`: search/hyper/node:equals

**`search/hyper/search_state`**

- `operator <<`: search/hyper/search_state:str
- `SearchState.operator !=`, `SearchState.operator ==`: search/hyper/search_state:eq
- `SearchState.operator <`: search/hyper/search_state:cmp

**`search/sat/wcnf`**

- `BoolRef.False`: search/sat/wcnf:constant_false
- `BoolRef.True`, `BoolRef.operator ~`: search/sat/wcnf:not
- `Clause.add_var`: search/sat/wcnf:add_clause

**`simulators/dem_sampler`**

- `DemSampler.set_min_stripes`: simulators/dem_sampler:new

**`simulators/error_analyzer`**

- `comma_sep_workaround`: simulators/error_analyzer:gauge_message
- `inplace_xor_tail`: simulators/error_analyzer:xored
- `ErrorAnalyzer.add_error_in_sorted_jagged_tail`, `ErrorAnalyzer.add_xored_error`, `ErrorAnalyzer.mono_dedupe_store`, `ErrorAnalyzer.mono_dedupe_store_tail`: simulators/error_analyzer:add_error
- `ErrorAnalyzer.operator =`: lang:moving or cloning the value
- `ErrorAnalyzer.undo_CORRELATED_ERROR`: simulators/error_analyzer:arm E
- `ErrorAnalyzer.undo_CXSWAP`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_cxswap
- `ErrorAnalyzer.undo_CZSWAP`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_czswap
- `ErrorAnalyzer.undo_C_XYZ`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_c_xyz
- `ErrorAnalyzer.undo_C_ZYX`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_c_zyx
- `ErrorAnalyzer.undo_DETECTOR`: simulators/error_analyzer:arm DETECTOR
- `ErrorAnalyzer.undo_ELSE_CORRELATED_ERROR`: simulators/error_analyzer:arm ELSE_CORRELATED_ERROR
- `ErrorAnalyzer.undo_H_XY`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_h_xy
- `ErrorAnalyzer.undo_H_XZ`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_h_xz
- `ErrorAnalyzer.undo_H_YZ`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_h_yz
- `ErrorAnalyzer.undo_I`: simulators/error_analyzer:arm I
- `ErrorAnalyzer.undo_ISWAP`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_iswap
- `ErrorAnalyzer.undo_MPAD`: simulators/error_analyzer:arm MPAD
- `ErrorAnalyzer.undo_MRX`: simulators/error_analyzer:arm MRX
- `ErrorAnalyzer.undo_MRY`: simulators/error_analyzer:arm MRY
- `ErrorAnalyzer.undo_MRZ`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_mrz
- `ErrorAnalyzer.undo_MX`: simulators/error_analyzer:arm MX
- `ErrorAnalyzer.undo_MXX`, `ErrorAnalyzer.undo_MXX_disjoint_controls_segment`: simulators/error_analyzer:arm MXX
- `ErrorAnalyzer.undo_MY`: simulators/error_analyzer:arm MY
- `ErrorAnalyzer.undo_MYY`, `ErrorAnalyzer.undo_MYY_disjoint_controls_segment`: simulators/error_analyzer:arm MYY
- `ErrorAnalyzer.undo_MZ`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_mz
- `ErrorAnalyzer.undo_MZZ`, `ErrorAnalyzer.undo_MZZ_disjoint_controls_segment`: simulators/error_analyzer:arm MZZ
- `ErrorAnalyzer.undo_OBSERVABLE_INCLUDE`: simulators/error_analyzer:arm OBSERVABLE_INCLUDE
- `ErrorAnalyzer.undo_RX`: simulators/error_analyzer:arm RX
- `ErrorAnalyzer.undo_RY`: simulators/error_analyzer:arm RY
- `ErrorAnalyzer.undo_RZ`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_rz
- `ErrorAnalyzer.undo_SHIFT_COORDS`: simulators/error_analyzer:arm SHIFT_COORDS
- `ErrorAnalyzer.undo_SQRT_XX`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_sqrt_xx
- `ErrorAnalyzer.undo_SQRT_YY`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_sqrt_yy
- `ErrorAnalyzer.undo_SQRT_ZZ`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_sqrt_zz
- `ErrorAnalyzer.undo_SWAP`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_swap
- `ErrorAnalyzer.undo_SWAPCX`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_swapcx
- `ErrorAnalyzer.undo_TICK`: simulators/error_analyzer:arm TICK
- `ErrorAnalyzer.undo_XCX`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_xcx
- `ErrorAnalyzer.undo_XCY`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_xcy
- `ErrorAnalyzer.undo_XCZ`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_xcz
- `ErrorAnalyzer.undo_X_ERROR`: simulators/error_analyzer:arm X_ERROR
- `ErrorAnalyzer.undo_YCX`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_ycx
- `ErrorAnalyzer.undo_YCY`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_ycy
- `ErrorAnalyzer.undo_YCZ`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_ycz
- `ErrorAnalyzer.undo_Y_ERROR`: simulators/error_analyzer:arm Y_ERROR
- `ErrorAnalyzer.undo_ZCX`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_zcx
- `ErrorAnalyzer.undo_ZCY`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_zcy
- `ErrorAnalyzer.undo_ZCZ`: simulators/error_analyzer:undo_gate,simulators/sparse_rev_frame_tracker:undo_zcz
- `ErrorAnalyzer.undo_Z_ERROR`: simulators/error_analyzer:arm Z_ERROR
- `ErrorEquivalenceClass.operator !=`, `ErrorEquivalenceClass.operator ==`: lang:the equality of the `(Vec<DemTarget>, String)` tuple that `ErrorKey` is
- `ErrorEquivalenceClass.operator <`: lang:the order of the `(Vec<DemTarget>, String)` tuple that `ErrorKey` is

**`simulators/error_matcher`**

- `ErrorMatcher.resolve_paulis_into`: simulators/error_matcher:resolve_paulis

**`simulators/force_streaming`**

- `should_use_streaming_because_bit_count_is_too_large_to_store`: simulators/frame_simulator_util:should_use_streaming_because_bit_count_is_too_large_to_store

**`simulators/frame_simulator`**

- `FrameSimulator.configure_for`: simulators/frame_simulator:new
- `FrameSimulator.do_CORRELATED_ERROR`: simulators/frame_simulator:arm E
- `FrameSimulator.do_CXSWAP`: simulators/frame_simulator:arm CXSWAP
- `FrameSimulator.do_CZSWAP`: simulators/frame_simulator:arm CZSWAP
- `FrameSimulator.do_I`: simulators/frame_simulator:arm I
- `FrameSimulator.do_ISWAP`: simulators/frame_simulator:arm ISWAP
- `FrameSimulator.do_MXX`, `FrameSimulator.do_MXX_disjoint_controls_segment`: simulators/frame_simulator:arm MXX
- `FrameSimulator.do_MYY`, `FrameSimulator.do_MYY_disjoint_controls_segment`: simulators/frame_simulator:arm MYY
- `FrameSimulator.do_MZZ`, `FrameSimulator.do_MZZ_disjoint_controls_segment`: simulators/frame_simulator:arm MZZ
- `FrameSimulator.do_PAULI_CHANNEL_1`: simulators/frame_simulator:arm PAULI_CHANNEL_1
- `FrameSimulator.do_PAULI_CHANNEL_2`: simulators/frame_simulator:arm PAULI_CHANNEL_2
- `FrameSimulator.do_SPP_DAG`: simulators/frame_simulator:arm SPP_DAG
- `FrameSimulator.do_SQRT_XX`: simulators/frame_simulator:arm SQRT_XX
- `FrameSimulator.do_SQRT_YY`: simulators/frame_simulator:arm SQRT_YY
- `FrameSimulator.do_SQRT_ZZ`: simulators/frame_simulator:arm SQRT_ZZ
- `FrameSimulator.do_SWAP`: simulators/frame_simulator:arm SWAP
- `FrameSimulator.do_SWAPCX`: simulators/frame_simulator:arm SWAPCX
- `FrameSimulator.do_XCX`: simulators/frame_simulator:arm XCX
- `FrameSimulator.do_XCY`: simulators/frame_simulator:arm XCY
- `FrameSimulator.do_X_ERROR`: simulators/frame_simulator:arm X_ERROR
- `FrameSimulator.do_YCX`: simulators/frame_simulator:arm YCX
- `FrameSimulator.do_YCY`: simulators/frame_simulator:arm YCY
- `FrameSimulator.do_Y_ERROR`: simulators/frame_simulator:arm Y_ERROR
- `FrameSimulator.do_Z_ERROR`: simulators/frame_simulator:arm Z_ERROR
- `FrameSimulator.safe_do_circuit`: simulators/frame_simulator:do_circuit
- `FrameSimulator.xor_control_bit_into`: simulators/frame_simulator:xor_control_bit_into_x,simulators/frame_simulator:xor_control_bit_into_z

**`simulators/frame_simulator_util`**

- `rerun_frame_sim_in_memory_and_write_dets_to_disk`: simulators/frame_simulator_util:sample_batch_detection_events_writing_results_to_disk
- `rerun_frame_sim_in_memory_and_write_measurements_to_disk`, `rerun_frame_sim_while_streaming_measurements_to_disk`: simulators/frame_simulator_util:sample_batch_measurements_writing_results_to_disk

**`simulators/graph_simulator`**

- `operator <<`: simulators/graph_simulator:str

**`simulators/matched_error`**

- `operator <<`: simulators/matched_error:str
- `print_circuit_error_loc_indent`: simulators/matched_error:write_indented
- `print_pauli_product`: simulators/matched_error:pauli_product_str
- `vec_less_than`, `CircuitErrorLocation.operator <`, `CircuitTargetsInsideInstruction.operator <`: simulators/matched_error:less_than
- `CircuitErrorLocation.operator !=`, `CircuitErrorLocation.operator ==`: simulators/matched_error:eq
- `CircuitErrorLocationStackFrame.operator !=`, `CircuitErrorLocationStackFrame.operator ==`: simulators/matched_error:derive CircuitErrorLocationStackFrame PartialEq
- `CircuitErrorLocationStackFrame.operator <`: simulators/matched_error:derive CircuitErrorLocationStackFrame PartialOrd
- `CircuitTargetsInsideInstruction.operator !=`, `CircuitTargetsInsideInstruction.operator ==`: simulators/matched_error:derive CircuitTargetsInsideInstruction PartialEq
- `DemTargetWithCoords.operator !=`, `DemTargetWithCoords.operator ==`: simulators/matched_error:derive DemTargetWithCoords PartialEq
- `DemTargetWithCoords.operator <`: simulators/matched_error:derive DemTargetWithCoords PartialOrd
- `ExplainedError.operator !=`, `ExplainedError.operator ==`: simulators/matched_error:derive ExplainedError PartialEq
- `FlippedMeasurement.operator !=`, `FlippedMeasurement.operator ==`: simulators/matched_error:derive FlippedMeasurement PartialEq
- `FlippedMeasurement.operator <`: simulators/matched_error:derive FlippedMeasurement PartialOrd
- `GateTargetWithCoords.operator !=`, `GateTargetWithCoords.operator ==`: simulators/matched_error:derive GateTargetWithCoords PartialEq
- `GateTargetWithCoords.operator <`: simulators/matched_error:derive GateTargetWithCoords PartialOrd

**`simulators/measurements_to_detection_events`**

- `stream_measurements_to_detection_events_helper`: simulators/measurements_to_detection_events:stream_measurements_to_detection_events

**`simulators/sparse_rev_frame_tracker`**

- `_det_vec_is_equal_to_after_shift`: simulators/sparse_rev_frame_tracker:equal_after_shift
- `_rec_to_det_is_equal_to_after_shift`, `_vec_to_det_is_equal_to_after_shift`: simulators/sparse_rev_frame_tracker:all_equal_after_shift
- `operator <<`: simulators/sparse_rev_frame_tracker:str
- `SparseUnsignedRevFrameTracker.handle_gauge`, `SparseUnsignedRevFrameTracker.handle_xor_gauge`: simulators/sparse_rev_frame_tracker:record_anticommutations
- `SparseUnsignedRevFrameTracker.operator !=`, `SparseUnsignedRevFrameTracker.operator ==`: simulators/sparse_rev_frame_tracker:equals
- `SparseUnsignedRevFrameTracker.undo_I`: simulators/sparse_rev_frame_tracker:arm I
- `SparseUnsignedRevFrameTracker.undo_MXX_disjoint_segment`, `SparseUnsignedRevFrameTracker.undo_MYY_disjoint_segment`, `SparseUnsignedRevFrameTracker.undo_MZZ_disjoint_segment`: simulators/sparse_rev_frame_tracker:undo_disjoint_segment

**`simulators/tableau_simulator`**

- `perform_pauli_errors_via_correlated_errors`: simulators/tableau_simulator:pauli_channel

**`simulators/vector_simulator`**

- `mat_vec_mul`: simulators/vector_simulator:apply
- `operator <<`: simulators/vector_simulator:str

**`stabilizers/clifford_string`**

- `operator *`, `CliffordString.operator *`: stabilizers/clifford_string:mul
- `operator <<`: stabilizers/clifford_string:str
- `CliffordString.operator !=`, `CliffordString.operator ==`: stabilizers/clifford_string:equals
- `CliffordString.operator *=`: stabilizers/clifford_string:mul_assign
- `CliffordString.operator +`, `CliffordString.operator +=`: stabilizers/clifford_string:concat

**`stabilizers/flex_pauli_string`**

- `operator <<`: stabilizers/flex_pauli_string:str
- `parse_size_of_pauli_string_shorthand_if_sparse`: stabilizers/flex_pauli_string:sparse_size_of
- `FlexPauliString.operator !=`, `FlexPauliString.operator ==`: stabilizers/flex_pauli_string:equals
- `FlexPauliString.operator *`: stabilizers/flex_pauli_string:mul_assign
- `FlexPauliString.operator *=`: stabilizers/flex_pauli_string:mul_assign,stabilizers/flex_pauli_string:scale_assign
- `FlexPauliString.operator +`, `FlexPauliString.operator +=`: stabilizers/flex_pauli_string:concat_assign
- `FlexPauliString.operator /`, `FlexPauliString.operator /=`: stabilizers/flex_pauli_string:divide_assign

**`stabilizers/flow`**

- `operator <<`: stabilizers/flow:str
- `Flow.operator !=`, `Flow.operator ==`: stabilizers/flow:equals
- `Flow.operator *`: stabilizers/flow:mul
- `Flow.operator <`: stabilizers/flow:less_than

**`stabilizers/pauli_string`**

- `operator <<`: stabilizers/pauli_string:str
- `PauliString.operator !=`, `PauliString.operator ==`: stabilizers/pauli_string:equals
- `PauliString.operator <`: stabilizers/pauli_string:less_than
- `PauliString.operator =`: stabilizers/pauli_string:from_view
- `PauliString.operator PauliStringRef<W>`, `PauliString.ref`: stabilizers/pauli_string:ref_mut
- `PauliString.operator const PauliStringRef<W>`: stabilizers/pauli_string:view

**`stabilizers/pauli_string_ref`**

- `operator <<`, `PauliStringRef.str`: stabilizers/pauli_string_ref:text
- `PauliStringRef.after`: stabilizers/pauli_string_ref:after_circuit,stabilizers/pauli_string_ref:after_instruction
- `PauliStringRef.before`: stabilizers/pauli_string_ref:before_circuit,stabilizers/pauli_string_ref:before_instruction
- `PauliStringRef.do_tableau`: stabilizers/tableau:do_tableau
- `PauliStringRef.operator !=`, `PauliStringRef.operator ==`: stabilizers/pauli_string_ref:equals
- `PauliStringRef.operator *=`: stabilizers/pauli_string_ref:mul_assign
- `PauliStringRef.operator <`: stabilizers/pauli_string_ref:less_than
- `PauliStringRef.operator =`: stabilizers/pauli_string_ref:assign

**`stabilizers/tableau`**

- `operator <<`: stabilizers/tableau:str
- `truncated_bits_equals`, `truncated_tableau_equals`, `Tableau.operator !=`, `Tableau.operator ==`: stabilizers/tableau:equals
- `Tableau.operator ()`: stabilizers/tableau:eval
- `Tableau.operator +`: stabilizers/tableau:add
- `Tableau.operator +=`: stabilizers/tableau:add_assign
- `TableauHalf.operator []`: stabilizers/tableau:row

**`stabilizers/tableau_iter`**

- `TableauIterator.constraints_for_pauli_iterator`: stabilizers/tableau_iter:restart_iter
- `TableauIterator.operator =`: stabilizers/tableau_iter:derive TableauIterator Clone

**`stabilizers/tableau_specialized_prepend`**

- `operator *=`: stabilizers/tableau:mul_then_swap
- `Tableau.prepend_C_NXYZ`: stabilizers/tableau:prepend_C_NXYZ
- `Tableau.prepend_C_NZYX`: stabilizers/tableau:prepend_C_NZYX
- `Tableau.prepend_C_XNYZ`: stabilizers/tableau:prepend_C_XNYZ
- `Tableau.prepend_C_XYNZ`: stabilizers/tableau:prepend_C_XYNZ
- `Tableau.prepend_C_XYZ`: stabilizers/tableau:prepend_C_XYZ
- `Tableau.prepend_C_ZNYX`: stabilizers/tableau:prepend_C_ZNYX
- `Tableau.prepend_C_ZYNX`: stabilizers/tableau:prepend_C_ZYNX
- `Tableau.prepend_C_ZYX`: stabilizers/tableau:prepend_C_ZYX
- `Tableau.prepend_H_NXY`: stabilizers/tableau:prepend_H_NXY
- `Tableau.prepend_H_NXZ`: stabilizers/tableau:prepend_H_NXZ
- `Tableau.prepend_H_NYZ`: stabilizers/tableau:prepend_H_NYZ
- `Tableau.prepend_H_XY`: stabilizers/tableau:prepend_H_XY
- `Tableau.prepend_H_XZ`: stabilizers/tableau:prepend_H_XZ
- `Tableau.prepend_H_YZ`: stabilizers/tableau:prepend_H_YZ
- `Tableau.prepend_ISWAP`: stabilizers/tableau:prepend_ISWAP
- `Tableau.prepend_ISWAP_DAG`: stabilizers/tableau:prepend_ISWAP_DAG
- `Tableau.prepend_SQRT_X`: stabilizers/tableau:prepend_SQRT_X
- `Tableau.prepend_SQRT_XX`: stabilizers/tableau:prepend_SQRT_XX
- `Tableau.prepend_SQRT_XX_DAG`: stabilizers/tableau:prepend_SQRT_XX_DAG
- `Tableau.prepend_SQRT_X_DAG`: stabilizers/tableau:prepend_SQRT_X_DAG
- `Tableau.prepend_SQRT_Y`: stabilizers/tableau:prepend_SQRT_Y
- `Tableau.prepend_SQRT_YY`: stabilizers/tableau:prepend_SQRT_YY
- `Tableau.prepend_SQRT_YY_DAG`: stabilizers/tableau:prepend_SQRT_YY_DAG
- `Tableau.prepend_SQRT_Y_DAG`: stabilizers/tableau:prepend_SQRT_Y_DAG
- `Tableau.prepend_SQRT_Z`: stabilizers/tableau:prepend_SQRT_Z
- `Tableau.prepend_SQRT_ZZ`: stabilizers/tableau:prepend_SQRT_ZZ
- `Tableau.prepend_SQRT_ZZ_DAG`: stabilizers/tableau:prepend_SQRT_ZZ_DAG
- `Tableau.prepend_SQRT_Z_DAG`: stabilizers/tableau:prepend_SQRT_Z_DAG
- `Tableau.prepend_SWAP`: stabilizers/tableau:prepend_SWAP
- `Tableau.prepend_X`: stabilizers/tableau:prepend_X
- `Tableau.prepend_XCX`: stabilizers/tableau:prepend_XCX
- `Tableau.prepend_XCY`: stabilizers/tableau:prepend_XCY
- `Tableau.prepend_XCZ`: stabilizers/tableau:prepend_XCZ
- `Tableau.prepend_Y`: stabilizers/tableau:prepend_Y
- `Tableau.prepend_YCX`: stabilizers/tableau:prepend_YCX
- `Tableau.prepend_YCY`: stabilizers/tableau:prepend_YCY
- `Tableau.prepend_YCZ`: stabilizers/tableau:prepend_YCZ
- `Tableau.prepend_Z`: stabilizers/tableau:prepend_Z
- `Tableau.prepend_ZCX`: stabilizers/tableau:prepend_ZCX
- `Tableau.prepend_ZCY`: stabilizers/tableau:prepend_ZCY
- `Tableau.prepend_ZCZ`: stabilizers/tableau:prepend_ZCZ
- `Tableau.prepend_pauli_product`: stabilizers/tableau:prepend_pauli_product

**`util_bot/arg_parse`**

- `find_open_file_argument`: cmd/command_io:read_path_or_stdin
- `find_output_stream_argument`, `ostream_else_cout.stream`: cmd/command_io:new
- `parse_exact_double_from_null_terminated`: util_bot/arg_parse:strtof
- `split_view`: stabilizers/flow:split_on
- `try_parse_exact_uint64_t_from_string`: util_bot/arg_parse:parse_int64
- `write_indented`: cmd/command_help:write_indented
- `SubCommandHelp.str_help`, `SubCommandHelp.write_help`: cmd/command_help:str_help

**`util_bot/probability_util`**

- `externally_seeded_rng`, `optionally_seeded_rng`: cmd/command_sample:optionally_seeded_rng
- `sample_hit_indices`: util_bot/probability_util:for_samples

**`util_bot/str_util`**

- `operator <<`, `CommaSep.str`: util_bot/str_util:comma_sep

**`util_top/circuit_flow_generators`**

- `CircuitFlowGeneratorSolver.rows_with`: util_top/circuit_flow_generators:rows_with_term

**`util_top/circuit_inverse_qec`**

- `CircuitFlowReverser.build_and_move_final_inverted_circuit`: util_top/circuit_inverse_qec:circuit_inverse_qec
- `CircuitFlowReverser.do_feedback_capable_instruction`: util_top/circuit_inverse_qec:do_instruction
- `CircuitFlowReverser.recompute_active_terms`: util_top/circuit_inverse_qec:active_terms
- `CircuitFlowReverser.xor_flow_ends_into_tracker`, `CircuitFlowReverser.xor_flow_starts_into_tracker`: util_top/circuit_inverse_qec:build_inverted_flows,util_top/circuit_inverse_qec:xor_pauli_string_into_tracker
- `CircuitFlowReverser.xor_pauli_string_into_tracker_as_target`: util_top/circuit_inverse_qec:xor_pauli_string_into_tracker

**`util_top/export_crumble_url`**

- `write_crumble_name_with_args`: util_top/export_crumble_url:write_name_with_args

**`util_top/has_flow`**

- `_pauli_string_controlled_not`: util_top/has_flow:pauli_string_controlled_not
- `_sample_if_noiseless_circuit_has_stabilizer_flow`: util_top/has_flow:sample_if_noiseless_circuit_has_stabilizer_flow
- `operator <<`: lang:no `fn` of that name; nothing outside Stim's tests prints this type

**`util_top/reference_sample_tree`**

- `operator <<`: util_top/reference_sample_tree:str
- `ReferenceSampleTree.empty`: util_top/reference_sample_tree:is_empty
- `ReferenceSampleTree.operator !=`, `ReferenceSampleTree.operator ==`: util_top/reference_sample_tree:derive ReferenceSampleTree PartialEq
- `ReferenceSampleTree.operator []`: util_top/reference_sample_tree:bit

**`util_top/transform_without_feedback`**

- `WithoutFeedbackHelper.anticommuting_sensitivity_at`: util_top/transform_without_feedback:undo_gate

**stim.pyi: Circuit**

- `Circuit.__add__`, `Circuit.__iadd__`: circuit/circuit:append
- `Circuit.__eq__`, `Circuit.__ne__`: circuit/circuit:equals
- `Circuit.__getitem__`: circuit/circuit:py_get_slice
- `Circuit.__imul__`, `Circuit.__mul__`, `Circuit.__rmul__`: circuit/circuit:repeated
- `Circuit.__init__`, `Circuit.__repr__`: none:Python's constructor or repr form
- `Circuit.__len__`: circuit/circuit:field operations
- `Circuit.__str__`: circuit/circuit:str
- `Circuit.append`: circuit/circuit:safe_append,circuit/circuit:append_repeat_block,circuit/circuit:append
- `Circuit.append_from_stim_program_text`: circuit/circuit:append_from_text
- `Circuit.append_operation`: circuit/circuit:safe_append
- `Circuit.approx_equals`: circuit/circuit:approx_equals
- `Circuit.clear`: circuit/circuit:clear
- `Circuit.compile_detector_sampler`: simulators/frame_simulator_util:sample_batch_detection_events
- `Circuit.compile_m2d_converter`: simulators/measurements_to_detection_events:measurements_to_detection_events
- `Circuit.compile_sampler`: simulators/frame_simulator_util:sample_batch_measurements
- `Circuit.copy`: circuit/circuit:derive Circuit Clone
- `Circuit.count_determined_measurements`: util_top/count_determined_measurements:count_determined_measurements
- `Circuit.decomposed`: util_top/simplified_circuit:simplified_circuit
- `Circuit.detecting_regions`: util_top/circuit_to_detecting_regions:circuit_to_detecting_regions
- `Circuit.detector_error_model`: util_top/circuit_to_dem:circuit_to_dem
- `Circuit.diagram`: none:diagrams are not in the port; `diagram` is refused
- `Circuit.explain_detector_error_model_errors`: simulators/error_matcher:explain_errors_from_circuit
- `Circuit.flattened`: circuit/circuit:flattened
- `Circuit.flattened_operations`: circuit/circuit:for_each_operation
- `Circuit.flow_generators`: util_top/circuit_flow_generators:circuit_flow_generators
- `Circuit.from_file`: circuit/circuit:from_file
- `Circuit.generated`: cmd/command_gen:generate_circuit
- `Circuit.get_detector_coordinates`: circuit/circuit:get_detector_coordinates
- `Circuit.get_final_qubit_coordinates`: circuit/circuit:get_final_qubit_coords
- `Circuit.has_all_flows`: util_top/has_flow:sample_if_circuit_has_stabilizer_flows,util_top/has_flow:check_if_circuit_has_unsigned_stabilizer_flows
- `Circuit.has_flow`: util_top/has_flow:sample_if_circuit_has_stabilizer_flows
- `Circuit.insert`: circuit/circuit:safe_insert,circuit/circuit:safe_insert_circuit,circuit/circuit:safe_insert_repeat_block
- `Circuit.inverse`: circuit/circuit_inverse:circuit_inverse
- `Circuit.likeliest_error_sat_problem`: search/sat/wcnf:likeliest_error_sat_problem
- `Circuit.missing_detectors`: util_top/missing_detectors:missing_detectors
- `Circuit.num_detectors`, `Circuit.num_measurements`, `Circuit.num_observables`, `Circuit.num_sweep_bits`, `Circuit.num_ticks`: circuit/circuit:compute_stats
- `Circuit.num_qubits`: circuit/circuit:count_qubits
- `Circuit.pop`: circuit/circuit:pop
- `Circuit.reference_detector_and_observable_signs`: cmd/command_sample:reference_detector_and_observable_signs
- `Circuit.reference_sample`: cmd/command_sample:reference_sample
- `Circuit.search_for_undetectable_logical_errors`: search/hyper/algo:find_undetectable_logical_error
- `Circuit.shortest_error_sat_problem`: search/sat/wcnf:shortest_error_sat_problem
- `Circuit.shortest_graphlike_error`: search/graphlike/algo:shortest_graphlike_undetectable_logical_error
- `Circuit.solve_flow_measurements`: util_top/circuit_flow_generators:solve_for_flow_measurements
- `Circuit.time_reversed_for_flows`: util_top/circuit_inverse_qec:circuit_inverse_qec
- `Circuit.to_crumble_url`: util_top/export_crumble_url:export_crumble_url
- `Circuit.to_file`: circuit/circuit:to_file
- `Circuit.to_qasm`: util_top/export_qasm:export_open_qasm
- `Circuit.to_quirk_url`: util_top/export_quirk_url:export_quirk_url
- `Circuit.to_tableau`: util_top/circuit_vs_tableau:circuit_to_tableau
- `Circuit.with_inlined_feedback`: util_top/transform_without_feedback:circuit_with_inlined_feedback
- `Circuit.without_noise`: circuit/circuit:without_noise
- `Circuit.without_tags`: circuit/circuit:without_tags

**stim.pyi: CircuitErrorLocation**

- `CircuitErrorLocation.__init__`: none:Python's constructor or repr form
- `CircuitErrorLocation.flipped_measurement`: simulators/matched_error:field flipped_measurement
- `CircuitErrorLocation.flipped_pauli_product`: simulators/matched_error:field flipped_pauli_product
- `CircuitErrorLocation.instruction_targets`: simulators/matched_error:field instruction_targets
- `CircuitErrorLocation.noise_tag`: simulators/matched_error:field noise_tag
- `CircuitErrorLocation.stack_frames`: simulators/matched_error:field stack_frames
- `CircuitErrorLocation.tick_offset`: simulators/matched_error:field tick_offset

**stim.pyi: CircuitErrorLocationStackFrame**

- `CircuitErrorLocationStackFrame.__init__`: none:Python's constructor or repr form
- `CircuitErrorLocationStackFrame.instruction_offset`: simulators/matched_error:field instruction_offset
- `CircuitErrorLocationStackFrame.instruction_repetitions_arg`: simulators/matched_error:field instruction_repetitions_arg
- `CircuitErrorLocationStackFrame.iteration_index`: simulators/matched_error:field iteration_index

**stim.pyi: CircuitInstruction**

- `CircuitInstruction.__eq__`, `CircuitInstruction.__ne__`: circuit/circuit:derive Operation PartialEq
- `CircuitInstruction.__init__`, `CircuitInstruction.__repr__`: none:Python's constructor or repr form
- `CircuitInstruction.__str__`: circuit/circuit_instruction:str
- `CircuitInstruction.gate_args_copy`: circuit/circuit:field args
- `CircuitInstruction.name`: gates/gates:field name
- `CircuitInstruction.num_measurements`: circuit/circuit_instruction:count_measurement_results
- `CircuitInstruction.tag`: circuit/circuit:field tag
- `CircuitInstruction.target_groups`: circuit/circuit_instruction:target_groups
- `CircuitInstruction.targets_copy`: circuit/circuit:field targets

**stim.pyi: CircuitRepeatBlock**

- `CircuitRepeatBlock.__eq__`, `CircuitRepeatBlock.__ne__`: circuit/circuit:equals
- `CircuitRepeatBlock.__init__`, `CircuitRepeatBlock.__repr__`: none:Python's constructor or repr form
- `CircuitRepeatBlock.body_copy`: circuit/circuit_instruction:repeat_block_body
- `CircuitRepeatBlock.name`: gates/gates:field name
- `CircuitRepeatBlock.num_measurements`: circuit/circuit_instruction:count_measurement_results
- `CircuitRepeatBlock.repeat_count`: circuit/circuit_instruction:repeat_block_rep_count
- `CircuitRepeatBlock.tag`: circuit/circuit:field tag

**stim.pyi: CircuitTargetsInsideInstruction**

- `CircuitTargetsInsideInstruction.__init__`: none:Python's constructor or repr form
- `CircuitTargetsInsideInstruction.args`: simulators/matched_error:field args
- `CircuitTargetsInsideInstruction.gate`: simulators/matched_error:field gate_type
- `CircuitTargetsInsideInstruction.tag`: simulators/matched_error:field noise_tag,simulators/matched_error:field gate_tag
- `CircuitTargetsInsideInstruction.target_range_end`: simulators/matched_error:field target_range_end
- `CircuitTargetsInsideInstruction.target_range_start`: simulators/matched_error:field target_range_start
- `CircuitTargetsInsideInstruction.targets_in_range`: simulators/matched_error:field targets_in_range

**stim.pyi: CliffordString**

- `CliffordString.__add__`, `CliffordString.__iadd__`: stabilizers/clifford_string:concat
- `CliffordString.__eq__`, `CliffordString.__ne__`: stabilizers/clifford_string:equals
- `CliffordString.__getitem__`: stabilizers/clifford_string:py_get_slice,stabilizers/clifford_string:gate_at
- `CliffordString.__imul__`: stabilizers/clifford_string:mul_assign,stabilizers/clifford_string:repeat
- `CliffordString.__init__`, `CliffordString.__repr__`: none:Python's constructor or repr form
- `CliffordString.__ipow__`, `CliffordString.__pow__`: stabilizers/clifford_string:ipow
- `CliffordString.__len__`: stabilizers/clifford_string:field num_qubits
- `CliffordString.__mul__`, `CliffordString.__rmul__`: stabilizers/clifford_string:mul,stabilizers/clifford_string:repeat
- `CliffordString.__setitem__`: stabilizers/clifford_string:set_gate_at
- `CliffordString.__str__`: stabilizers/clifford_string:py_str
- `CliffordString.all_cliffords_string`: stabilizers/clifford_string:all_cliffords_string
- `CliffordString.copy`: stabilizers/clifford_string:derive CliffordString Clone
- `CliffordString.random`: stabilizers/clifford_string:random
- `CliffordString.x_outputs`: stabilizers/clifford_string:x_outputs
- `CliffordString.y_outputs`: stabilizers/clifford_string:y_outputs_and_signs
- `CliffordString.z_outputs`: stabilizers/clifford_string:z_outputs

**stim.pyi: CompiledDemSampler**

- `CompiledDemSampler.sample`: simulators/dem_sampler:resample_shots
- `CompiledDemSampler.sample_write`: simulators/dem_sampler:sample_write

**stim.pyi: CompiledDetectorSampler**

- `CompiledDetectorSampler.__init__`, `CompiledDetectorSampler.__repr__`: none:Python's constructor or repr form
- `CompiledDetectorSampler.sample`, `CompiledDetectorSampler.sample_bit_packed`: simulators/frame_simulator_util:sample_batch_detection_events
- `CompiledDetectorSampler.sample_write`: simulators/frame_simulator_util:sample_batch_detection_events_writing_results_to_disk

**stim.pyi: CompiledMeasurementSampler**

- `CompiledMeasurementSampler.__init__`, `CompiledMeasurementSampler.__repr__`: none:Python's constructor or repr form
- `CompiledMeasurementSampler.sample`, `CompiledMeasurementSampler.sample_bit_packed`: simulators/frame_simulator_util:sample_batch_measurements
- `CompiledMeasurementSampler.sample_write`: simulators/frame_simulator_util:sample_batch_measurements_writing_results_to_disk

**stim.pyi: CompiledMeasurementsToDetectionEventsConverter**

- `CompiledMeasurementsToDetectionEventsConverter.__init__`, `CompiledMeasurementsToDetectionEventsConverter.__repr__`: none:Python's constructor or repr form
- `CompiledMeasurementsToDetectionEventsConverter.convert`: simulators/measurements_to_detection_events:measurements_to_detection_events
- `CompiledMeasurementsToDetectionEventsConverter.convert_file`: simulators/measurements_to_detection_events:stream_measurements_to_detection_events

**stim.pyi: DemInstruction**

- `DemInstruction.__eq__`, `DemInstruction.__ne__`: dem/dem_instruction:equals
- `DemInstruction.__init__`, `DemInstruction.__repr__`: none:Python's constructor or repr form
- `DemInstruction.__str__`: dem/dem_instruction:text
- `DemInstruction.args_copy`: dem/detector_error_model:field args
- `DemInstruction.tag`: dem/detector_error_model:field tag
- `DemInstruction.target_groups`: dem/dem_instruction:for_separated_targets
- `DemInstruction.targets_copy`: dem/detector_error_model:field targets
- `DemInstruction.type`: dem/dem_instruction:field kind

**stim.pyi: DemRepeatBlock**

- `DemRepeatBlock.__eq__`, `DemRepeatBlock.__ne__`: dem/detector_error_model:derive DetectorErrorModel PartialEq
- `DemRepeatBlock.__init__`, `DemRepeatBlock.__repr__`: none:Python's constructor or repr form
- `DemRepeatBlock.body_copy`: dem/dem_instruction:repeat_block_body
- `DemRepeatBlock.repeat_count`: dem/dem_instruction:repeat_block_rep_count
- `DemRepeatBlock.type`: dem/dem_instruction:derive DemInstructionType PartialEq

**stim.pyi: DemTarget**

- `DemTarget.__eq__`, `DemTarget.__ne__`: dem/dem_instruction:derive DemTarget PartialEq
- `DemTarget.__init__`, `DemTarget.__repr__`: none:Python's constructor or repr form
- `DemTarget.__str__`: dem/dem_instruction:text
- `DemTarget.is_logical_observable_id`: dem/dem_instruction:is_observable_id
- `DemTarget.is_relative_detector_id`: dem/dem_instruction:is_relative_detector_id
- `DemTarget.is_separator`: dem/dem_instruction:is_separator
- `DemTarget.logical_observable_id`: dem/dem_instruction:observable_id
- `DemTarget.relative_detector_id`: dem/dem_instruction:relative_detector_id
- `DemTarget.separator`: dem/dem_instruction:separator
- `DemTarget.val`: dem/dem_instruction:val

**stim.pyi: DemTargetWithCoords**

- `DemTargetWithCoords.__init__`: none:Python's constructor or repr form
- `DemTargetWithCoords.coords`: simulators/matched_error:field coords
- `DemTargetWithCoords.dem_target`: simulators/matched_error:field dem_target

**stim.pyi: DetectorErrorModel**

- `DetectorErrorModel.__add__`: dem/detector_error_model:add
- `DetectorErrorModel.__eq__`, `DetectorErrorModel.__ne__`: dem/detector_error_model:derive DetectorErrorModel PartialEq
- `DetectorErrorModel.__getitem__`: dem/detector_error_model:py_get_slice
- `DetectorErrorModel.__iadd__`: dem/detector_error_model:add_assign
- `DetectorErrorModel.__imul__`: dem/detector_error_model:mul_assign
- `DetectorErrorModel.__init__`, `DetectorErrorModel.__repr__`: none:Python's constructor or repr form
- `DetectorErrorModel.__len__`: dem/detector_error_model:field instructions
- `DetectorErrorModel.__mul__`, `DetectorErrorModel.__rmul__`: dem/detector_error_model:mul
- `DetectorErrorModel.__str__`: dem/detector_error_model:text
- `DetectorErrorModel.append`: dem/detector_error_model:try_append_dem_instruction,dem/detector_error_model:append_repeat_block
- `DetectorErrorModel.approx_equals`: dem/detector_error_model:approx_equals
- `DetectorErrorModel.clear`: dem/detector_error_model:clear
- `DetectorErrorModel.compile_sampler`: simulators/dem_sampler:new
- `DetectorErrorModel.copy`: dem/detector_error_model:derive DetectorErrorModel Clone
- `DetectorErrorModel.diagram`: none:diagrams are not in the port; `diagram` is refused
- `DetectorErrorModel.flattened`: dem/detector_error_model:flattened
- `DetectorErrorModel.from_file`: dem/detector_error_model:from_file
- `DetectorErrorModel.get_detector_coordinates`: dem/detector_error_model:get_detector_coordinates
- `DetectorErrorModel.num_detectors`: dem/detector_error_model:count_detectors
- `DetectorErrorModel.num_errors`: dem/detector_error_model:count_errors
- `DetectorErrorModel.num_observables`: dem/detector_error_model:count_observables
- `DetectorErrorModel.rounded`: dem/detector_error_model:rounded
- `DetectorErrorModel.shortest_graphlike_error`: search/graphlike/algo:shortest_graphlike_undetectable_logical_error
- `DetectorErrorModel.to_file`: dem/detector_error_model:to_file
- `DetectorErrorModel.without_tags`: dem/detector_error_model:without_tags

**stim.pyi: ExplainedError**

- `ExplainedError.__init__`: none:Python's constructor or repr form
- `ExplainedError.circuit_error_locations`: simulators/matched_error:field circuit_error_locations
- `ExplainedError.dem_error_terms`: simulators/matched_error:field dem_error_terms

**stim.pyi: FlipSimulator**

- `FlipSimulator.__init__`: none:Python's constructor or repr form
- `FlipSimulator.append_measurement_flips`: simulators/frame_simulator:append_measurement_flips
- `FlipSimulator.batch_size`: simulators/frame_simulator:field batch_size
- `FlipSimulator.broadcast_pauli_errors`: simulators/frame_simulator:broadcast_pauli_errors
- `FlipSimulator.clear`: simulators/frame_simulator:reset_all
- `FlipSimulator.copy`: simulators/frame_simulator:derive FrameSimulator Clone
- `FlipSimulator.do`: simulators/frame_simulator:safe_do_instruction,simulators/frame_simulator:do_circuit
- `FlipSimulator.generate_bernoulli_samples`: util_bot/probability_util:biased_randomize_bits
- `FlipSimulator.get_detector_flips`, `FlipSimulator.num_detectors`: simulators/frame_simulator:field det_record
- `FlipSimulator.get_measurement_flips`, `FlipSimulator.num_measurements`: simulators/frame_simulator:field m_record
- `FlipSimulator.get_observable_flips`, `FlipSimulator.num_observables`: simulators/frame_simulator:field obs_record
- `FlipSimulator.num_qubits`: simulators/frame_simulator:field num_qubits
- `FlipSimulator.peek_pauli_flips`: simulators/frame_simulator:get_frame
- `FlipSimulator.set_pauli_flip`: simulators/frame_simulator:set_pauli_flip
- `FlipSimulator.to_numpy`: none:NumPy arrays

**stim.pyi: FlippedMeasurement**

- `FlippedMeasurement.__init__`: none:Python's constructor or repr form
- `FlippedMeasurement.observable`: simulators/matched_error:field measured_observable
- `FlippedMeasurement.record_index`: simulators/matched_error:field measurement_record_index

**stim.pyi: Flow**

- `Flow.__eq__`, `Flow.__ne__`: stabilizers/flow:equals
- `Flow.__init__`, `Flow.__repr__`: none:Python's constructor or repr form
- `Flow.__mul__`: stabilizers/flow:mul
- `Flow.__str__`: stabilizers/flow:str
- `Flow.included_observables_copy`: stabilizers/flow:field observables
- `Flow.input_copy`: stabilizers/flow:field input
- `Flow.measurements_copy`: stabilizers/flow:field measurements
- `Flow.output_copy`: stabilizers/flow:field output

**stim.pyi: GateData**

- `GateData.__eq__`, `GateData.__ne__`: gates/gate_type:derive GateType PartialEq
- `GateData.__init__`, `GateData.__repr__`: none:Python's constructor or repr form
- `GateData.__str__`: none:Python's description text, a NumPy matrix in it
- `GateData.aliases`: gates/gates:aliases
- `GateData.flows`: gates/gates:flows
- `GateData.generalized_inverse`: gates/gates:generalized_inverse
- `GateData.hadamard_conjugated`: gates/gates:hadamard_conjugated
- `GateData.inverse`: gates/gates:inverse
- `GateData.is_noisy_gate`: gates/gate_type:field GATE_IS_NOISY
- `GateData.is_reset`: gates/gate_type:field GATE_IS_RESET
- `GateData.is_single_qubit_gate`: gates/gate_type:field GATE_IS_SINGLE_QUBIT_GATE
- `GateData.is_symmetric_gate`: gates/gates:is_symmetric
- `GateData.is_two_qubit_gate`: gates/gate_type:field GATE_TARGETS_PAIRS
- `GateData.is_unitary`: gates/gate_type:field GATE_IS_UNITARY
- `GateData.name`: gates/gates:field name
- `GateData.num_parens_arguments_range`: gates/gates:field arg_count
- `GateData.produces_measurements`: gates/gate_type:field GATE_PRODUCES_RESULTS
- `GateData.tableau`: gates/gates:tableau
- `GateData.takes_measurement_record_targets`: gates/gate_type:field GATE_CAN_TARGET_BITS,gates/gate_type:field GATE_ONLY_TARGETS_MEASUREMENT_RECORD
- `GateData.takes_pauli_targets`: gates/gate_type:field GATE_TARGETS_PAULI_STRING
- `GateData.unitary_matrix`: gates/gates:unitary

**stim.pyi: GateTarget**

- `GateTarget.__eq__`, `GateTarget.__ne__`: circuit/gate_target:derive GateTarget PartialEq
- `GateTarget.__init__`, `GateTarget.__repr__`: none:Python's constructor or repr form
- `GateTarget.is_combiner`: circuit/gate_target:is_combiner
- `GateTarget.is_inverted_result_target`: circuit/gate_target:is_inverted_result_target
- `GateTarget.is_measurement_record_target`: circuit/gate_target:is_measurement_record_target
- `GateTarget.is_qubit_target`: circuit/gate_target:is_qubit_target
- `GateTarget.is_sweep_bit_target`: circuit/gate_target:is_sweep_bit_target
- `GateTarget.is_x_target`: circuit/gate_target:is_x_target
- `GateTarget.is_y_target`: circuit/gate_target:is_y_target
- `GateTarget.is_z_target`: circuit/gate_target:is_z_target
- `GateTarget.pauli_type`: circuit/gate_target:pauli_type
- `GateTarget.qubit_value`: circuit/gate_target:qubit_value
- `GateTarget.value`: circuit/gate_target:value

**stim.pyi: GateTargetWithCoords**

- `GateTargetWithCoords.__init__`: none:Python's constructor or repr form
- `GateTargetWithCoords.coords`: simulators/matched_error:field coords
- `GateTargetWithCoords.gate_target`: simulators/matched_error:field gate_target

**stim.pyi: PauliString**

- `PauliString.__add__`, `PauliString.__iadd__`: stabilizers/flex_pauli_string:concat_assign
- `PauliString.__eq__`, `PauliString.__ne__`: stabilizers/flex_pauli_string:equals
- `PauliString.__getitem__`: stabilizers/pauli_string:py_get_item,stabilizers/pauli_string:py_get_slice
- `PauliString.__imul__`, `PauliString.__mul__`: stabilizers/flex_pauli_string:mul_assign,stabilizers/flex_pauli_string:repeat_assign
- `PauliString.__init__`, `PauliString.__repr__`: none:Python's constructor or repr form
- `PauliString.__itruediv__`, `PauliString.__truediv__`: stabilizers/flex_pauli_string:divide_assign
- `PauliString.__len__`: stabilizers/pauli_string:field num_qubits
- `PauliString.__neg__`: stabilizers/flex_pauli_string:scale_assign
- `PauliString.__pos__`: stabilizers/flex_pauli_string:derive FlexPauliString Clone
- `PauliString.__rmul__`: stabilizers/flex_pauli_string:scale_assign,stabilizers/flex_pauli_string:repeat_assign
- `PauliString.__setitem__`: stabilizers/pauli_string_ref:set
- `PauliString.__str__`: stabilizers/flex_pauli_string:str
- `PauliString.after`: stabilizers/pauli_string_ref:after_circuit,stabilizers/pauli_string_ref:after_instruction,stabilizers/tableau:after_tableau
- `PauliString.before`: stabilizers/pauli_string_ref:before_circuit,stabilizers/pauli_string_ref:before_instruction,stabilizers/tableau:before_tableau
- `PauliString.commutes`: stabilizers/pauli_string_ref:commutes
- `PauliString.copy`: stabilizers/pauli_string:derive PauliString Clone
- `PauliString.extended_product`: stabilizers/flex_pauli_string:extended_product
- `PauliString.from_numpy`, `PauliString.to_numpy`: none:NumPy arrays
- `PauliString.from_unitary_matrix`: stabilizers/flex_pauli_string:from_unitary_matrix
- `PauliString.iter_all`: stabilizers/pauli_string_iter:new
- `PauliString.pauli_indices`: stabilizers/pauli_string_ref:pauli_indices
- `PauliString.random`: stabilizers/pauli_string:random
- `PauliString.sign`: stabilizers/pauli_string:field sign
- `PauliString.to_tableau`: stabilizers/tableau:from_pauli_string
- `PauliString.to_unitary_matrix`: stabilizers/flex_pauli_string:to_unitary_matrix
- `PauliString.weight`: stabilizers/pauli_string_ref:weight

**stim.pyi: PauliStringIterator**

- `PauliStringIterator.__iter__`, `PauliStringIterator.__next__`: stabilizers/pauli_string_iter:iter_next

**stim.pyi: Tableau**

- `Tableau.__add__`: stabilizers/tableau:add
- `Tableau.__call__`: stabilizers/tableau:eval
- `Tableau.__eq__`, `Tableau.__ne__`: stabilizers/tableau:equals
- `Tableau.__iadd__`: stabilizers/tableau:add_assign
- `Tableau.__init__`, `Tableau.__repr__`: none:Python's constructor or repr form
- `Tableau.__len__`: stabilizers/tableau:field num_qubits
- `Tableau.__mul__`, `Tableau.then`: stabilizers/tableau:then
- `Tableau.__pow__`: stabilizers/tableau:raised_to
- `Tableau.__str__`: stabilizers/tableau:str
- `Tableau.append`: stabilizers/tableau:inplace_scatter_append
- `Tableau.copy`: stabilizers/tableau:derive Tableau Clone
- `Tableau.from_circuit`: util_top/circuit_vs_tableau:circuit_to_tableau
- `Tableau.from_conjugated_generators`: stabilizers/tableau:from_conjugated_generators
- `Tableau.from_named_gate`: stabilizers/tableau:gate_tableau
- `Tableau.from_numpy`, `Tableau.to_numpy`: none:NumPy arrays
- `Tableau.from_stabilizers`: util_top/stabilizers_to_tableau:stabilizers_to_tableau
- `Tableau.from_state_vector`: util_top/circuit_vs_amplitudes:stabilizer_state_vector_to_circuit,util_top/circuit_vs_tableau:circuit_to_tableau
- `Tableau.from_unitary_matrix`: util_top/stabilizers_vs_amplitudes:unitary_to_tableau
- `Tableau.inverse`: stabilizers/tableau:inverse
- `Tableau.inverse_x_output`: stabilizers/tableau:inverse_x_output
- `Tableau.inverse_x_output_pauli`: stabilizers/tableau:inverse_x_output_pauli_xyz
- `Tableau.inverse_y_output`: stabilizers/tableau:inverse_y_output
- `Tableau.inverse_y_output_pauli`: stabilizers/tableau:inverse_y_output_pauli_xyz
- `Tableau.inverse_z_output`: stabilizers/tableau:inverse_z_output
- `Tableau.inverse_z_output_pauli`: stabilizers/tableau:inverse_z_output_pauli_xyz
- `Tableau.iter_all`: stabilizers/tableau_iter:new
- `Tableau.prepend`: stabilizers/tableau:inplace_scatter_prepend
- `Tableau.random`: stabilizers/tableau:random
- `Tableau.to_circuit`: util_top/circuit_vs_tableau:tableau_to_circuit
- `Tableau.to_pauli_string`: stabilizers/tableau:to_pauli_string
- `Tableau.to_stabilizers`: stabilizers/tableau:stabilizers
- `Tableau.to_state_vector`: util_top/circuit_vs_tableau:tableau_to_circuit,util_top/circuit_vs_amplitudes:circuit_to_output_state_vector
- `Tableau.to_unitary_matrix`: stabilizers/tableau:to_flat_unitary_matrix
- `Tableau.x_output`, `Tableau.x_sign`: stabilizers/tableau:field xs
- `Tableau.x_output_pauli`: stabilizers/tableau:x_output_pauli_xyz
- `Tableau.y_output`, `Tableau.y_sign`: stabilizers/tableau:y_output
- `Tableau.y_output_pauli`: stabilizers/tableau:y_output_pauli_xyz
- `Tableau.z_output`, `Tableau.z_sign`: stabilizers/tableau:field zs
- `Tableau.z_output_pauli`: stabilizers/tableau:z_output_pauli_xyz

**stim.pyi: TableauIterator**

- `TableauIterator.__iter__`, `TableauIterator.__next__`: stabilizers/tableau_iter:iter_next

**stim.pyi: TableauSimulator**

- `TableauSimulator.__init__`: none:Python's constructor or repr form
- `TableauSimulator.c_xyz`: simulators/tableau_simulator:do_C_XYZ
- `TableauSimulator.c_zyx`: simulators/tableau_simulator:do_C_ZYX
- `TableauSimulator.canonical_stabilizers`: simulators/tableau_simulator:canonical_stabilizers
- `TableauSimulator.cnot`, `TableauSimulator.cx`, `TableauSimulator.zcx`: simulators/tableau_simulator:do_ZCX
- `TableauSimulator.copy`: simulators/tableau_simulator:derive TableauSimulator Clone
- `TableauSimulator.current_inverse_tableau`, `TableauSimulator.set_inverse_tableau`: simulators/tableau_simulator:field inv_state
- `TableauSimulator.current_measurement_record`: simulators/tableau_simulator:field measurement_record
- `TableauSimulator.cy`, `TableauSimulator.zcy`: simulators/tableau_simulator:do_ZCY
- `TableauSimulator.cz`, `TableauSimulator.zcz`: simulators/tableau_simulator:do_ZCZ
- `TableauSimulator.depolarize1`: simulators/tableau_simulator:do_DEPOLARIZE1
- `TableauSimulator.depolarize2`: simulators/tableau_simulator:do_DEPOLARIZE2
- `TableauSimulator.do`: simulators/tableau_simulator:do_gate,simulators/tableau_simulator:safe_do_circuit
- `TableauSimulator.do_circuit`: simulators/tableau_simulator:safe_do_circuit
- `TableauSimulator.do_pauli_string`: simulators/tableau_simulator:paulis
- `TableauSimulator.do_tableau`: simulators/tableau_simulator:apply_tableau
- `TableauSimulator.h`, `TableauSimulator.h_xz`: simulators/tableau_simulator:do_H_XZ
- `TableauSimulator.h_xy`: simulators/tableau_simulator:do_H_XY
- `TableauSimulator.h_yz`: simulators/tableau_simulator:do_H_YZ
- `TableauSimulator.iswap`: simulators/tableau_simulator:do_ISWAP
- `TableauSimulator.iswap_dag`: simulators/tableau_simulator:do_ISWAP_DAG
- `TableauSimulator.measure`, `TableauSimulator.measure_many`: simulators/tableau_simulator:do_MZ
- `TableauSimulator.measure_kickback`: simulators/tableau_simulator:measure_kickback_z
- `TableauSimulator.measure_observable`: simulators/tableau_simulator:measure_pauli_string
- `TableauSimulator.num_qubits`: simulators/tableau_simulator:field num_qubits,simulators/tableau_simulator:field inv_state
- `TableauSimulator.peek_bloch`: simulators/tableau_simulator:peek_bloch
- `TableauSimulator.peek_observable_expectation`: simulators/tableau_simulator:peek_observable_expectation
- `TableauSimulator.peek_x`: simulators/tableau_simulator:peek_x
- `TableauSimulator.peek_y`: simulators/tableau_simulator:peek_y
- `TableauSimulator.peek_z`: simulators/tableau_simulator:peek_z
- `TableauSimulator.postselect_observable`: simulators/tableau_simulator:postselect_observable
- `TableauSimulator.postselect_x`: simulators/tableau_simulator:postselect_x
- `TableauSimulator.postselect_y`: simulators/tableau_simulator:postselect_y
- `TableauSimulator.postselect_z`: simulators/tableau_simulator:postselect_z
- `TableauSimulator.reset`, `TableauSimulator.reset_z`: simulators/tableau_simulator:do_RZ
- `TableauSimulator.reset_x`: simulators/tableau_simulator:do_RX
- `TableauSimulator.reset_y`: simulators/tableau_simulator:do_RY
- `TableauSimulator.s`: simulators/tableau_simulator:do_SQRT_Z
- `TableauSimulator.s_dag`: simulators/tableau_simulator:do_SQRT_Z_DAG
- `TableauSimulator.set_num_qubits`: simulators/tableau_simulator:set_num_qubits
- `TableauSimulator.set_state_from_stabilizers`: util_top/stabilizers_to_tableau:stabilizers_to_tableau,simulators/tableau_simulator:field inv_state
- `TableauSimulator.set_state_from_state_vector`: util_top/circuit_vs_amplitudes:stabilizer_state_vector_to_circuit,simulators/tableau_simulator:safe_do_circuit
- `TableauSimulator.sqrt_x`: simulators/tableau_simulator:do_SQRT_X
- `TableauSimulator.sqrt_x_dag`: simulators/tableau_simulator:do_SQRT_X_DAG
- `TableauSimulator.sqrt_y`: simulators/tableau_simulator:do_SQRT_Y
- `TableauSimulator.sqrt_y_dag`: simulators/tableau_simulator:do_SQRT_Y_DAG
- `TableauSimulator.state_vector`: simulators/tableau_simulator:to_state_vector
- `TableauSimulator.swap`: simulators/tableau_simulator:do_SWAP
- `TableauSimulator.x`: simulators/tableau_simulator:do_X
- `TableauSimulator.x_error`: simulators/tableau_simulator:do_X_ERROR
- `TableauSimulator.xcx`: simulators/tableau_simulator:do_XCX
- `TableauSimulator.xcy`: simulators/tableau_simulator:do_XCY
- `TableauSimulator.xcz`: simulators/tableau_simulator:do_XCZ
- `TableauSimulator.y`: simulators/tableau_simulator:do_Y
- `TableauSimulator.y_error`: simulators/tableau_simulator:do_Y_ERROR
- `TableauSimulator.ycx`: simulators/tableau_simulator:do_YCX
- `TableauSimulator.ycy`: simulators/tableau_simulator:do_YCY
- `TableauSimulator.ycz`: simulators/tableau_simulator:do_YCZ
- `TableauSimulator.z`: simulators/tableau_simulator:do_Z
- `TableauSimulator.z_error`: simulators/tableau_simulator:do_Z_ERROR

**stim.pyi: module functions**

- `stim.gate_data`: gates/gates:at
- `stim.main`: main_namespaced:main
- `stim.read_shot_data_file`: io/measure_record_reader:read_file_data_into_shot_table
- `stim.target_combined_paulis`: circuit/gate_target:target_combined_paulis
- `stim.target_combiner`: circuit/gate_target:combiner
- `stim.target_inv`: circuit/gate_target:target_inv
- `stim.target_logical_observable_id`: dem/dem_instruction:observable_id
- `stim.target_pauli`: circuit/gate_target:x,circuit/gate_target:y,circuit/gate_target:z
- `stim.target_rec`: circuit/gate_target:rec
- `stim.target_relative_detector_id`: dem/dem_instruction:relative_detector_id
- `stim.target_separator`: dem/dem_instruction:separator
- `stim.target_sweep_bit`: circuit/gate_target:sweep_bit
- `stim.target_x`: circuit/gate_target:x
- `stim.target_y`: circuit/gate_target:y
- `stim.target_z`: circuit/gate_target:z
- `stim.write_shot_data_file`: io/measure_record_writer:write_table_data
