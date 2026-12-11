#!/usr/bin/env python3
"""Compile the real SG ranking code without a full Chromium checkout.

This is a component smoke test. It does not compile Chromium APIs, exercise
browser eligibility checks, or establish that tabs, drafts, or streams survive.
"""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile


def balanced_block(text, marker):
    start = text.index(marker)
    opening = text.index("{", start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path,
                        default=Path(__file__).resolve().parents[1])
    parser.add_argument("--compiler", default="c++")
    args = parser.parse_args()
    source = args.source_root / (
        "chrome/browser/performance_manager/policies/page_discarding_helper.cc")
    code = source.read_text()
    helper = balanced_block(code, "constexpr bool PreferHigherReclaim(")
    promotion = balanced_block(
        code, "if (guarded_largest && candidates.size() > 1) {")
    compiler = shutil.which(args.compiler)
    if not compiler:
        parser.error("A C++17 compiler is required for this component smoke test")

    fixture = r'''
#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <map>
#include <vector>

@@HELPER@@

struct Weak {
  size_t index;
  size_t get() const { return index; }
};
struct Proxy {
  size_t index;
  Weak page_node() const { return {index}; }
};
struct Size {
  uint64_t value;
  uint64_t InKiB() const { return value; }
};

std::vector<size_t> Order(std::vector<uint64_t> weights,
                          bool guarded_largest = true) {
  std::vector<Proxy> candidates;
  std::map<size_t, Size> page_node_footprint;
  for (size_t i = 0; i < weights.size(); ++i) {
    candidates.push_back({i});
    page_node_footprint.emplace(i, Size{weights[i]});
  }
  @@PROMOTION@@
  std::vector<size_t> order;
  while (!candidates.empty()) {
    order.push_back(candidates.back().index);
    candidates.pop_back();
  }
  return order;
}

int main() {
  unsigned passed = 0;
  auto check = [&](bool ok, const char* name) {
    if (!ok) { std::cerr << "FAIL: " << name << '\n'; std::exit(1); }
    ++passed;
  };
  constexpr uint64_t M = 1024;
  const auto max = std::numeric_limits<uint64_t>::max();
  check(!PreferHigherReclaim(0, max), "unknown baseline keeps recency");
  check(!PreferHigherReclaim(64*M, 128*M-1), "one KiB below threshold");
  check(PreferHigherReclaim(64*M, 128*M), "exact 64 MiB gain");
  check(!PreferHigherReclaim(max, 1), "unsigned subtraction guard");
  check(PreferHigherReclaim(max-64*M, max), "near maximum valid delta");
  check(Order({}).empty(), "empty candidate set");
  check(Order({0}) == std::vector<size_t>{0}, "single unknown candidate");
  check(Order({192*M, 0}) == std::vector<size_t>({1, 0}),
        "unknown legacy estimate does not reorder");
  check(Order({128*M, 64*M}) == std::vector<size_t>({0, 1}),
        "threshold selects larger candidate");
  check(Order({128*M-1, 64*M}) == std::vector<size_t>({1, 0}),
        "subthreshold retains recency");
  check(Order({256*M, 256*M, 64*M}) == std::vector<size_t>({1, 2, 0}),
        "equal large estimates keep older candidate first");
  check(Order({256*M, 192*M, 64*M}) == std::vector<size_t>({0, 2, 1}),
        "largest wins with remaining upstream order preserved");
  check(Order({256*M, 64*M}, false) == std::vector<size_t>({1, 0}),
        "disabled feature keeps recency");
  check(Order({0, 64*M}) == std::vector<size_t>({1, 0}),
        "unknown other estimate does not reorder");
  std::cout << passed << '\n';
}
'''.replace("@@HELPER@@", helper).replace("@@PROMOTION@@", promotion)
    with tempfile.TemporaryDirectory(prefix="sg-tab-memory-smoke-") as temp:
        cpp = Path(temp) / "smoke.cc"
        binary = Path(temp) / "smoke"
        cpp.write_text(fixture)
        subprocess.run([compiler, "-std=c++17", "-O2", "-Wall", "-Wextra",
                        "-Werror", str(cpp), "-o", str(binary)], check=True)
        result = subprocess.run([str(binary)], check=True, text=True,
                                capture_output=True)
    print(json.dumps({
        "status": "passed",
        "checks": int(result.stdout.strip()),
        "component": "verbatim native ranking helper and promotion block",
        "source_sha256": hashlib.sha256(code.encode()).hexdigest(),
        "chromium_built": False,
        "chromium_integration_tests_run": False,
    }, indent=2))


if __name__ == "__main__":
    main()
