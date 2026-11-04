STACK_WORDS = 64
INITIAL_SP = STACK_WORDS - 1
DATA_SECTION_BASE = STACK_WORDS

MICROOS_DATA_WORDS = 224
MICROOS_ROM_WORDS = 4096
MICROOS_SERVICES = {
    'yield': 0, 'exit': 1, 'getpid': 2, 'input': 3, 'output': 4,
    'os_open': 5, 'os_read': 6, 'os_write': 7, 'os_close': 8,
    'os_remove': 9, 'os_rename': 10,
}

SOFTWARE_OS_RAM_WORDS = 2048
SOFTWARE_OS_ROM_WORDS = 4096
SOFTWARE_OS_STATIC_WORDS = 1024
SOFTWARE_OS_INITIAL_SP = SOFTWARE_OS_RAM_WORDS - 1
SOFTWARE_OS_FRAME_WORDS = 255
SOFTWARE_OS_CONTEXT_WORDS = 35
SOFTWARE_OS_TASK_STACKS = ((1024, 1279), (1280, 1535), (1536, 1791))
SOFTWARE_OS_KERNEL_STACK = (1792, 2047)
SOFTWARE_OS_INTRINSICS = {'hw_switch', 'hw_poll', 'hw_send', 'hw_entry', 'hw_available',
                          'hw_arm', 'hw_map', 'hw_install', 'hw_trap', 'hw_cause',
                          'hw_read', 'hw_write'}
