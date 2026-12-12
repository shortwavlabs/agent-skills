# Faust 2.95.5 run at build time, linked into a program with no audio framework.
#   cmake -S . -B build && cmake --build build && ./build/effect_test
# Add -DFAUST=/path/to/faust if it is not on the path. Where the build machine has no Faust, commit the generated file
# and compile that instead. The program itself never needs Faust.
cmake_minimum_required(VERSION 3.20)
project(faust_effect CXX)

find_program(FAUST faust REQUIRED)
execute_process(COMMAND ${FAUST} --version OUTPUT_VARIABLE version)
if(NOT version MATCHES "FAUST Version 2\\.95\\.5\n")
  message(FATAL_ERROR "Faust 2.95.5 expected, found '${version}': requalify before changing the version")
endif()

set(main ${CMAKE_CURRENT_SOURCE_DIR}/effect.dsp)
set(modules ${CMAKE_CURRENT_SOURCE_DIR}/../svf.dsp ${CMAKE_CURRENT_SOURCE_DIR}/../drive.dsp)
set(flags -lang cpp -cn EffectDsp)
set(generated ${CMAKE_CURRENT_BINARY_DIR}/generated/effect_dsp.hpp)
add_custom_command(
  OUTPUT ${generated}
  COMMAND ${CMAKE_COMMAND} -DFAUST=${FAUST} -DMAIN=${main} "-DMODULES=${modules}" "-DFLAGS=${flags}" -DOUT=${generated}
          -DVERSION=2.95.5 -P ${CMAKE_CURRENT_SOURCE_DIR}/faust.cmake
  DEPENDS ${main} ${modules} faust.cmake
  VERBATIM)

find_package(Threads REQUIRED)
add_executable(effect_test main.cpp ${generated})
target_include_directories(effect_test PRIVATE ${CMAKE_CURRENT_BINARY_DIR}/generated)
target_compile_features(effect_test PRIVATE cxx_std_17)
target_link_libraries(effect_test PRIVATE Threads::Threads)
enable_testing()
add_test(NAME effect COMMAND effect_test)
