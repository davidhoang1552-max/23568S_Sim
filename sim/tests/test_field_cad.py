import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "field_cad"))

import inspect_step


SYNTHETIC_STEP = """\
#1 = PRODUCT ( '276-9250-81x', '276-9250-81x', '', ( #10 ) ) ;
#2 = PRODUCT ( '276-9250-80x_Red-Neutral', '276-9250-80x_Red-Neutral', '', ( #11 ) ) ;
#3 = PRODUCT ( '276-9250-840_Red 2', '276-9250-840_Red 2', '', ( #12 ) ) ;
#4 = PRODUCT ( '276-9250-830_276-9250-831', '276-9250-830_276-9250-831', '', ( #13 ) ) ;
#10 = PRODUCT_DEFINITION_FORMATION_WITH_SPECIFIED_SOURCE ( 'ANY', '', #1, .NOT_KNOWN. ) ;
#11 = PRODUCT_DEFINITION_FORMATION_WITH_SPECIFIED_SOURCE ( 'ANY', '', #2, .NOT_KNOWN. ) ;
#12 = PRODUCT_DEFINITION_FORMATION_WITH_SPECIFIED_SOURCE ( 'ANY', '', #3, .NOT_KNOWN. ) ;
#13 = PRODUCT_DEFINITION_FORMATION_WITH_SPECIFIED_SOURCE ( 'ANY', '', #4, .NOT_KNOWN. ) ;
#20 = PRODUCT_DEFINITION ( 'UNKNOWN', '', #10, #30 ) ;
#21 = PRODUCT_DEFINITION ( 'UNKNOWN', '', #11, #31 ) ;
#22 = PRODUCT_DEFINITION ( 'UNKNOWN', '', #12, #32 ) ;
#23 = PRODUCT_DEFINITION ( 'UNKNOWN', '', #13, #33 ) ;
#30 = PRODUCT_DEFINITION_CONTEXT ( 'detailed design', #40, 'design' ) ;
#31 = PRODUCT_DEFINITION_CONTEXT ( 'detailed design', #41, 'design' ) ;
#32 = PRODUCT_DEFINITION_CONTEXT ( 'detailed design', #42, 'design' ) ;
#33 = PRODUCT_DEFINITION_CONTEXT ( 'detailed design', #43, 'design' ) ;
#100 = NEXT_ASSEMBLY_USAGE_OCCURRENCE ( 'NAUO1', ' ', ' ', #20, #21, $ ) ;
#101 = NEXT_ASSEMBLY_USAGE_OCCURRENCE ( 'NAUO2', ' ', ' ', #20, #21, $ ) ;
#102 = NEXT_ASSEMBLY_USAGE_OCCURRENCE ( 'NAUO3', ' ', ' ', #20, #22, $ ) ;
#103 = NEXT_ASSEMBLY_USAGE_OCCURRENCE ( 'NAUO4', ' ', ' ', #20, #23, $ ) ;
"""


def test_parse_step_counts_instances_by_product_name():
    inventory = inspect_step.parse_step(SYNTHETIC_STEP.splitlines())
    assert inventory["total_instances"] == 4
    assert inventory["instances_by_product"]["276-9250-80x_Red-Neutral"] == 2
    assert inventory["instances_by_product"]["276-9250-840_Red 2"] == 1
    assert "276-9250-81x" not in inventory["instances_by_product"]


def test_element_totals_and_reconcile():
    inventory = inspect_step.parse_step(SYNTHETIC_STEP.splitlines())
    totals = inspect_step.element_totals(inventory["instances_by_product"])
    assert totals == {"cups": 0, "pins": 2, "goals": 1, "toggles": 1}
    problems = inspect_step.reconcile(totals)
    assert any("cups: expected 56" in problem for problem in problems)
    assert inspect_step.reconcile(inspect_step.EXPECTED) == []