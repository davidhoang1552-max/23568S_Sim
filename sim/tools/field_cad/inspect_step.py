"""Inventory the official V5RC Override field STEP assembly (P2B-1).

Read-only analysis of a staged SolidWorks AP214 STEP file. Counts placed
instances per product name by walking PRODUCT, PRODUCT_DEFINITION,
PRODUCT_DEFINITION_FORMATION_WITH_SPECIFIED_SOURCE, and
NEXT_ASSEMBLY_USAGE_OCCURRENCE records. Entities are assumed single-line,
which holds for the 276-9250 export. Reconciles against the game manual
Appendix A counts: 56 Cups, 63 Pins, 9 Goals, 4 Toggles.
"""
from __future__ import annotations

import argparse
import collections
import re
from pathlib import Path

import yaml

PAT_NAUO = re.compile(r"^#(\d+) = NEXT_ASSEMBLY_USAGE_OCCURRENCE \( (.*?) \) ;\s*$")
PAT_PD = re.compile(r"^#(\d+) = PRODUCT_DEFINITION \( '([^']*)', '([^']*)', #(\d+), #(\d+) \)\s*;")
PAT_PDF = re.compile(r"^#(\d+) = PRODUCT_DEFINITION_FORMATION_WITH_SPECIFIED_SOURCE \( '([^']*)', '([^']*)', #(\d+), \.NOT_KNOWN\. \)\s*;")
PAT_PRODUCT = re.compile(r"^#(\d+) = PRODUCT \( '([^']*)'")

EXPECTED = {"cups": 56, "pins": 63, "goals": 9, "toggles": 4}

CUP_PRODUCT = "276-9250-81x"
PIN_PRODUCTS = (
    "276-9250-80x_Blue-Neutral",
    "276-9250-80x_Red-Neutral",
    "276-9250-80x_Neutral-Neutral",
    "276-9250-80x_Red-Blue",
)
GOAL_PREFIX = "276-9250-840_"
TOGGLE_PRODUCTS = ("276-9250-830_276-9250-831", "276-9250-830_276-9250-832")


def parse_step(lines) -> dict:
    products: dict[str, str] = {}
    pds: dict[str, str] = {}
    pdfs: dict[str, str] = {}
    child_instances: collections.Counter = collections.Counter()
    for line in lines:
        match = PAT_NAUO.match(line)
        if match:
            parts = [part.strip() for part in match.group(2).split(",")]
            child_instances[parts[4].lstrip("#")] += 1
            continue
        match = PAT_PD.match(line)
        if match:
            pds[match.group(1)] = match.group(4)
            continue
        match = PAT_PDF.match(line)
        if match:
            pdfs[match.group(1)] = match.group(4)
            continue
        match = PAT_PRODUCT.match(line)
        if match:
            products[match.group(1)] = match.group(2)
            continue

    def product_name(pd_id: str) -> str:
        pdf_id = pds.get(pd_id)
        if pdf_id is None:
            return ""
        return products.get(pdfs.get(pdf_id, ""), "")

    by_name: collections.Counter = collections.Counter()
    for pd_id, count in child_instances.items():
        name = product_name(pd_id)
        if name:
            by_name[name] += count
    return {
        "products": dict(sorted(products.items())),
        "instances_by_product": dict(sorted(by_name.items(), key=lambda kv: (-kv[1], kv[0]))),
        "total_instances": int(sum(by_name.values())),
    }


def element_totals(instances: dict[str, int]) -> dict[str, int]:
    cups = instances.get(CUP_PRODUCT, 0)
    pins = sum(instances.get(name, 0) for name in PIN_PRODUCTS)
    goals = sum(count for name, count in instances.items() if name.startswith(GOAL_PREFIX))
    toggles = sum(instances.get(name, 0) for name in TOGGLE_PRODUCTS)
    return {"cups": cups, "pins": pins, "goals": goals, "toggles": toggles}


def reconcile(totals: dict[str, int]) -> list[str]:
    problems = []
    for key, expected in EXPECTED.items():
        if totals.get(key) != expected:
            problems.append(f"{key}: expected {expected}, found {totals.get(key)}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="inventory a V5RC field STEP assembly")
    parser.add_argument("step", type=Path, help="path to the official field STEP file")
    parser.add_argument("--out", type=Path, default=None, help="write the inventory YAML here")
    args = parser.parse_args()
    with args.step.open("r", encoding="latin-1") as handle:
        inventory = parse_step(handle)
    totals = element_totals(inventory["instances_by_product"])
    inventory["element_totals"] = totals
    inventory["expected_element_totals"] = dict(EXPECTED)
    inventory["reconciles"] = not reconcile(totals)
    problems = reconcile(totals)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(yaml.safe_dump(inventory, sort_keys=False), encoding="utf-8")
    print(f"total_instances={inventory['total_instances']}")
    print(f"element_totals={totals}")
    if problems:
        print("reconcile=FAIL")
        for problem in problems:
            print(f"  {problem}")
        return 1
    print("reconciles=ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())