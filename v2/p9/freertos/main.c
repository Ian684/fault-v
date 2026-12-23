/* FreeRTOS on H2T: every mechanism of the pass criterion in ADR-0041 runs at the same time; `result` is read by the bench. */
#include "FreeRTOS.h"
#include "task.h"
#include "queue.h"
#include "semphr.h"
#include "timers.h"
#ifndef END_TICKS
#define END_TICKS 1200
#endif
#define REG(a) (*(volatile uint32_t *)(a))
#define PLIC 0x0C000000u
#define CLAIM REG(PLIC + 0x200004u)

/* 0 magic/verdict, 1 failure code, 2 ticks, 3 mtime at the end of the last tick check, 4/5 register-check loops, 6 regfail,
   7 queue items, 8 queue errors, 9 inherited, 10 mutex rounds of the high task, 11 not restored, 12 timer calls,
   13 stream words, 14 stream errors, 15 sequencer interrupts, 16 windows without progress, 17 cycles of a taskYIELD (best of 16), 18 free heap,
   19 lowest stack margin, 20 worst tick error, 21 other interrupts, 22 slowest stream wake-up (cycles) */
volatile uint32_t result[32] __attribute__((section(".result"))) = { 1 };
volatile uint32_t regcount1, regcount2, regfail;
extern void regtest1(void *), regtest2(void *), stop(void);
static QueueHandle_t q, rx;
static SemaphoreHandle_t mutex;
static TaskHandle_t seq_task, rx_task;
static TaskHandle_t all[10];
static volatile uint32_t isr_time;

void *memset(void *d, int c, size_t n) { char *p = d; while (n--) *p++ = (char)c; return d; }
void *memcpy(void *d, const void *s, size_t n) { char *p = d; const char *r = s; while (n--) *p++ = *r++; return d; }
static inline uint32_t cycles(void) { uint32_t v; __asm volatile("csrr %0, mcycle" : "=r"(v)); return v; }

void fail(unsigned code) { taskDISABLE_INTERRUPTS(); result[1] = code; result[0] = 0xBAD; stop(); }
void vApplicationMallocFailedHook(void) { fail(0xE0000001u); }
void vApplicationStackOverflowHook(TaskHandle_t t, char *name) { (void)t; fail(0xE0000100u | (uint8_t)name[0]); }

/* PLIC: 1 sequencer done, 3 stream input. Called by the port on the interrupt stack. */
void freertos_risc_v_application_interrupt_handler(uint32_t cause) {
    BaseType_t woken = pdFALSE;
    if (cause != 0x8000000Bu) fail(0xE0000200u | (cause & 0xff));
    uint32_t id = CLAIM;
    if (id == 3) {
        isr_time = cycles();
        while (REG(0x20002004)) {
            uint32_t w = REG(0x20002000);
            if (xQueueSendFromISR(rx, &w, &woken) != pdTRUE) result[14]++;
        }
    } else if (id == 1) {
        REG(0x20001410) = 1;
        vTaskNotifyGiveFromISR(seq_task, &woken);
    } else if (id) result[21]++;
    if (id) CLAIM = id;
    portYIELD_FROM_ISR(woken);
}
void freertos_risc_v_application_exception_handler(uint32_t cause) { fail(0xE0000300u | (cause & 0xff)); }

static void producer(void *a) { (void)a; for (uint32_t i = 0;; i++) { xQueueSend(q, &i, portMAX_DELAY); if ((i & 7) == 7) vTaskDelay(1); } }
static void consumer(void *a) {
    (void)a;
    for (uint32_t want = 0, v;; want++) { xQueueReceive(q, &v, portMAX_DELAY); if (v != want) result[8]++; result[7]++; }
}
static void low(void *a) {                                     /* holds the mutex for 6 ticks at priority 1 */
    (void)a;
    for (;;) {
        xSemaphoreTake(mutex, portMAX_DELAY);
        TickType_t t = xTaskGetTickCount();
        uint32_t seen = 0;
        while (xTaskGetTickCount() - t < 6) if (uxTaskPriorityGet(NULL) == 4) seen = 1;
        result[9] += seen;
        xSemaphoreGive(mutex);
        if (uxTaskPriorityGet(NULL) != 1) result[11]++;
        vTaskDelay(9);
    }
}
static void high(void *a) {
    (void)a;
    for (;;) { vTaskDelay(4); if (xSemaphoreTake(mutex, 40) == pdTRUE) { result[10]++; xSemaphoreGive(mutex); } }
}
static void medium(void *a) {                                  /* would starve `low` without priority inheritance */
    (void)a;
    for (;;) { vTaskDelay(11); TickType_t t = xTaskGetTickCount(); while (xTaskGetTickCount() - t < 2) { } }
}
static void stream(void *a) {
    (void)a;
    for (uint32_t want = 0, v;; want++) {
        xQueueReceive(rx, &v, portMAX_DELAY);
        uint32_t t = isr_time, d = cycles() - t;      /* t first: a later interrupt would move it */
        if (d > result[22]) result[22] = d;
        if (v != (0x5A000000u | want)) result[14]++;
        result[13]++;
    }
}
static void sequencer(void *a) {                               /* EPOCH command, then sleep until its interrupt */
    (void)a;
    for (;;) {
        REG(0x20001400) = 0;
        if (ulTaskNotifyTake(pdTRUE, 20) == 1) result[15]++;
        vTaskDelay(3);
    }
}
static void on_timer(TimerHandle_t t) { (void)t; result[12]++; }

static uint64_t mtime(void) {
    uint32_t h, l; do { h = REG(0x0200BFFC); l = REG(0x0200BFF8); } while (h != REG(0x0200BFFC)); return ((uint64_t)h << 32) | l;
}
#ifdef OVERFLOW
static void overflow(void *a) {                                /* control: writes below its own stack */
    (void)a; volatile uint32_t deep[140];
    for (int i = 0; i < 140; i++) deep[i] = i;
    for (;;) { vTaskDelay(1); deep[0]++; }
}
#endif
static void checker(void *a) {
    (void)a;
    uint32_t old[7] = { 0 };
    uint64_t t0 = 0; TickType_t k0 = 0;
    for (TickType_t next = 0; next < END_TICKS;) {
        next += 100;
        vTaskDelay(next - xTaskGetTickCount());
        uint64_t now = mtime(); TickType_t k = xTaskGetTickCount();
        if (t0) {                                              /* the tick against the clock, 100 ticks apart */
            int32_t e = (int32_t)(uint32_t)(now - t0) - (int32_t)((k - k0) * REAL_TICK);
            if (e < 0) e = -e;
            if ((uint32_t)e > result[20]) result[20] = e;
        }
        t0 = now; k0 = k;
        uint32_t cur[7] = { regcount1, regcount2, result[7], result[10], result[12], result[15], result[9] };
        for (int i = 0; i < 7; i++) { if (cur[i] == old[i]) result[16]++; old[i] = cur[i]; }
        if (next == 100) {                                     /* taskYIELD back into the same task: trap, save, select, restore */
            uint32_t best = ~0u;
            for (int i = 0; i < 16; i++) { uint32_t c = cycles(); taskYIELD(); c = cycles() - c; if (c < best) best = c; }
            result[17] = best;
        }
        if (regfail) break;
    }
    taskDISABLE_INTERRUPTS();
    result[2] = xTaskGetTickCount(); result[3] = (uint32_t)mtime();
    result[4] = regcount1; result[5] = regcount2; result[6] = regfail; result[18] = xPortGetFreeHeapSize();
    uint32_t m = 0xffffffff;
    for (int i = 0; i < 10; i++) if (all[i]) { uint32_t w = uxTaskGetStackHighWaterMark(all[i]); if (w < m) m = w; }
    result[19] = m;
    result[0] = 0xD07E;
    stop();
}

int main(void) {
    q = xQueueCreate(4, 4); rx = xQueueCreate(64, 4);   /* as deep as the input FIFO */ mutex = xSemaphoreCreateMutex();
    TimerHandle_t t = xTimerCreate("t", 5, pdTRUE, 0, on_timer);
    xTimerStart(t, 0);
    int n = 0;
#define TASK(f, p, s) if (xTaskCreate(f, #f, s, 0, p, &all[n++]) != pdPASS) fail(0xE0000400u)
    TASK(regtest1, 1, 110); TASK(regtest2, 1, 110);
    TASK(low, 1, 110); TASK(high, 4, 110); TASK(medium, 3, 110);
    TASK(producer, 2, 110); TASK(consumer, 2, 110);
    TASK(stream, 5, 110); rx_task = all[n - 1];
    TASK(sequencer, 2, 110); seq_task = all[n - 1];
    TASK(checker, 5, 160);
#ifdef OVERFLOW
    if (xTaskCreate(overflow, "X", 130, 0, 2, 0) != pdPASS) fail(0xE0000400u);
#endif
    REG(PLIC + 4) = 1; REG(PLIC + 12) = 2; REG(PLIC + 0x2000) = (1 << 1) | (1 << 3); REG(PLIC + 0x200000) = 0;
    vTaskStartScheduler();
    fail(0xE0000500u);
}
