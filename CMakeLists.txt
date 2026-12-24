cmake_minimum_required(VERSION 3.15)
project(Aria2DM VERSION 1.7.0 LANGUAGES CXX)

# Find Qt6 modules
find_package(Qt6 REQUIRED COMPONENTS Core Gui Widgets Network Svg WebSockets)

# Enable C++17 or newer
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Add executable
add_executable(Aria2DM
    src/main.cpp
    src/aria2dm_qt.cpp
)

# Target links
target_link_libraries(Aria2DM PRIVATE
    Qt6::Core
    Qt6::Gui
    Qt6::Widgets
    Qt6::Network
    Qt6::Svg
    Qt6::WebSockets
)

# Install target
install(TARGETS Aria2DM DESTINATION bin)

# CPack setup
set(CPACK_PROJECT_NAME ${PROJECT_NAME})
set(CPACK_PROJECT_VERSION ${PROJECT_VERSION})
set(CPACK_INSTALL_CMAKE_DIRS "${CMAKE_INSTALL_PREFIX}")
include(InstallRequiredCPack)