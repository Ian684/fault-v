/* FreeRTOS V11.3.3 on H2T (ADR-0041). CLINT as in h2t_arch 6.1: mtime counts core clocks. */
#ifndef FREERTOS_CONFIG_H
#define FREERTOS_CONFIG_H
#ifndef TICK_CYCLES
#define TICK_CYCLES 62500                       /* 1 kHz at 62.5 MHz, the H2T clock on the PYNQ-Z2 */
#endif
#define configCPU_CLOCK_HZ              62500000UL
#define configTICK_RATE_HZ              ( configCPU_CLOCK_HZ / TICK_CYCLES )
#define configMTIME_BASE_ADDRESS        0x0200BFF8UL
#define configMTIMECMP_BASE_ADDRESS     0x02004000UL
#define configISR_STACK_SIZE_WORDS      160
#define configUSE_PREEMPTION            1
#define configUSE_TIME_SLICING          1
#define configUSE_PORT_OPTIMISED_TASK_SELECTION 0
#define configUSE_IDLE_HOOK             0
#define configUSE_TICK_HOOK             0
#define configMAX_PRIORITIES            6
#define configMINIMAL_STACK_SIZE        ( ( unsigned short ) 110 )
#define configTICK_TYPE_WIDTH_IN_BITS   TICK_TYPE_WIDTH_32_BITS
#define configMAX_TASK_NAME_LEN         4
#define configUSE_TASK_NOTIFICATIONS    1
#define configUSE_MUTEXES               1
#define configUSE_TIMERS                1
#define configTIMER_TASK_PRIORITY       5
#define configTIMER_QUEUE_LENGTH        4
#define configTIMER_TASK_STACK_DEPTH    120
#define configCHECK_FOR_STACK_OVERFLOW  2
#define configUSE_MALLOC_FAILED_HOOK    1
#define configSUPPORT_DYNAMIC_ALLOCATION 1
#define configSUPPORT_STATIC_ALLOCATION 0
#define configTOTAL_HEAP_SIZE           ( 10 * 1024 )
#define configKERNEL_PROVIDED_STATIC_MEMORY 0
#define INCLUDE_vTaskDelay              1
#define INCLUDE_xTaskDelayUntil         1
#define INCLUDE_uxTaskPriorityGet       1
#define INCLUDE_uxTaskGetStackHighWaterMark 1
extern void fail( unsigned code );
#define configASSERT( x ) do { if( !( x ) ) fail( 0xA0000000u | __LINE__ ); } while( 0 )
#endif
