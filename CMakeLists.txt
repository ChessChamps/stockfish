# SPDX-License-Identifier: GPL-3.0-or-later
cmake_minimum_required(VERSION 3.22)
project(ChessStockfish LANGUAGES CXX)

if(NOT ANDROID OR NOT ANDROID_ABI MATCHES "^(arm64-v8a|armeabi-v7a)$")
    message(FATAL_ERROR "Use the Android NDK toolchain and a supported ABI")
endif()

# Upstream sf_19 at edb0d9db6731067ec50ce619ff372b463bc4dd5d, with its matching default net.
# Keep the network off the runtime file system. No external lookup or first-run download.
set(archive "${CMAKE_CURRENT_SOURCE_DIR}/Upstream/Stockfish-19.zip")
set(net "nn-1a298aa575a0.nnue")
set(weights "${CMAKE_CURRENT_SOURCE_DIR}/Upstream/${net}")
file(SHA256 "${archive}" source_hash)
file(SHA256 "${weights}" weights_hash)
if(NOT source_hash STREQUAL "196c973b5b6bb942c638fa3be7c2441c9ce99afb29620bc8ec534e978225178a" OR
   NOT weights_hash STREQUAL "1a298aa575a085434d29027978dc36867fe9c5bcea9376654b7a8eba1e52dfc2")
    message(FATAL_ERROR "Stockfish source or network checksum mismatch")
endif()
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${archive}" "${weights}")
string(SUBSTRING "${source_hash}" 0 12 source_id)
set(sf "${CMAKE_CURRENT_BINARY_DIR}/${source_id}/Stockfish/src")
if(NOT EXISTS "${sf}/.extracted")
    file(ARCHIVE_EXTRACT INPUT "${archive}" DESTINATION "${CMAKE_CURRENT_BINARY_DIR}/${source_id}")
    file(TOUCH "${sf}/.extracted")
endif()
configure_file("${weights}" "${CMAKE_CURRENT_BINARY_DIR}/${net}" COPYONLY)
file(STRINGS "${CMAKE_CURRENT_SOURCE_DIR}/Sources.txt" sources)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/Sources.txt")
list(TRANSFORM sources PREPEND "${sf}/")
set_source_files_properties("${sf}/nnue/network.cpp" PROPERTIES OBJECT_DEPENDS "${CMAKE_CURRENT_BINARY_DIR}/${net}")
add_library(StockfishLib SHARED Bridge.cpp ${sources})
target_include_directories(StockfishLib PRIVATE "${sf}")
target_compile_features(StockfishLib PRIVATE cxx_std_17)
target_compile_options(StockfishLib PRIVATE -O3 -fvisibility=hidden -fvisibility-inlines-hidden)
target_compile_definitions(StockfishLib PRIVATE NDEBUG __BIONIC_NO_PAGE_SIZE_MACRO USE_POPCNT)
if(ANDROID_ABI STREQUAL "arm64-v8a")
    target_compile_definitions(StockfishLib PRIVATE IS_64BIT USE_NEON=8)
elseif(ANDROID_ABI STREQUAL "armeabi-v7a")
    target_compile_definitions(StockfishLib PRIVATE USE_NEON=7)
    target_compile_options(StockfishLib PRIVATE -mfpu=neon)
endif()
set(exports "${CMAKE_CURRENT_SOURCE_DIR}/exports.map")
set_property(TARGET StockfishLib APPEND PROPERTY LINK_DEPENDS "${exports}")
# Windows CMake can invoke clang++ using an 8.3 alias (CLANG_~1.EXE).
# Select the C++ driver explicitly so static libc++ is linked on those machines.
target_link_options(StockfishLib PRIVATE --driver-mode=g++ "-Wl,--version-script=${exports}" -Wl,--no-undefined
    -Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384 -Wl,-z,relro,-z,now
    -Wl,--gc-sections -Wl,--strip-all -Wl,--build-id=sha1)
