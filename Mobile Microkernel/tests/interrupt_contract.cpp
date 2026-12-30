#include "chimera/mobile/interrupt.hpp"
#include <cassert>
#include <cstdint>

namespace {
std::uint32_t handled[2]{};
std::uint32_t acknowledged[2]{};
std::uint32_t eoi[2]{};
void handler(chimera::mobile::InterruptId, void* context) {
    ++*static_cast<std::uint32_t*>(context);
}
void ack(std::uint32_t cpu, chimera::mobile::InterruptId, void* context) {
    ++static_cast<std::uint32_t*>(context)[cpu];
}
}
int main() {
    using namespace chimera::mobile;
    InterruptController controller;
    InterruptController::Hooks hooks{ack, ack, acknowledged};
    assert(controller.initialize(2, hooks));
    assert(!controller.initialize(0));
    assert(controller.register_handler(0, 32, 2, handler, &handled[0]));
    assert(controller.register_handler(1, 32, 2, handler, &handled[1]));
    assert(!controller.register_handler(0, 32, 2, handler, &handled[0]));
    assert(!controller.register_handler(2, 33, 2, handler, &handled[0]));

    InterruptController::Irql old{};
    assert(controller.raise_irql(0, 3, old) && old == 0);
    assert(!controller.raise_irql(0, 2, old));
    assert(controller.dispatch(0, 32));
    assert(controller.pending(0) == 1 && handled[0] == 0);
    assert(controller.dispatch(1, 32));
    assert(handled[1] == 1 && controller.pending(1) == 0);
    assert(controller.lower_irql(0, old));
    assert(controller.drain_pending(0, 8) == 1);
    assert(handled[0] == 1 && controller.pending(0) == 0);
    assert(acknowledged[0] == 2 && acknowledged[1] == 2);
    assert(controller.current_irql(0) == 0);
    assert(!controller.dispatch(0, 0));
    assert(controller.pending(64) == 0);
    return 0;
}
