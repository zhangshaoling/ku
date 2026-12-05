cmake_minimum_required(VERSION 3.25)
project(dao_kernel VERSION 1.3.0 LANGUAGES C CXX)

include(GNUInstallDirs)
include(CMakePackageConfigHelpers)
find_package(Python3 COMPONENTS Interpreter QUIET)
get_filename_component(DAO_COMPILER_DIR "${CMAKE_CXX_COMPILER}" DIRECTORY)

option(DAO_WARNINGS_AS_ERRORS "Treat compiler warnings as errors" ON)
option(DAO_ENABLE_SANITIZERS "Enable AddressSanitizer and UndefinedBehaviorSanitizer" OFF)
option(DAO_BUILD_FUZZER "Build the libFuzzer module loader target" OFF)

set(CMAKE_C_STANDARD 17)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")
set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/lib")
if(APPLE)
    set(CMAKE_INSTALL_RPATH "@loader_path/../${CMAKE_INSTALL_LIBDIR}")
elseif(UNIX)
    set(CMAKE_INSTALL_RPATH "$ORIGIN/../${CMAKE_INSTALL_LIBDIR}")
endif()

function(dao_enable_strict_warnings target)
    if(MSVC)
        target_compile_options(${target} PRIVATE /W4)
        if(DAO_WARNINGS_AS_ERRORS)
            target_compile_options(${target} PRIVATE /WX)
        endif()
    else()
        target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic -Wno-misleading-indentation)
        if(DAO_WARNINGS_AS_ERRORS)
            target_compile_options(${target} PRIVATE -Werror)
        endif()
    endif()
endfunction()

function(dao_enable_sanitizers target)
    if(DAO_ENABLE_SANITIZERS AND CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
        target_compile_options(${target} PRIVATE -fsanitize=address,undefined -fno-omit-frame-pointer)
        target_link_options(${target} PRIVATE -fsanitize=address,undefined)
    endif()
endfunction()

add_library(dao_kernel SHARED kernel/src/runtime.cpp)
target_include_directories(dao_kernel PUBLIC $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/kernel/include> $<INSTALL_INTERFACE:include>)
target_compile_definitions(dao_kernel PRIVATE DAO_KERNEL_SHARED DAO_KERNEL_BUILD)
target_compile_definitions(dao_kernel INTERFACE DAO_KERNEL_SHARED)
dao_enable_strict_warnings(dao_kernel)
dao_enable_sanitizers(dao_kernel)

add_library(dao_module_builder STATIC kernel/src/module_builder.cpp)
target_link_libraries(dao_module_builder PUBLIC dao_kernel)
target_include_directories(dao_module_builder PUBLIC $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/kernel/include> $<INSTALL_INTERFACE:include>)
dao_enable_strict_warnings(dao_module_builder)
dao_enable_sanitizers(dao_module_builder)


add_library(dao_disassembly STATIC kernel/src/disassemble.cpp)
target_link_libraries(dao_disassembly PUBLIC dao_kernel)
target_include_directories(dao_disassembly PUBLIC $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/kernel/include> $<INSTALL_INTERFACE:include>)
dao_enable_strict_warnings(dao_disassembly)
dao_enable_sanitizers(dao_disassembly)

add_executable(kernel_tests kernel/tests/kernel_tests.cpp)
target_link_libraries(kernel_tests PRIVATE dao_kernel dao_module_builder)
dao_enable_strict_warnings(kernel_tests)
dao_enable_sanitizers(kernel_tests)

add_executable(record_tests kernel/tests/record_tests.cpp)
target_link_libraries(record_tests PRIVATE dao_kernel dao_module_builder)
dao_enable_strict_warnings(record_tests)
dao_enable_sanitizers(record_tests)

add_executable(abi_smoke kernel/tests/abi_smoke.cpp)
target_link_libraries(abi_smoke PRIVATE dao_kernel dao_module_builder)
dao_enable_strict_warnings(abi_smoke)
dao_enable_sanitizers(abi_smoke)

add_executable(c_header_smoke kernel/tests/c_header_smoke.c)
target_link_libraries(c_header_smoke PRIVATE dao_kernel)
dao_enable_strict_warnings(c_header_smoke)
dao_enable_sanitizers(c_header_smoke)

add_executable(kernel_bench kernel/benchmarks/kernel_bench.cpp)
target_link_libraries(kernel_bench PRIVATE dao_kernel dao_module_builder)
dao_enable_strict_warnings(kernel_bench)
dao_enable_sanitizers(kernel_bench)

add_executable(disassemble_tests kernel/tests/disassemble_tests.cpp)
target_link_libraries(disassemble_tests PRIVATE dao_kernel dao_module_builder dao_disassembly)
dao_enable_strict_warnings(disassemble_tests)
dao_enable_sanitizers(disassemble_tests)

add_library(dao_assembly STATIC kernel/src/assemble.cpp)
target_include_directories(dao_assembly PUBLIC $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/kernel/include> $<INSTALL_INTERFACE:include>)
target_link_libraries(dao_assembly PUBLIC dao_module_builder)
dao_enable_strict_warnings(dao_assembly)
dao_enable_sanitizers(dao_assembly)

add_executable(assemble_tests kernel/tests/assemble_tests.cpp)
target_link_libraries(assemble_tests PRIVATE dao_kernel dao_module_builder dao_disassembly dao_assembly)
dao_enable_strict_warnings(assemble_tests)
dao_enable_sanitizers(assemble_tests)

add_executable(record_tooling_tests kernel/tests/record_tooling_tests.cpp)
target_link_libraries(record_tooling_tests PRIVATE dao_kernel dao_module_builder dao_disassembly dao_assembly)
dao_enable_strict_warnings(record_tooling_tests)
dao_enable_sanitizers(record_tooling_tests)

add_library(dao_ku_migration STATIC kernel/src/ku_migration.cpp)
target_include_directories(dao_ku_migration PUBLIC $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/kernel/include> $<INSTALL_INTERFACE:include>)
target_link_libraries(dao_ku_migration PUBLIC dao_kernel dao_module_builder dao_disassembly)
dao_enable_strict_warnings(dao_ku_migration)
dao_enable_sanitizers(dao_ku_migration)

add_library(dao_ku_selfhost STATIC kernel/src/selfhost.cpp)
target_include_directories(dao_ku_selfhost PUBLIC $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/kernel/include> $<INSTALL_INTERFACE:include>)
target_link_libraries(dao_ku_selfhost PUBLIC dao_kernel dao_module_builder dao_ku_migration)
dao_enable_strict_warnings(dao_ku_selfhost)
dao_enable_sanitizers(dao_ku_selfhost)

add_executable(ku_migration_tests kernel/tests/ku_migration_tests.cpp)
target_link_libraries(ku_migration_tests PRIVATE dao_kernel dao_module_builder dao_disassembly dao_assembly dao_ku_migration)
dao_enable_strict_warnings(ku_migration_tests)
dao_enable_sanitizers(ku_migration_tests)

add_executable(ku_std_math_tests kernel/tests/ku_std_math_tests.cpp)
target_link_libraries(ku_std_math_tests PRIVATE dao_kernel dao_module_builder dao_ku_migration)
dao_enable_strict_warnings(ku_std_math_tests)
dao_enable_sanitizers(ku_std_math_tests)

add_executable(ku_std_list_tests kernel/tests/ku_std_list_tests.cpp)
target_link_libraries(ku_std_list_tests PRIVATE dao_kernel dao_module_builder dao_ku_migration)
dao_enable_strict_warnings(ku_std_list_tests)
dao_enable_sanitizers(ku_std_list_tests)

add_executable(ku_std_error_tests kernel/tests/ku_std_error_tests.cpp)
target_link_libraries(ku_std_error_tests PRIVATE dao_kernel dao_module_builder dao_ku_migration)
dao_enable_strict_warnings(ku_std_error_tests)
dao_enable_sanitizers(ku_std_error_tests)

add_executable(ku_std_type_tests kernel/tests/ku_std_type_tests.cpp)
target_link_libraries(ku_std_type_tests PRIVATE dao_kernel dao_module_builder dao_ku_migration)
dao_enable_strict_warnings(ku_std_type_tests)
dao_enable_sanitizers(ku_std_type_tests)

add_executable(ku_legacy_parser_tests kernel/tests/ku_legacy_parser_tests.cpp)
target_link_libraries(ku_legacy_parser_tests PRIVATE dao_kernel dao_module_builder dao_ku_migration)
dao_enable_strict_warnings(ku_legacy_parser_tests)
dao_enable_sanitizers(ku_legacy_parser_tests)

add_executable(ku_legacy_task_queue_tests kernel/tests/ku_legacy_task_queue_tests.cpp)
target_link_libraries(ku_legacy_task_queue_tests PRIVATE dao_kernel dao_module_builder dao_ku_migration)
dao_enable_strict_warnings(ku_legacy_task_queue_tests)
dao_enable_sanitizers(ku_legacy_task_queue_tests)

add_executable(ku_std_fs_tests kernel/tests/ku_std_fs_tests.cpp)
target_link_libraries(ku_std_fs_tests PRIVATE dao_kernel dao_module_builder dao_ku_migration)
dao_enable_strict_warnings(ku_std_fs_tests)
dao_enable_sanitizers(ku_std_fs_tests)

add_executable(ku_std_debug_tests kernel/tests/ku_std_debug_tests.cpp)
target_link_libraries(ku_std_debug_tests PRIVATE dao_kernel dao_module_builder dao_ku_migration)
dao_enable_strict_warnings(ku_std_debug_tests)
dao_enable_sanitizers(ku_std_debug_tests)

add_executable(ku_std_string_tests kernel/tests/ku_std_string_tests.cpp)
target_link_libraries(ku_std_string_tests PRIVATE dao_kernel dao_module_builder dao_ku_migration)
dao_enable_strict_warnings(ku_std_string_tests)
dao_enable_sanitizers(ku_std_string_tests)

add_executable(ku_std_http_tests kernel/tests/ku_std_http_tests.cpp)
target_link_libraries(ku_std_http_tests PRIVATE dao_kernel dao_module_builder dao_ku_migration)
dao_enable_strict_warnings(ku_std_http_tests)
dao_enable_sanitizers(ku_std_http_tests)

add_executable(ku_std_lexer_tests kernel/tests/ku_std_lexer_tests.cpp)
target_link_libraries(ku_std_lexer_tests PRIVATE dao_kernel dao_module_builder dao_ku_migration)
dao_enable_strict_warnings(ku_std_lexer_tests)
dao_enable_sanitizers(ku_std_lexer_tests)

add_executable(selfhost_tests kernel/tests/selfhost_tests.cpp)
target_link_libraries(selfhost_tests PRIVATE dao_kernel dao_module_builder dao_ku_migration)
dao_enable_strict_warnings(selfhost_tests)
dao_enable_sanitizers(selfhost_tests)

add_executable(selfhost_builder_tests kernel/tests/selfhost_builder_tests.cpp)
target_link_libraries(selfhost_builder_tests PRIVATE dao_kernel dao_ku_selfhost)
dao_enable_strict_warnings(selfhost_builder_tests)
dao_enable_sanitizers(selfhost_builder_tests)

add_executable(module_abi_tests kernel/tests/module_abi_tests.cpp)
target_link_libraries(module_abi_tests PRIVATE dao_kernel dao_module_builder)
dao_enable_strict_warnings(module_abi_tests)
dao_enable_sanitizers(module_abi_tests)

add_library(dao_module_store STATIC kernel/src/module_store.cpp)
target_link_libraries(dao_module_store PUBLIC dao_kernel dao_ku_selfhost)
dao_enable_strict_warnings(dao_module_store)
dao_enable_sanitizers(dao_module_store)

add_executable(module_store_tests kernel/tests/module_store_tests.cpp)
add_executable(record_store_tests kernel/tests/record_store_tests.cpp)
target_link_libraries(record_store_tests PRIVATE dao_module_store)
dao_enable_strict_warnings(record_store_tests)
dao_enable_sanitizers(record_store_tests)
target_link_libraries(module_store_tests PRIVATE dao_module_store)
dao_enable_strict_warnings(module_store_tests)
dao_enable_sanitizers(module_store_tests)

add_executable(dao-module kernel/tools/module_cli.cpp)
target_link_libraries(dao-module PRIVATE dao_module_store)
dao_enable_strict_warnings(dao-module)
dao_enable_sanitizers(dao-module)

add_executable(dao-ku kernel/tools/ku_compile.cpp)
target_link_libraries(dao-ku PRIVATE dao_kernel dao_module_builder dao_ku_selfhost dao_module_store)
target_compile_definitions(dao-ku PRIVATE DAO_SELFHOST_COMPILER_SOURCE="${CMAKE_CURRENT_SOURCE_DIR}/kernel/selfhost/compiler.ku")
dao_enable_strict_warnings(dao-ku)
dao_enable_sanitizers(dao-ku)

set(DAO_CONFIG_MODULE "${CMAKE_BINARY_DIR}/config_validator.dao")
add_custom_command(OUTPUT "${DAO_CONFIG_MODULE}"
    COMMAND dao-ku "${CMAKE_SOURCE_DIR}/demos/config_validator.ku" "${DAO_CONFIG_MODULE}"
    DEPENDS dao-ku "${CMAKE_SOURCE_DIR}/demos/config_validator.ku"
    VERBATIM)
add_custom_target(ku_config_module DEPENDS "${DAO_CONFIG_MODULE}")
add_executable(ku-config kernel/tools/config_cli.cpp)
target_link_libraries(ku-config PRIVATE dao_kernel)
target_compile_definitions(ku-config PRIVATE DAO_CONFIG_MODULE="${DAO_CONFIG_MODULE}")
add_dependencies(ku-config ku_config_module)
dao_enable_strict_warnings(ku-config)
dao_enable_sanitizers(ku-config)

add_executable(dao-aot kernel/tools/aot.cpp)
target_link_libraries(dao-aot PRIVATE dao_disassembly)
dao_enable_strict_warnings(dao-aot)
dao_enable_sanitizers(dao-aot)

add_executable(aot_smoke kernel/tests/aot_smoke.cpp)
dao_enable_strict_warnings(aot_smoke)
dao_enable_sanitizers(aot_smoke)
if(CMAKE_DL_LIBS)
    target_link_libraries(aot_smoke PRIVATE ${CMAKE_DL_LIBS})
endif()

add_executable(aot_bench kernel/benchmarks/aot_bench.cpp)
dao_enable_strict_warnings(aot_bench)
dao_enable_sanitizers(aot_bench)
if(CMAKE_DL_LIBS)
    target_link_libraries(aot_bench PRIVATE ${CMAKE_DL_LIBS})
endif()

if(DAO_BUILD_FUZZER)
    if(NOT CMAKE_CXX_COMPILER_ID MATCHES "Clang")
        message(FATAL_ERROR "DAO_BUILD_FUZZER requires Clang and libFuzzer")
    endif()

    execute_process(
        COMMAND ${CMAKE_CXX_COMPILER} --print-resource-dir
        OUTPUT_VARIABLE DAO_CLANG_RESOURCE_DIR
        OUTPUT_STRIP_TRAILING_WHITESPACE
        COMMAND_ERROR_IS_FATAL ANY
    )
    set(DAO_FUZZER_RUNTIME
        "${DAO_CLANG_RESOURCE_DIR}/lib/windows/libclang_rt.fuzzer-x86_64.a")
    if(NOT EXISTS "${DAO_FUZZER_RUNTIME}")
        message(FATAL_ERROR "Clang libFuzzer runtime not found: ${DAO_FUZZER_RUNTIME}")
    endif()

    add_executable(dao_module_fuzz
        kernel/fuzz/module_fuzz.cpp
        kernel/src/runtime.cpp
    )
    target_include_directories(dao_module_fuzz PRIVATE kernel/include)
    target_compile_options(dao_module_fuzz PRIVATE
        -fsanitize-coverage=inline-8bit-counters,indirect-calls,trace-cmp,pc-table
    )
    target_link_libraries(dao_module_fuzz PRIVATE "${DAO_FUZZER_RUNTIME}")
    dao_enable_strict_warnings(dao_module_fuzz)
    dao_enable_sanitizers(dao_module_fuzz)

    add_executable(dao_fuzz_seed kernel/fuzz/seed_generator.cpp)
    target_link_libraries(dao_fuzz_seed PRIVATE dao_module_builder)
    dao_enable_strict_warnings(dao_fuzz_seed)
    dao_enable_sanitizers(dao_fuzz_seed)
endif()

enable_testing()
add_test(NAME kernel_conformance COMMAND kernel_tests)
add_test(NAME record_conformance COMMAND record_tests
    "${CMAKE_SOURCE_DIR}/docs/fixtures/record_r0/scalar_record_v3.hex")
add_test(NAME dynamic_cpp_abi COMMAND abi_smoke)
add_test(NAME pure_c_abi COMMAND c_header_smoke)
add_test(NAME disassemble COMMAND disassemble_tests)
add_test(NAME assemble COMMAND assemble_tests)
add_test(NAME record_tooling COMMAND record_tooling_tests)
add_test(NAME record_store COMMAND record_store_tests "${CMAKE_SOURCE_DIR}/kernel/selfhost/compiler.ku")
add_test(NAME ku_migration COMMAND ku_migration_tests)
add_test(NAME ku_selfhost_seed COMMAND selfhost_tests "${CMAKE_SOURCE_DIR}/kernel/selfhost/compiler.ku")
add_test(NAME ku_selfhost_builder COMMAND selfhost_builder_tests)
add_test(NAME module_abi COMMAND module_abi_tests)
add_test(NAME module_store COMMAND module_store_tests)
add_test(NAME module_cli_versions COMMAND ${CMAKE_COMMAND}
    "-DDAO_KU=$<TARGET_FILE:dao-ku>"
    "-DDAO_MODULE=$<TARGET_FILE:dao-module>"
    "-DWORK=${CMAKE_BINARY_DIR}/module_cli_versions"
    -P "${CMAKE_SOURCE_DIR}/kernel/tests/check_module_cli_versions.cmake")
set_tests_properties(module_store PROPERTIES
    ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
add_test(NAME ku_compile_stdlib COMMAND dao-ku
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/core.ku"
    "${CMAKE_BINARY_DIR}/stdlib_core.dao")
add_test(NAME ku_compile_identified_core COMMAND ${CMAKE_COMMAND}
    "-DDAO_KU=$<TARGET_FILE:dao-ku>"
    "-DSOURCE=${CMAKE_SOURCE_DIR}/kernel/stdlib/core.ku"
    "-DDEFAULT_OUTPUT=${CMAKE_BINARY_DIR}/stdlib_core_identified.dao"
    "-DRECOVERY_OUTPUT=${CMAKE_BINARY_DIR}/stdlib_core_identified_recovery.dao"
    "-DIDENTITY_NAME=ku:std/core"
    "-DIDENTITY_VERSION=1.0.0"
    -P "${CMAKE_SOURCE_DIR}/kernel/tests/check_ku_canonical_identity.cmake")
add_test(NAME module_identified_core COMMAND module_abi_tests
    "${CMAKE_BINARY_DIR}/stdlib_core_identified.dao")
set_tests_properties(module_identified_core PROPERTIES DEPENDS ku_compile_identified_core)
add_test(NAME ku_compile_std_math COMMAND dao-ku
    --recovery
    --identity ku:std/math 1.0.0
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/math.ku"
    "${CMAKE_BINARY_DIR}/stdlib_math.dao")
add_test(NAME ku_std_math COMMAND ku_std_math_tests
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/math.ku")
add_test(NAME ku_compile_std_list COMMAND ${CMAKE_COMMAND}
    "-DDAO_KU=$<TARGET_FILE:dao-ku>"
    "-DSOURCE=${CMAKE_SOURCE_DIR}/kernel/stdlib/list.ku"
    "-DDEFAULT_OUTPUT=${CMAKE_BINARY_DIR}/stdlib_list_identified.dao"
    "-DRECOVERY_OUTPUT=${CMAKE_BINARY_DIR}/stdlib_list_identified_recovery.dao"
    "-DIDENTITY_NAME=ku:std/list"
    "-DIDENTITY_VERSION=1.0.0"
    -P "${CMAKE_SOURCE_DIR}/kernel/tests/check_ku_canonical_identity.cmake")
add_test(NAME ku_std_list COMMAND ku_std_list_tests
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/list.ku"
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/type.ku")
add_test(NAME ku_compile_std_error COMMAND dao-ku
    --identity ku:std/error 1.0.0
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/error.ku"
    "${CMAKE_BINARY_DIR}/stdlib_error.dao")
add_test(NAME ku_std_error COMMAND ku_std_error_tests
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/error.ku")
add_test(NAME ku_compile_std_type COMMAND dao-ku
    --identity ku:std/type 1.0.0
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/type.ku"
    "${CMAKE_BINARY_DIR}/stdlib_type.dao")
add_test(NAME ku_std_type COMMAND ku_std_type_tests
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/type.ku")
add_test(NAME ku_compile_std_fs COMMAND dao-ku
    --identity ku:std/fs 1.0.0
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/fs.ku"
    "${CMAKE_BINARY_DIR}/stdlib_fs.dao")
add_test(NAME ku_std_fs COMMAND ku_std_fs_tests
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/fs.ku"
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/string.ku"
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/io.ku")
add_test(NAME ku_compile_std_debug COMMAND dao-ku
    --recovery
    --identity ku:std/debug 1.0.0
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/debug.ku"
    "${CMAKE_BINARY_DIR}/stdlib_debug.dao")
add_test(NAME ku_std_debug COMMAND ku_std_debug_tests
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/debug.ku")
add_test(NAME ku_compile_std_string COMMAND dao-ku
    --identity ku:std/string 1.0.0
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/string.ku"
    "${CMAKE_BINARY_DIR}/stdlib_string.dao")
add_test(NAME ku_std_string COMMAND ku_std_string_tests
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/string.ku")
add_test(NAME ku_compile_std_io COMMAND ${CMAKE_COMMAND}
    "-DDAO_KU=$<TARGET_FILE:dao-ku>"
    "-DSOURCE=${CMAKE_SOURCE_DIR}/kernel/stdlib/io.ku"
    "-DDEFAULT_OUTPUT=${CMAKE_BINARY_DIR}/stdlib_io_identified.dao"
    "-DRECOVERY_OUTPUT=${CMAKE_BINARY_DIR}/stdlib_io_identified_recovery.dao"
    "-DIDENTITY_NAME=ku:std/io"
    "-DIDENTITY_VERSION=1.0.0"
    -P "${CMAKE_SOURCE_DIR}/kernel/tests/check_ku_canonical_identity.cmake")
add_test(NAME ku_compile_std_http COMMAND dao-ku
    --identity ku:std/http 1.0.0
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/http.ku"
    "${CMAKE_BINARY_DIR}/stdlib_http.dao")
add_test(NAME ku_std_http COMMAND ku_std_http_tests
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/http.ku")
add_test(NAME ku_compile_std_lexer COMMAND dao-ku
    --recovery
    --identity ku:std/lexer 1.0.0
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/lexer.ku"
    "${CMAKE_BINARY_DIR}/stdlib_lexer_identified.dao")
add_test(NAME ku_std_lexer COMMAND ku_std_lexer_tests
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/lexer.ku"
    "${CMAKE_SOURCE_DIR}/kernel/stdlib/string.ku")
add_test(NAME ku_compile_acceptance COMMAND ${CMAKE_COMMAND}
    "-DDAO_KU=$<TARGET_FILE:dao-ku>"
    "-DSOURCE=${CMAKE_SOURCE_DIR}/kernel/tests/fixtures/language_acceptance.ku"
    "-DDEFAULT_OUTPUT=${CMAKE_BINARY_DIR}/language_acceptance.dao"
    "-DRECOVERY_OUTPUT=${CMAKE_BINARY_DIR}/language_acceptance_recovery.dao"
    -P "${CMAKE_SOURCE_DIR}/kernel/tests/check_ku_canonical_identity.cmake")
add_test(NAME ku_check_acceptance COMMAND ${CMAKE_COMMAND}
    "-DDAO_KU=$<TARGET_FILE:dao-ku>"
    "-DSOURCE=${CMAKE_SOURCE_DIR}/kernel/tests/fixtures/language_acceptance.ku"
    -P "${CMAKE_SOURCE_DIR}/kernel/tests/check_ku_check.cmake")
add_test(NAME ku_test_example COMMAND dao-ku --test
    "${CMAKE_SOURCE_DIR}/demos/native_tests.ku")
add_test(NAME record_source_example COMMAND dao-ku --test
    "${CMAKE_SOURCE_DIR}/demos/record_tests.ku")
add_test(NAME record_source_example_recovery COMMAND dao-ku --test --recovery
    "${CMAKE_SOURCE_DIR}/demos/record_tests.ku")
add_test(NAME ku_config_native_tests COMMAND dao-ku --test
    "${CMAKE_SOURCE_DIR}/demos/config_validator_tests.ku")
add_test(NAME ku_config_recovery_tests COMMAND dao-ku --test --recovery
    "${CMAKE_SOURCE_DIR}/demos/config_validator_tests.ku")
add_test(NAME ku_config_canonical COMMAND ${CMAKE_COMMAND}
    "-DDAO_KU=$<TARGET_FILE:dao-ku>"
    "-DSOURCE=${CMAKE_SOURCE_DIR}/demos/config_validator.ku"
    "-DDEFAULT_OUTPUT=${CMAKE_BINARY_DIR}/config_validator_default.dao"
    "-DRECOVERY_OUTPUT=${CMAKE_BINARY_DIR}/config_validator_recovery.dao"
    -P "${CMAKE_SOURCE_DIR}/kernel/tests/check_ku_canonical_identity.cmake")
add_test(NAME ku_fmt_acceptance COMMAND ${CMAKE_COMMAND}
    "-DDAO_KU=$<TARGET_FILE:dao-ku>"
    "-DSOURCE=${CMAKE_SOURCE_DIR}/kernel/tests/fixtures/language_acceptance.ku"
    "-DWORK=${CMAKE_BINARY_DIR}/ku_fmt_acceptance.ku"
    -P "${CMAKE_SOURCE_DIR}/kernel/tests/check_ku_fmt.cmake")
add_test(NAME ku_fmt_cli_errors COMMAND ${CMAKE_COMMAND}
    "-DDAO_KU=$<TARGET_FILE:dao-ku>"
    "-DSOURCE=${CMAKE_SOURCE_DIR}/kernel/tests/fixtures/language_acceptance.ku"
    "-DWORK=${CMAKE_BINARY_DIR}/ku_fmt_cli_errors"
    -P "${CMAKE_SOURCE_DIR}/kernel/tests/check_ku_fmt_cli.cmake")
add_test(NAME ku_compile_legacy_import COMMAND dao-ku
    "${CMAKE_SOURCE_DIR}/kernel/tests/fixtures/legacy_import_main.ku"
    "${CMAKE_BINARY_DIR}/legacy_import.dao")
add_test(NAME ku_compile_recursive_import COMMAND dao-ku
    "${CMAKE_SOURCE_DIR}/kernel/tests/fixtures/recursive_import_main.ku"
    "${CMAKE_BINARY_DIR}/recursive_import.dao")
add_test(NAME ku_compile_legacy_parser COMMAND dao-ku
    --recovery
    "${CMAKE_SOURCE_DIR}/ku/std/parser.ku"
    "${CMAKE_BINARY_DIR}/legacy_parser.dao")
add_test(NAME ku_legacy_parser COMMAND ku_legacy_parser_tests
    "${CMAKE_SOURCE_DIR}/ku/std/parser.ku")
add_test(NAME ku_compile_legacy_task_queue COMMAND dao-ku
    --recovery
    "${CMAKE_SOURCE_DIR}/ku/std/task_queue.ku"
    "${CMAKE_BINARY_DIR}/legacy_task_queue.dao")
add_test(NAME ku_legacy_task_queue COMMAND ku_legacy_task_queue_tests
    "${CMAKE_SOURCE_DIR}/ku/std/task_queue.ku")
add_test(NAME ku_reject_import_escape COMMAND dao-ku
    "${CMAKE_SOURCE_DIR}/kernel/tests/fixtures/legacy_import_escape.ku"
    "${CMAKE_BINARY_DIR}/legacy_import_escape.dao")
set_tests_properties(ku_reject_import_escape PROPERTIES WILL_FAIL TRUE)
add_test(NAME ku_reject_import_absolute COMMAND dao-ku
    "${CMAKE_SOURCE_DIR}/kernel/tests/fixtures/legacy_import_absolute.ku"
    "${CMAKE_BINARY_DIR}/legacy_import_absolute.dao")
set_tests_properties(ku_reject_import_absolute PROPERTIES WILL_FAIL TRUE)
add_test(NAME ku_reject_import_missing COMMAND dao-ku
    "${CMAKE_SOURCE_DIR}/kernel/tests/fixtures/legacy_import_missing.ku"
    "${CMAKE_BINARY_DIR}/legacy_import_missing.dao")
set_tests_properties(ku_reject_import_missing PROPERTIES WILL_FAIL TRUE)
add_test(NAME ku_reject_import_cycle COMMAND dao-ku
    "${CMAKE_SOURCE_DIR}/kernel/tests/fixtures/cycle_import_main.ku"
    "${CMAKE_BINARY_DIR}/cycle_import.dao")
set_tests_properties(ku_reject_import_cycle PROPERTIES WILL_FAIL TRUE)
add_test(NAME ku_reject_positioned_diagnostic COMMAND ${CMAKE_COMMAND}
    "-DDAO_KU=$<TARGET_FILE:dao-ku>"
    "-DSOURCE=${CMAKE_SOURCE_DIR}/kernel/tests/fixtures/positioned_diagnostic.ku"
    "-DOUTPUT=${CMAKE_BINARY_DIR}/positioned_diagnostic.dao"
    "-DEXPECTED=expected ] in list literal at offset 22"
    -P "${CMAKE_SOURCE_DIR}/kernel/tests/check_compile_error.cmake")
add_test(NAME aot_compile_module COMMAND dao-ku
    --recovery
    "${CMAKE_SOURCE_DIR}/kernel/tests/fixtures/aot_numeric.ku"
    "${CMAKE_BINARY_DIR}/aot_numeric.dao")
add_test(NAME aot_generate_c COMMAND dao-aot
    "${CMAKE_BINARY_DIR}/aot_numeric.dao"
    "${CMAKE_BINARY_DIR}/aot_numeric.c")
set_tests_properties(aot_generate_c PROPERTIES DEPENDS aot_compile_module)
add_test(NAME aot_compile_native COMMAND ${CMAKE_C_COMPILER}
    -std=c17 -O3 -shared "${CMAKE_BINARY_DIR}/aot_numeric.c"
    -o "${CMAKE_BINARY_DIR}/aot_numeric${CMAKE_SHARED_LIBRARY_SUFFIX}")
set_tests_properties(aot_compile_native PROPERTIES DEPENDS aot_generate_c)
add_test(NAME aot_execute_native COMMAND aot_smoke
    "${CMAKE_BINARY_DIR}/aot_numeric${CMAKE_SHARED_LIBRARY_SUFFIX}")
set_tests_properties(aot_execute_native PROPERTIES DEPENDS aot_compile_native)
add_test(NAME aot_performance_gate COMMAND aot_bench
    "${CMAKE_BINARY_DIR}/aot_numeric${CMAKE_SHARED_LIBRARY_SUFFIX}")
set_tests_properties(aot_performance_gate PROPERTIES DEPENDS aot_compile_native)

# LLVM-MinGW links C++ targets against shared libc++/libunwind runtimes. Make
# CTest self-contained instead of requiring callers to activate the toolchain.
set(DAO_RUNTIME_TESTS
    record_conformance
    record_tooling
    record_store
    record_source_example
    record_source_example_recovery
    ku_config_native_tests
    ku_config_recovery_tests
    ku_config_canonical
    ku_test_example
    module_cli_versions
    kernel_conformance
    dynamic_cpp_abi
    pure_c_abi
    disassemble
    assemble
    ku_migration
    ku_selfhost_seed
    ku_selfhost_builder
    module_abi
    ku_compile_stdlib
    ku_compile_identified_core
    module_identified_core
    ku_compile_std_math
    ku_std_math
    ku_compile_std_list
    ku_std_list
    ku_compile_std_error
    ku_std_error
    ku_compile_std_type
    ku_std_type
    ku_compile_std_fs
    ku_std_fs
    ku_compile_std_debug
    ku_std_debug
    ku_compile_std_string
    ku_std_string
    ku_compile_std_io
    ku_compile_std_http
    ku_std_http
    ku_compile_std_lexer
    ku_std_lexer
    ku_compile_acceptance
    ku_check_acceptance
    ku_fmt_acceptance
    ku_fmt_cli_errors
    ku_compile_legacy_import
    ku_compile_recursive_import
    ku_compile_legacy_parser
    ku_legacy_parser
    ku_compile_legacy_task_queue
    ku_legacy_task_queue
    ku_reject_import_escape
    ku_reject_import_absolute
    ku_reject_import_missing
    ku_reject_import_cycle
    ku_reject_positioned_diagnostic
    aot_compile_module
    aot_generate_c
    aot_execute_native
    aot_performance_gate)
set_tests_properties(${DAO_RUNTIME_TESTS} PROPERTIES
    ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")

if(Python3_Interpreter_FOUND)
    add_test(NAME ku_std_bagua COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/kernel/tests/test_bagua.py" "$<TARGET_FILE:dao-ku>"
        "${CMAKE_SOURCE_DIR}/kernel/stdlib/bagua.ku"
        "${CMAKE_SOURCE_DIR}/kernel/tests/fixtures/bagua_tests.ku")
    set_tests_properties(ku_std_bagua PROPERTIES
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
    add_test(NAME ku_keys_frontends COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/kernel/tests/test_keys_frontends.py" "$<TARGET_FILE:dao-ku>")
    set_tests_properties(ku_keys_frontends PROPERTIES
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
    add_test(NAME python_record_binding COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/bindings/python/test_records.py" "$<TARGET_FILE:dao_kernel>" "$<TARGET_FILE:dao-ku>")
    set_tests_properties(python_record_binding PROPERTIES
        ENVIRONMENT "DAO_KERNEL_DLL_DIRS=${DAO_COMPILER_DIR}"
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
    add_test(NAME record_store_cli COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/kernel/tests/test_record_store.py" "$<TARGET_FILE:dao-ku>" "$<TARGET_FILE:dao-module>")
    set_tests_properties(record_store_cli PROPERTIES
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
    add_test(NAME record_aot_rejection COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/kernel/tests/test_record_aot.py" "$<TARGET_FILE:dao-ku>" "$<TARGET_FILE:dao-aot>")
    set_tests_properties(record_aot_rejection PROPERTIES
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
    add_test(NAME record_frontends COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/kernel/tests/test_record_frontends.py" "$<TARGET_FILE:dao-ku>")
    set_tests_properties(record_frontends PROPERTIES
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
    add_test(NAME record_wire_contract COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/kernel/tests/test_record_wire.py" "$<TARGET_FILE:dao_kernel>"
        "${CMAKE_SOURCE_DIR}/docs/fixtures/record_r0")
    set_tests_properties(record_wire_contract PROPERTIES
        ENVIRONMENT "DAO_KERNEL_DLL_DIRS=${DAO_COMPILER_DIR}"
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
    add_test(NAME ku_config_cli COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/kernel/tests/test_config_cli.py" "$<TARGET_FILE:ku-config>")
    set_tests_properties(ku_config_cli PROPERTIES
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
    add_test(NAME ku_diagnostics_cli COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/kernel/tests/test_ku_diagnostics.py" "$<TARGET_FILE:dao-ku>")
    set_tests_properties(ku_diagnostics_cli PROPERTIES
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
    add_test(NAME ku_test_cli COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/kernel/tests/test_ku_test_cli.py" "$<TARGET_FILE:dao-ku>")
    set_tests_properties(ku_test_cli PROPERTIES
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
    add_test(NAME python_code_memory COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/bindings/python/test_code_memory.py" "$<TARGET_FILE:dao-ku>")
    set_tests_properties(python_code_memory PROPERTIES
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
    add_test(NAME module_store_contract COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/kernel/tests/module_store_contract.py"
        "$<TARGET_FILE:dao-ku>" "$<TARGET_FILE:dao-module>")
    set_tests_properties(module_store_contract PROPERTIES
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
    add_test(NAME python_binding COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/bindings/python/test_binding.py"
        "$<TARGET_FILE:dao_kernel>"
        "${CMAKE_BINARY_DIR}/aot_numeric.dao")
    set_tests_properties(python_binding PROPERTIES DEPENDS aot_compile_module)
    set_tests_properties(python_binding PROPERTIES ENVIRONMENT "DAO_KERNEL_DLL_DIRS=${DAO_COMPILER_DIR}")
    add_test(NAME python_memory_host COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/bindings/python/test_memory_host.py"
        "$<TARGET_FILE:dao_kernel>" "$<TARGET_FILE:dao-ku>")
    set_tests_properties(python_memory_host PROPERTIES
        ENVIRONMENT "DAO_KERNEL_DLL_DIRS=${DAO_COMPILER_DIR}"
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
endif()
find_program(DAO_CARGO_EXECUTABLE cargo)
find_program(DAO_RUSTC_EXECUTABLE rustc)
find_program(DAO_DLLTOOL_EXECUTABLE llvm-dlltool HINTS "${DAO_COMPILER_DIR}")
if(Python3_Interpreter_FOUND AND DAO_RUSTC_EXECUTABLE AND (NOT WIN32 OR DAO_DLLTOOL_EXECUTABLE))
    add_test(NAME rust_record_binding COMMAND ${Python3_EXECUTABLE}
        "${CMAKE_SOURCE_DIR}/bindings/rust/test_records.py" "${DAO_RUSTC_EXECUTABLE}"
        "$<TARGET_FILE:dao_kernel>" "$<TARGET_FILE:dao-ku>" "${DAO_DLLTOOL_EXECUTABLE}")
    set_tests_properties(rust_record_binding PROPERTIES
        TIMEOUT 60
        ENVIRONMENT "DAO_KERNEL_DLL_DIRS=${DAO_COMPILER_DIR}"
        ENVIRONMENT_MODIFICATION "PATH=path_list_prepend:${DAO_COMPILER_DIR}")
endif()
if(DAO_CARGO_EXECUTABLE)
    add_test(NAME rust_binding_check COMMAND ${DAO_CARGO_EXECUTABLE} check
        --manifest-path "${CMAKE_SOURCE_DIR}/bindings/rust/dao-kernel-sys/Cargo.toml")
endif()

install(TARGETS dao_kernel dao_module_builder dao_disassembly dao_assembly dao_ku_migration dao_ku_selfhost dao_module_store dao-ku dao-module dao-aot ku-config
    EXPORT DaoKernelTargets
    RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR}
    LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}
    ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR})
if(WIN32 AND EXISTS "${DAO_COMPILER_DIR}/libc++.dll")
    install(FILES "${DAO_COMPILER_DIR}/libc++.dll" "${DAO_COMPILER_DIR}/libunwind.dll"
        DESTINATION ${CMAKE_INSTALL_BINDIR})
    install(FILES "${DAO_COMPILER_DIR}/../LICENSE.TXT"
        DESTINATION ${CMAKE_INSTALL_DOCDIR}/licenses RENAME LLVM-LICENSE.txt)
endif()
install(FILES LICENSE DESTINATION ${CMAKE_INSTALL_DOCDIR})
install(FILES "docs/releases/v${PROJECT_VERSION}.md" DESTINATION ${CMAKE_INSTALL_DOCDIR})
install(DIRECTORY kernel/include/dao DESTINATION ${CMAKE_INSTALL_INCLUDEDIR})
install(FILES kernel/FORMAT.md kernel/FFI.md kernel/MODULE_ABI.md kernel/STDLIB_ABI.md
    kernel/README.md kernel/RECORDS.md kernel/BENCHMARKS.md kernel/K5.md DESTINATION ${CMAKE_INSTALL_DOCDIR})
install(FILES kernel/selfhost/compiler.ku DESTINATION share/dao/selfhost)
install(FILES "${DAO_CONFIG_MODULE}" demos/config_validator.ku demos/config_validator_tests.ku
    demos/service.conf demos/record_tests.ku DESTINATION share/dao/examples)
install(FILES kernel/stdlib/core.ku kernel/stdlib/math.ku kernel/stdlib/list.ku
    kernel/stdlib/type.ku kernel/stdlib/fs.ku kernel/stdlib/io.ku
    kernel/stdlib/debug.ku kernel/stdlib/string.ku kernel/stdlib/http.ku
    kernel/stdlib/lexer.ku kernel/stdlib/bagua.ku DESTINATION share/dao/stdlib)
install(FILES kernel/tests/fixtures/bagua_tests.ku DESTINATION share/dao/stdlib)
install(FILES docs/KU_SELFHOST.md docs/KU_DIAGNOSTICS.md docs/KU_CONFIG_EXAMPLE.md
    docs/KU_TESTING.md docs/KU_RECORD_BINDINGS.md docs/KU_RECORD_R1_ACCEPTANCE.md
    docs/ABI_FREEZE_AUDIT.md docs/KU_BAGUA.md DESTINATION ${CMAKE_INSTALL_DOCDIR})
install(DIRECTORY bindings/python/dao_kernel DESTINATION bindings/python
    PATTERN "__pycache__" EXCLUDE PATTERN "*.pyc" EXCLUDE)
install(DIRECTORY bindings/rust/dao-kernel-sys DESTINATION bindings/rust
    PATTERN "target" EXCLUDE)
install(FILES bindings/rust/test_records.py DESTINATION bindings/rust)
install(EXPORT DaoKernelTargets
    FILE DaoKernelTargets.cmake
    NAMESPACE Dao::
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/DaoKernel)
configure_package_config_file(cmake/DaoKernelConfig.cmake.in
    "${CMAKE_CURRENT_BINARY_DIR}/DaoKernelConfig.cmake"
    INSTALL_DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/DaoKernel)
write_basic_package_version_file(
    "${CMAKE_CURRENT_BINARY_DIR}/DaoKernelConfigVersion.cmake"
    VERSION ${PROJECT_VERSION}
    COMPATIBILITY SameMajorVersion)
install(FILES
    "${CMAKE_CURRENT_BINARY_DIR}/DaoKernelConfig.cmake"
    "${CMAKE_CURRENT_BINARY_DIR}/DaoKernelConfigVersion.cmake"
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/DaoKernel)

set(CPACK_PACKAGE_NAME "Ku")
set(CPACK_PACKAGE_VERSION ${PROJECT_VERSION})
set(CPACK_PACKAGE_FILE_NAME "Ku-${PROJECT_VERSION}-${CMAKE_SYSTEM_NAME}-${CMAKE_SYSTEM_PROCESSOR}")
set(CPACK_GENERATOR "ZIP")
include(CPack)
