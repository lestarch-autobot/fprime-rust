// ======================================================================
// \title  FprimeRust.cpp
// \brief  fprime-rust C++ runtime implementation
// ======================================================================
#include <FprimeRust/FprimeRust.hpp>

#include <cstring>
#include <limits>

#include <Fw/Types/Assert.hpp>

namespace FprimeRust {

FwSizeType copyBytes(CHAR* destination, FwSizeType destinationSize, const CHAR* bytes, FwSizeType length) {
    FW_ASSERT(destination != nullptr);
    FW_ASSERT(destinationSize > 0);
    FwSizeType count = (length < destinationSize - 1) ? length : destinationSize - 1;
    if (bytes == nullptr) {
        count = 0;
    }
    // Stop at an interior NUL: the carrier is a C string
    for (FwSizeType i = 0; i < count; i++) {
        if (bytes[i] == '\0') {
            count = i;
            break;
        }
    }
    if (count > 0) {
        (void)std::memcpy(destination, bytes, static_cast<size_t>(count));
    }
    destination[count] = '\0';
    return count;
}

void assignString(Fw::StringBase& destination, const CHAR* bytes, FwSizeType length) {
    // `%.*s` stops at `length` or an interior NUL, and the carrier's own format bounds the copy at its capacity
    const FwSizeType bound = (length > static_cast<FwSizeType>(std::numeric_limits<int>::max()))
                                 ? static_cast<FwSizeType>(std::numeric_limits<int>::max())
                                 : length;
    if (bytes == nullptr || bound == 0) {
        destination = "";
        return;
    }
    (void)destination.format("%.*s", static_cast<int>(bound), bytes);
}

}  // namespace FprimeRust

extern "C" {

void fprime_rust_string_assign(void* carrier, const CHAR* bytes, FwSizeType length) {
    FW_ASSERT(carrier != nullptr);
    FprimeRust::assignString(*static_cast<Fw::StringBase*>(carrier), bytes, length);
}

}  // extern "C"
