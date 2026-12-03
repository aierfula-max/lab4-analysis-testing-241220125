/* ESBMC-C 模型：同样的“分”算术若用 32 位 int，30 晚 × 20 间 × 999999.99 元会溢出。
 * Python 的 int 是任意精度，当前实现不受影响；这是移植到 C/SQLite 32 位列时的边界。
 */
#include <assert.h>
extern int nondet_int(void);

int main(void) {
    int price = nondet_int();
    int rooms = nondet_int();
    int nights = nondet_int();
    __ESBMC_assume(price >= 1 && price <= 99999999);
    __ESBMC_assume(rooms >= 1 && rooms <= 20);
    __ESBMC_assume(nights >= 1 && nights <= 30);
    int total = price * rooms * nights;
    assert(total >= 0);
    return 0;
}
