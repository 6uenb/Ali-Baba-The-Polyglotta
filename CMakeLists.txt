cmake_minimum_required(VERSION 3.22)

#
# This file is generated only once,
# and is not re-generated if converter is called multiple times.
#
# User is free to modify the file as much as necessary
#

# Setup compiler settings
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS ON)

set(CMAKE_CXX_STANDARD 11)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS ON)


# Define the build type
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE "Debug")
endif()

# Set the project name
set(CMAKE_PROJECT_NAME Opensesame)

# Enable compile command to ease indexing with e.g. clangd
set(CMAKE_EXPORT_COMPILE_COMMANDS TRUE)

# Core project settings
project(${CMAKE_PROJECT_NAME})
message("Build type: " ${CMAKE_BUILD_TYPE})

# Enable CMake support for ASM, C and C++ languages
enable_language(C CXX ASM)

# Create an executable object type
add_executable(${CMAKE_PROJECT_NAME})

# Add STM32CubeMX generated sources
add_subdirectory(cmake/stm32cubemx)

# Link directories setup
target_link_directories(${CMAKE_PROJECT_NAME} PRIVATE
    # Add user defined library search paths
)

# Gather Edge Impulse SDK sources
file(GLOB_RECURSE EI_SOURCES
    "edge-impulse-sdk/*.cpp"
    "edge-impulse-sdk/*.cc"
    "edge-impulse-sdk/*.c"
)

# Exclude other porting layers (not STM32) and unused CMSIS folder
list(FILTER EI_SOURCES EXCLUDE REGEX "edge-impulse-sdk/porting/(ambiq|android|arduino|brickml|ceva-npn|clib|espressif|ethos-core-driver|himax|himax-we2|iar|infineon-psoc62|mbed|mingw32|particle|posix|raspberry|renesas-ra|seeed-vision-ai|silabs|sony|synaptics|ti|zephyr)/")
list(FILTER EI_SOURCES EXCLUDE REGEX "edge-impulse-sdk/CMSIS/")

# Gather CMSIS sources for optimized DSP & NN execution on Cortex-M4
file(GLOB_RECURSE CMSIS_SOURCES
    "edge-impulse-sdk/CMSIS/DSP/Source/TransformFunctions/*.c"
    "edge-impulse-sdk/CMSIS/DSP/Source/CommonTables/*.c"
    "edge-impulse-sdk/CMSIS/DSP/Source/BasicMathFunctions/*.c"
    "edge-impulse-sdk/CMSIS/DSP/Source/ComplexMathFunctions/*.c"
    "edge-impulse-sdk/CMSIS/DSP/Source/FastMathFunctions/*.c"
    "edge-impulse-sdk/CMSIS/DSP/Source/SupportFunctions/*.c"
    "edge-impulse-sdk/CMSIS/DSP/Source/MatrixFunctions/*.c"
    "edge-impulse-sdk/CMSIS/DSP/Source/StatisticsFunctions/*.c"
    "edge-impulse-sdk/CMSIS/NN/Source/*.c"
)
list(APPEND EI_SOURCES ${CMSIS_SOURCES})

# Add sources to executable
target_sources(${CMAKE_PROJECT_NAME} PRIVATE
    # Add user sources here
    Core/Src/audio_pipeline.c
    Core/Src/ei_wrapper.cpp
    tflite-model/tflite_learn_1014193_5_compiled.cpp
    ${EI_SOURCES}
)

# Add include paths
target_include_directories(${CMAKE_PROJECT_NAME} PRIVATE
    # Add user defined include paths
    ${CMAKE_SOURCE_DIR}
    ${CMAKE_SOURCE_DIR}/model-parameters
    ${CMAKE_SOURCE_DIR}/tflite-model
    ${CMAKE_SOURCE_DIR}/edge-impulse-sdk
    ${CMAKE_SOURCE_DIR}/edge-impulse-sdk/classifier
    ${CMAKE_SOURCE_DIR}/edge-impulse-sdk/porting
    ${CMAKE_SOURCE_DIR}/edge-impulse-sdk/dsp
    ${CMAKE_SOURCE_DIR}/edge-impulse-sdk/third_party
    ${CMAKE_SOURCE_DIR}/edge-impulse-sdk/third_party/flatbuffers/include
    ${CMAKE_SOURCE_DIR}/edge-impulse-sdk/third_party/gemmlowp
    ${CMAKE_SOURCE_DIR}/edge-impulse-sdk/third_party/ruy
    ${CMAKE_SOURCE_DIR}/edge-impulse-sdk/CMSIS/DSP/Include
    ${CMAKE_SOURCE_DIR}/edge-impulse-sdk/CMSIS/Core/Include
    ${CMAKE_SOURCE_DIR}/edge-impulse-sdk/CMSIS/NN/Include
)

# Add project symbols (macros)
target_compile_definitions(${CMAKE_PROJECT_NAME} PRIVATE
    # Add user defined symbols
    EI_CLASSIFIER_TFLITE_ENABLE_CMSIS_NN=1
    EIDSP_USE_CMSIS_DSP=1
    EIDSP_LOAD_CMSIS_DSP_SOURCES=1
    ARM_MATH_CM4
    __FPU_PRESENT=1
)

# Enable floating point formatting in printf/vsnprintf
target_link_options(${CMAKE_PROJECT_NAME} PRIVATE
    -Wl,-u,_printf_float
)

# Remove wrong libob.a library dependency when using cpp files
list(REMOVE_ITEM CMAKE_C_IMPLICIT_LINK_LIBRARIES ob)

# Add linked libraries
target_link_libraries(${CMAKE_PROJECT_NAME}
    stm32cubemx

    # Add user defined libraries
)
