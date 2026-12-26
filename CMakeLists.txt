# Template Feature CMakeLists.txt

# Include directories
zephyr_include_directories(include)
if(CONFIG_ZMK_RUNTIME_INPUT_PROCESSOR)
    # Add runtime input processor source
    target_sources(app PRIVATE src/pointing/input_processor_runtime.c)
    target_sources(app PRIVATE src/pointing/inertia_window.c)
    target_sources(app PRIVATE src/behaviors/behavior_input_processor_temp_config.c)
    target_sources(app PRIVATE src/behaviors/behavior_input_processor_temp_layer_keep_active.c)
    target_sources(app PRIVATE src/behaviors/behavior_input_processor_axis_snap.c)
    target_sources(app PRIVATE src/events/input_processor_state_changed.c)
    target_sources(app PRIVATE src/events/input_processor_inertia_state_changed.c)

    if(CONFIG_ZMK_RUNTIME_INPUT_PROCESSOR_TEST)
        target_sources(app PRIVATE src/test/rip_settings_test.c)
    endif()

    # This is enabled only by the Renode test snippet. Keeping the transport
    # in this module makes the standalone CI test manifest self-contained.
    if(CONFIG_ZMK_RENODE_STUDIO_UART_TRANSPORT)
        target_sources(app PRIVATE src/test/renode_uart_transport.c)
    endif()

    if(CONFIG_ZMK_RUNTIME_INPUT_PROCESSOR_STUDIO_RPC)
        file(GLOB_RECURSE C_FILES ${CMAKE_CURRENT_SOURCE_DIR}/src/studio/*.c)
        target_sources(app PRIVATE ${C_FILES})

        list(APPEND CMAKE_MODULE_PATH ${ZEPHYR_BASE}/modules/nanopb)
        include(nanopb)
        set(NANOPB_GENERATE_CPP_APPEND_PATH TRUE)
        set(NANOPB_GENERATE_CPP_STANDALONE OFF)

        # NOTE: adding to app target directly causes build issues, so we create a library instead
        zephyr_library()
        file(GLOB_RECURSE PROTO_FILES ${CMAKE_CURRENT_SOURCE_DIR}/proto/*.proto)

        nanopb_generate_cpp(proto_srcs proto_hdrs RELPATH ${CMAKE_CURRENT_SOURCE_DIR} ${PROTO_FILES})
        target_include_directories(${ZEPHYR_CURRENT_LIBRARY} PUBLIC ${CMAKE_CURRENT_BINARY_DIR})
        target_sources(${ZEPHYR_CURRENT_LIBRARY} PRIVATE ${proto_srcs} ${proto_hdrs})

        # app should depend on the generated proto files
        target_include_directories(app PUBLIC ${CMAKE_CURRENT_BINARY_DIR}/proto)
        add_dependencies(app ${ZEPHYR_CURRENT_LIBRARY})
    endif()
endif()
