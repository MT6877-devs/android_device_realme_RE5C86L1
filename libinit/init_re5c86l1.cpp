// SPDX-License-Identifier: Apache-2.0
#include <cstring>
#include <string>

#include <android-base/logging.h>
#include <android-base/properties.h>

#define _REALLY_INCLUDE_SYS__SYSTEM_PROPERTIES_H_
#include <sys/_system_properties.h>

#include "vendor_init.h"

using android::base::GetProperty;

namespace {

struct Variant {
    const char* prjname;
    const char* model;
    const char* name;
    const char* market_name;
};

constexpr Variant kVariants[] = {
    {"23709", "RMX3870", "RMX3870IN", "realme P1 5G"},
    {"23707", "RMX3869", "RMX3869IN", "NARZO 70 5G"},
};

constexpr const char* kRoPropSources[] = {
    "",
    "bootimage.",
    "odm.",
    "product.",
    "system.",
    "system_ext.",
    "vendor.",
};

void property_override(const char* prop, const char* value, bool add = true) {
    auto* pi = const_cast<prop_info*>(__system_property_find(prop));
    if (pi != nullptr) {
        __system_property_update(pi, value, strlen(value));
    } else if (add) {
        __system_property_add(prop, strlen(prop), value, strlen(value));
    }
}

void set_ro_product_prop(const char* key, const char* value) {
    for (const char* source : kRoPropSources) {
        std::string prop = std::string("ro.product.") + source + key;
        property_override(prop.c_str(), value);
    }
}

}  // namespace

void vendor_load_properties() {
    const std::string prjname = GetProperty("ro.boot.prjname", "");
    const Variant* matched = nullptr;
    for (const auto& variant : kVariants) {
        if (prjname == variant.prjname) {
            matched = &variant;
            break;
        }
    }
    if (matched == nullptr) {
        LOG(WARNING) << "RE5C86L1 libinit: unknown ro.boot.prjname='" << prjname
                     << "'; keeping RE5C86L1 defaults";
        return;
    }

    set_ro_product_prop("model", matched->model);
    set_ro_product_prop("name", matched->name);
    property_override("ro.vendor.oplus.market.name", matched->market_name);
    property_override("ro.build.product", "RE5C86L1");
}
