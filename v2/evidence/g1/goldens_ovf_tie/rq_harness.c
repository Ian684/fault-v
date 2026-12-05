
#include <stdio.h>
#include <stdint.h>
int32_t fv2_rqnt8(int64_t acc, int32_t M, int32_t sh);
int main(void) { long long a; int M, sh; while (scanf("%lld %d %d", &a, &M, &sh) == 3) printf("%d\n", fv2_rqnt8(a, M, sh)); return 0; }
