/* Program for the GDB session: runs from instruction memory, data in data memory. */
typedef unsigned int u32;
volatile u32 calls, table[8] = {3, 1, 4, 1, 5, 9, 2, 6};
volatile u32 result;
const char text[] = "fault-v debug";
struct item { u32 id; short level; char tag[2]; } item = {7, -5, {'o', 'k'}};

static u32 __attribute__((noinline)) square(u32 v) { return v * v; }

u32 __attribute__((noinline)) add_squares(u32 n) {
    u32 sum = 0;
    for (u32 i = 0; i < n; i++)
        sum += square(table[i]);
    calls++;
    return sum;
}

u32 __attribute__((noinline)) factorial(u32 n) { return n < 2 ? 1 : n * factorial(n - 1); }

int main(void) {
    for (;;) {
        result = add_squares(8);
        result = factorial(6);
        item.id++;
    }
}
