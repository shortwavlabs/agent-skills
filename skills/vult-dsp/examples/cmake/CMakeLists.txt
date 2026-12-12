# Vult 0.4.15 generated at build time, linked into a program with no audio framework.
#   cmake -S . -B build -DVULT_RUNTIME=/path/to/vult-source/runtime && cmake --build build && ./build/effect_test
# vultc: npm package vult@0.4.15. The package has no runtime folder; take it from github.com/vult-dsp/vult at commit
# cc56038e06ae4745b17bcd7e611e7b21d87ea51c. Both are checked: a build from anything else is not what was qualified.
# Where the build machine has no vultc, commit the generated files and compile those instead.
cmake_minimum_required(VERSION 3.20)
project(vult_effect CXX)

find_program(VULTC vultc REQUIRED)
set(VULT_RUNTIME "" CACHE PATH "Folder with vultin.h and vultin.cpp")
set(vultin.h f4f6c58753230a1c8980ca35973c0be1b58cdff9a73f2bb2d844f29a529dffce)
set(vultin.cpp f73594293d9d48123a109f81fca783861b505d0c184f78f48632e087f0000d2f)
foreach(f vultin.h vultin.cpp)
  set(found "")
  if(EXISTS "${VULT_RUNTIME}/${f}")
    file(SHA256 "${VULT_RUNTIME}/${f}" found)
  endif()
  if(NOT found STREQUAL ${${f}})
    message(FATAL_ERROR "'${VULT_RUNTIME}/${f}' is not the pinned runtime: set VULT_RUNTIME, or requalify and change the digest")
  endif()
endforeach()

set(main ${CMAKE_CURRENT_SOURCE_DIR}/effect.vult)
set(modules ${CMAKE_CURRENT_SOURCE_DIR}/../svf.vult ${CMAKE_CURRENT_SOURCE_DIR}/../drive.vult)
set(generated ${CMAKE_CURRENT_BINARY_DIR}/generated)
add_custom_command(
  OUTPUT ${generated}/effect.cpp ${generated}/effect.h ${generated}/effect.tables.h
  COMMAND ${CMAKE_COMMAND} -DVULTC=${VULTC} -DMAIN=${main} "-DMODULES=${modules}" -DOUT=${generated}/effect
          -DVERSION=v0.4.15 -P ${CMAKE_CURRENT_SOURCE_DIR}/vultc.cmake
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
