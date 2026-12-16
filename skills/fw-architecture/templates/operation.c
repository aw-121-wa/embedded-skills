#include "operation.h"

bool op_begin(operation *o, uint32_t token, uint32_t now, uint32_t timeout, uint32_t stop_timeout)
{
    if (o->state != OP_IDLE || !timeout || !stop_timeout ||
        timeout > INT32_MAX || stop_timeout > INT32_MAX) return false;
    *o = (operation){OP_WAITING, token, now, timeout, stop_timeout};
    return true;
}

op_event op_cancel(operation *o, uint32_t now)
{
    if (o->state != OP_WAITING) return OP_NONE;
    o->state = OP_CANCELLING;
    o->since = now;
    return OP_REQUEST_STOP;
}

op_event op_step(operation *o, uint32_t now, bool completed, uint32_t token, bool stopped)
{
    uint32_t elapsed = now - o->since;
    switch (o->state) {
    case OP_IDLE: return OP_NONE;
    case OP_WAITING:
        if (elapsed >= o->timeout) return op_cancel(o, now);
        if (!completed || token != o->token) return OP_NONE;
        o->state = OP_IDLE;
        return OP_COMPLETE;
    case OP_CANCELLING:
        if (elapsed >= o->stop_timeout) break;
        if (!stopped || token != o->token) return OP_NONE;
        o->state = OP_IDLE;
        return OP_CANCELLED;
    case OP_FAULT: return OP_LOCKED;
    default: break;
    }
    o->state = OP_FAULT;
    return OP_LOCKED;
}

bool op_recover(operation *o, bool verified_quiescent)
{
    if (o->state != OP_FAULT || !verified_quiescent) return false;
    *o = (operation){0};
    return true;
}
