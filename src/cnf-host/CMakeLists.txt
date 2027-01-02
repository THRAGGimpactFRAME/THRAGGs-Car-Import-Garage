# car_host: our cars in a runner that knows nothing about them. cmake -S src/cnf-host -B build/cnf-host; --config Release
cmake_minimum_required(VERSION 3.24)
project(car_host CXX)
add_library(car_host SHARED host.cpp)
target_compile_definitions(car_host PRIVATE UNICODE _UNICODE)
target_compile_features(car_host PRIVATE cxx_std_20)
target_compile_options(car_host PRIVATE /W4 /permissive- /utf-8 /O2)
set_target_properties(car_host PROPERTIES MSVC_RUNTIME_LIBRARY MultiThreaded)
