import { DungeonDataset } from './types';

export const DEFAULT_DATASET: DungeonDataset = {
  filename: 'Operating Systems Study Guide (Sample)',
  seed: 42,
  questions: [
    {
      id: 'q_1',
      index: 0,
      room_type: 'monster_arena',
      topic: 'Operating Systems',
      prompt:
        'Core component controlling memory allocation, CPU scheduling, and device I/O',
      choices: ['Kernel', 'Compiler', 'Browser', 'Linker'],
      answer: 'Kernel',
      explanation:
        'The Kernel is the core OS component directly managing hardware, memory, and CPU scheduling.',
      source_excerpt:
        'The Kernel is the core component of an operating system that directly controls memory allocation, CPU scheduling, and device input/output.',
    },
    {
      id: 'q_2',
      index: 1,
      room_type: 'treasure_chamber',
      topic: 'System Software',
      prompt:
        'Which system software manages computer hardware and provides common services for programs?',
      choices: ['Operating System', 'Spreadsheet', 'Text Editor', 'Image Viewer'],
      answer: 'Operating System',
      explanation:
        'An Operating System coordinates hardware resources and common services for applications.',
      source_excerpt:
        'An Operating System is system software that manages computer hardware and software resources.',
    },
    {
      id: 'q_3',
      index: 2,
      room_type: 'ancient_trial',
      topic: 'OS Architecture',
      prompt:
        'Step on the rune plates in exact order: 1. Process Mgmt -> 2. Memory Mgmt -> 3. File Systems',
      choices: ['File Systems', 'Process Mgmt', 'Memory Mgmt'],
      sequence_steps: ['Process Mgmt', 'Memory Mgmt', 'File Systems'],
      answer: ['Process Mgmt', 'Memory Mgmt', 'File Systems'],
      explanation:
        'Primary operating system functions proceed from Process Management to Memory Management to File Systems.',
      source_excerpt:
        'Primary operating system functions include process management, memory management, and file system organization.',
    },
    {
      id: 'q_4',
      index: 3,
      room_type: 'archers_trial',
      topic: 'CPU Scheduling',
      prompt:
        'Which procedure saves the state of a running process and restores another on the CPU?',
      choices: ['Context Switch', 'Static Linking', 'Disk Partition', 'Cache Miss'],
      answer: 'Context Switch',
      explanation:
        'Context Switching saves the active process state and restores the next process state on the CPU.',
      source_excerpt:
        'Context Switching is the procedure of saving the state of a running process and restoring another.',
    },
    {
      id: 'q_5',
      index: 4,
      room_type: 'monster_arena',
      topic: 'Concurrency',
      prompt:
        'State where two or more processes wait forever for resources held by each other',
      choices: ['Deadlock', 'Pipelining', 'Paging', 'Spooling'],
      answer: 'Deadlock',
      explanation:
        'Deadlock happens when processes hold resources while waiting circularly for resources held by others.',
      source_excerpt:
        'Deadlock is a blocking state where processes wait indefinitely for resources held by one another.',
    },
    {
      id: 'q_6',
      index: 5,
      room_type: 'treasure_chamber',
      topic: 'Synchronization',
      prompt:
        'Which synchronization variable uses atomic wait and signal operations to guard shared resources?',
      choices: ['Semaphore', 'Bootstrap', 'Fragmentation', 'Interrupt'],
      answer: 'Semaphore',
      explanation:
        'A Semaphore coordinates concurrent access to shared resources using atomic wait and signal counters.',
      source_excerpt:
        'A Semaphore is a synchronization tool that regulates concurrent resource access via atomic operations.',
    },
    {
      id: 'q_7',
      index: 6,
      room_type: 'boss_chamber',
      topic: 'Memory & Scheduling',
      prompt: 'Defeat the Rhythm Warden in 4 knowledge rounds!',
      choices: ['Virtual Memory', 'Polling Loop', 'Defragmenter', 'Bus Arbiter'],
      answer: 'Virtual Memory',
      boss_rounds: [
        {
          prompt:
            'Round 1: Which technique maps program virtual addresses into physical RAM addresses?',
          choices: ['Virtual Memory', 'Polling Loop', 'Defragmenter', 'Bus Arbiter'],
          answer: 'Virtual Memory',
          explanation:
            'Virtual Memory maps virtual program addresses into physical addresses in main memory.',
        },
        {
          prompt:
            'Round 2: Which scheduling algorithm allocates equal CPU time slices cyclically?',
          choices: ['Round Robin', 'Deadlock', 'Thrashing', 'Spooling'],
          answer: 'Round Robin',
          explanation:
            'Round Robin assigns fixed time slices to processes in a cyclic queue.',
        },
        {
          prompt:
            'Round 3: What condition occurs when excessive page faults keep the CPU swapping instead of executing?',
          choices: ['Thrashing', 'Spooling', 'Multiplexing', 'Compiling'],
          answer: 'Thrashing',
          explanation:
            'Thrashing happens when a system spends more time paging memory between RAM and disk than executing work.',
        },
        {
          prompt:
            'Round 4: Which OS component acts as the direct bridge to hardware allocation?',
          choices: ['Kernel', 'Calculator', 'Compiler', 'Debugger'],
          answer: 'Kernel',
          explanation:
            'The Kernel sits at the center of the OS to manage CPU, memory, and device I/O.',
        },
      ],
      explanation:
        'Virtual Memory, Round Robin scheduling, Thrashing, and the Kernel form core operating system foundations.',
      source_excerpt:
        'Virtual Memory maps virtual addresses into physical addresses in main computer memory.',
    },
  ],
};
