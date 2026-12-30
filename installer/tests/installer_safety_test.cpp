#include "chimera/installer_core.hpp"
#include <filesystem>
#include <fstream>
#include <iostream>

namespace fs = std::filesystem;
using namespace chimera::installer;

static int failures = 0;
#define CHECK(expr) do { if (!(expr)) { std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << " " #expr << "\n"; ++failures; } } while (0)

int main() {
    const fs::path base = fs::temp_directory_path() / "chimera-installer-safety-test";
    std::error_code ec;
    fs::remove_all(base, ec);
    fs::create_directories(base / "source");
    {
        std::ofstream f(base / "source" / "payload.txt");
        f << "safe payload";
    }

    Installer installer;
    InstallPlan plan;
    plan.source_root = base / "source";
    plan.target_root = base / "source" / "nested-target";
    plan.dry_run = false;
    CHECK(installer.execute(plan, true) == 4);
    CHECK(!fs::exists(plan.target_root));

    // A symlink in the input tree is rejected during preflight, before any
    // target tree is created or any payload is copied.
    {
        std::ofstream f(base / "outside.txt");
        f << "outside";
    }
    fs::create_symlink(base / "outside.txt", base / "source" / "redirect", ec);
    if (!ec) {
        plan.target_root = base / "target";
        CHECK(installer.execute(plan, true) == 4);
        CHECK(!fs::exists(plan.target_root));
        fs::remove(base / "source" / "redirect", ec);
    }

    // A non-overlapping regular-file source remains installable.
    plan.target_root = base / "target";
    CHECK(installer.execute(plan, true) == 0);
    CHECK(fs::exists(plan.target_root / "payload.txt"));
    std::ifstream copied(plan.target_root / "payload.txt");
    std::string contents;
    std::getline(copied, contents);
    CHECK(contents == "safe payload");

    fs::remove_all(base, ec);
    if (failures != 0) return 1;
    std::cout << "Installer source-tree safety: PASS\n";
    return 0;
}
