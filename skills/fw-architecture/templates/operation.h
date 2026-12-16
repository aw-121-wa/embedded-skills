#ifndef FW_OPERATION_H
#define FW_OPERATION_H
#include <stdbool.h>
#include <stdint.h>

/* Zero-initialize. One owner, one outstanding request. Never recycle a token
 * until all old responses have expired. All time values use the same ticks. */
typedef enum { OP_IDLE, OP_WAITING, OP_CANCELLING, OP_FAULT } op_state;
typedef enum { OP_NONE, OP_COMPLETE, OP_REQUEST_STOP, OP_CANCELLED, OP_LOCKED } op_event;
typedef struct {
    op_state state;
    uint32_t token, since, timeout, stop_timeout;
} operation;

/* Reserve before submitting. Roll a failed submission into op_cancel. */
bool op_begin(operation *o, uint32_t token, uint32_t now, uint32_t timeout, uint32_t stop_timeout);
op_event op_cancel(operation *o, uint32_t now);
/* completed requires valid response AND release of all borrowed buffers.
 * On OP_REQUEST_STOP issue hardware cancellation once. stopped must refer
 * to this cancellation. Timeout takes precedence over completion. */
op_event op_step(operation *o, uint32_t now, bool completed, uint32_t token, bool stopped);
bool op_recover(operation *o, bool verified_quiescent);
#endif
