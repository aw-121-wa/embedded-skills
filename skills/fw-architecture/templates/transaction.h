#ifndef FW_TRANSACTION_H
#define FW_TRANSACTION_H
#include <stdbool.h>
#include <stdint.h>

/* Zero-initialize. Single owner only. Tokens must not be reused while stale
 * responses are possible. Call regularly, before a full tick wrap. */
typedef struct {
    uint32_t token, start, limit;
    bool pending;
} fw_txn;

typedef enum { FW_IDLE, FW_WAIT, FW_DONE, FW_TIMEOUT } fw_result;

static inline bool fw_begin(fw_txn *t, uint32_t token, uint32_t now, uint32_t limit)
{
    if (t->pending || !limit || limit > INT32_MAX) return false;
    t->token = token;
    t->start = now;
    t->limit = limit;
    t->pending = true;
    return true;
}

/* Timeout wins at the deadline. Caller handles hardware cancellation
 * and buffer ownership before starting the next operation. */
static inline fw_result fw_poll(fw_txn *t, uint32_t now, bool valid, uint32_t token)
{
    if (!t->pending) return FW_IDLE;
    if ((uint32_t)(now - t->start) >= t->limit) {
        t->pending = false;
        return FW_TIMEOUT;
    }
    if (!valid || token != t->token) return FW_WAIT;
    t->pending = false;
    return FW_DONE;
}
#endif
