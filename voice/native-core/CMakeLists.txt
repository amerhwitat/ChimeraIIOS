cmake_minimum_required(VERSION 3.20)
project(voiceconnect_shared_core LANGUAGES CXX)
add_library(voiceconnect_shared_core STATIC
    json.h
    discovery.h discovery.cpp
    room_policy.h room_policy.cpp)
target_include_directories(voiceconnect_shared_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})
target_compile_features(voiceconnect_shared_core PUBLIC cxx_std_17)
set_target_properties(voiceconnect_shared_core PROPERTIES CXX_EXTENSIONS OFF)
if(MSVC)
  target_compile_options(voiceconnect_shared_core PRIVATE /W4 /permissive-)
else()
  target_compile_options(voiceconnect_shared_core PRIVATE -Wall -Wextra -Wpedantic)
endif()
