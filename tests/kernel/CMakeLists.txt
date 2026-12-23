cmake_minimum_required(VERSION 3.16)
add_executable(chimera_kernel_sync_test
  kernel_sync_test.cpp
  ../../kernel/core/scheduler.cpp
  ../../kernel/core/thread.cpp
  ../../kernel/core/sync.cpp
  ../../kernel/core/timer.cpp
  ../../kernel/core/apc.cpp
  ../../kernel/core/irql.cpp
  ../../kernel/core/dpc.cpp
  ../../kernel/core/isr.cpp
  ../../kernel/core/hardware.cpp
  ../../kernel/core/nbit.cpp
)
target_include_directories(chimera_kernel_sync_test PRIVATE
  ${CMAKE_SOURCE_DIR}/kernel/include
)
target_compile_features(chimera_kernel_sync_test PRIVATE cxx_std_20)
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  target_compile_options(chimera_kernel_sync_test PRIVATE -Wall -Wextra -Wpedantic)
endif()
add_test(NAME chimera_kernel_sync COMMAND chimera_kernel_sync_test)

add_executable(chimera_w2k_irql_dpc_test
  w2k_irql_dpc_test.cpp
  ../../kernel/core/irql.cpp
  ../../kernel/core/dpc.cpp
  ../../kernel/core/isr.cpp
)
target_include_directories(chimera_w2k_irql_dpc_test PRIVATE
  ${CMAKE_SOURCE_DIR}/kernel/include
)
target_compile_features(chimera_w2k_irql_dpc_test PRIVATE cxx_std_20)
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  target_compile_options(chimera_w2k_irql_dpc_test PRIVATE -Wall -Wextra -Wpedantic -pthread)
endif()
add_test(NAME chimera_w2k_irql_dpc COMMAND chimera_w2k_irql_dpc_test)

add_executable(chimera_hardware_nbit_test
  hardware_nbit_test.cpp
  ../../kernel/core/hardware.cpp
  ../../kernel/core/nbit.cpp
)
target_include_directories(chimera_hardware_nbit_test PRIVATE
  ${CMAKE_SOURCE_DIR}/kernel/include
)
target_compile_features(chimera_hardware_nbit_test PRIVATE cxx_std_20)
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  target_compile_options(chimera_hardware_nbit_test PRIVATE -Wall -Wextra -Wpedantic)
endif()
add_test(NAME chimera_hardware_nbit COMMAND chimera_hardware_nbit_test)

add_executable(chimera_firmware_device_test
  firmware_device_test.cpp
  ../../kernel/core/firmware.cpp
  ../../kernel/core/hardware.cpp
  ../../kernel/core/device.cpp
)
target_include_directories(chimera_firmware_device_test PRIVATE
  ${CMAKE_SOURCE_DIR}/kernel/include
)
target_compile_features(chimera_firmware_device_test PRIVATE cxx_std_20)
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  target_compile_options(chimera_firmware_device_test PRIVATE -Wall -Wextra -Wpedantic)
endif()
add_test(NAME chimera_firmware_device COMMAND chimera_firmware_device_test)

add_executable(chimera_platform_features_test
  platform_features_test.cpp
  platform_features_abi_stubs.cpp
  ../../kernel/core/platform_features.cpp
  ../../kernel/core/compat.cpp
)
target_include_directories(chimera_platform_features_test PRIVATE
  ${CMAKE_SOURCE_DIR}/kernel/include
)
target_compile_features(chimera_platform_features_test PRIVATE cxx_std_20)
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  target_compile_options(chimera_platform_features_test PRIVATE -Wall -Wextra -Wpedantic)
endif()
add_test(NAME chimera_platform_features COMMAND chimera_platform_features_test)


add_executable(chimera_service_state_test
  service_state_test.cpp
  ../../kernel/core/service.cpp
)
target_include_directories(chimera_service_state_test PRIVATE
  ${CMAKE_SOURCE_DIR}/kernel/include
)
target_compile_features(chimera_service_state_test PRIVATE cxx_std_20)
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  target_compile_options(chimera_service_state_test PRIVATE -Wall -Wextra -Wpedantic)
endif()
add_test(NAME chimera_service_state COMMAND chimera_service_state_test)


add_executable(chimera_scheduler_runtime_test
  scheduler_runtime_test.cpp
  ../../kernel/core/scheduler.cpp
)
target_include_directories(chimera_scheduler_runtime_test PRIVATE
  ${CMAKE_SOURCE_DIR}/kernel/include
)
target_compile_features(chimera_scheduler_runtime_test PRIVATE cxx_std_20)
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  target_compile_options(chimera_scheduler_runtime_test PRIVATE -Wall -Wextra -Wpedantic)
endif()
add_test(NAME chimera_scheduler_runtime COMMAND chimera_scheduler_runtime_test)

add_executable(chimera_thread_lifecycle_test
  thread_lifecycle.cpp
  ../../kernel/core/scheduler.cpp
  ../../kernel/core/thread.cpp
)
target_include_directories(chimera_thread_lifecycle_test PRIVATE
  ${CMAKE_SOURCE_DIR}/kernel/include
)
target_compile_features(chimera_thread_lifecycle_test PRIVATE cxx_std_20)
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  target_compile_options(chimera_thread_lifecycle_test PRIVATE -Wall -Wextra -Wpedantic)
endif()
add_test(NAME chimera_thread_lifecycle COMMAND chimera_thread_lifecycle_test)


add_executable(chimera_compat_syscall_translation_test
  compat_syscall_translation_test.cpp
  ../../kernel/core/compat.cpp
)
target_include_directories(chimera_compat_syscall_translation_test PRIVATE
  ${CMAKE_SOURCE_DIR}/kernel/include
)
target_compile_features(chimera_compat_syscall_translation_test PRIVATE cxx_std_20)
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  target_compile_options(chimera_compat_syscall_translation_test PRIVATE -Wall -Wextra -Wpedantic)
endif()
add_test(NAME chimera_compat_syscall_translation COMMAND chimera_compat_syscall_translation_test)
