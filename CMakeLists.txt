cmake_minimum_required(VERSION 3.20)

project(EMPIRE_Emergency_Mobility_Priority_Routing_Engine VERSION 1.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(empire_routing INTERFACE)
target_include_directories(empire_routing INTERFACE cpp/include)

add_executable(empire_demo cpp/src/main.cpp)
target_link_libraries(empire_demo PRIVATE empire_routing)

include(CTest)
if(BUILD_TESTING)
    add_executable(empire_cpp_tests cpp/tests/test_routing_engine.cpp)
    target_link_libraries(empire_cpp_tests PRIVATE empire_routing)
    add_test(NAME empire_cpp_tests COMMAND empire_cpp_tests)
endif()

if(MSVC)
    target_compile_options(empire_demo PRIVATE /W4 /WX)
    if(BUILD_TESTING)
        target_compile_options(empire_cpp_tests PRIVATE /W4 /WX)
    endif()
else()
    target_compile_options(empire_demo PRIVATE -Wall -Wextra -Wpedantic -Werror)
    if(BUILD_TESTING)
        target_compile_options(empire_cpp_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
    endif()
endif()
