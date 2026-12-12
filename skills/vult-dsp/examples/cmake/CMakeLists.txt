# Vult 0.4.15 generated at build time, linked into a program with no audio framework.
#   cmake -S . -B build -DVULT_RUNTIME=/path/to/vult-source/runtime && cmake --build build && ./build/effect_test
# vultc: npm package vult@0.4.15. The package has no runtime folder; take it from github.com/vult-dsp/vult at the same
# version. Where the build machine has no vultc, commit the generated files and compile those instead.
cmake_minimum_required(VERSION 3.20)
project(vult_effect CXX)

find_program(VULTC vultc REQUIRED)
set(VULT_RUNTIME "" CACHE PATH "Folder with vultin.h and vultin.cpp")
if(NOT EXISTS "${VULT_RUNTIME}/vultin.cpp")
  message(FATAL_ERROR "Set VULT_RUNTIME to the folder with vultin.h and vultin.cpp")
endif()
execute_process(COMMAND ${VULTC} -version OUTPUT_VARIABLE version OUTPUT_STRIP_TRAILING_WHITESPACE)
if(NOT version STREQUAL "v0.4.15")
  message(FATAL_ERROR "vultc v0.4.15 expected, found '${version}': requalify before changing the version")
endif()

set(main ${CMAKE_CURRENT_SOURCE_DIR}/effect.vult)
set(modules ${CMAKE_CURRENT_SOURCE_DIR}/../svf.vult ${CMAKE_CURRENT_SOURCE_DIR}/../drive.vult)
set(generated ${CMAKE_CURRENT_BINARY_DIR}/generated)
add_custom_command(
  OUTPUT ${generated}/effect.cpp ${generated}/effect.h ${generated}/effect.tables.h
  COMMAND ${CMAKE_COMMAND} -DVULTC=${VULTC} -DMAIN=${main} "-DMODULES=${modules}" -DOUT=${generated}/effect
          -DVERSION=${version} -P ${CMAKE_CURRENT_SOURCE_DIR}/vultc.cmake
  DEPENDS ${main} ${modules} vultc.cmake
  VERBATIM)

add_library(effect STATIC ${generated}/effect.cpp ${VULT_RUNTIME}/vultin.cpp)
target_include_directories(effect PUBLIC ${CMAKE_CURRENT_SOURCE_DIR} ${generated})
target_include_directories(effect SYSTEM PUBLIC ${VULT_RUNTIME})
target_compile_features(effect PUBLIC cxx_std_17)

find_package(Threads REQUIRED)
add_executable(effect_test main.cpp)
target_link_libraries(effect_test PRIVATE effect Threads::Threads)
enable_testing()
add_test(NAME effect COMMAND effect_test)
