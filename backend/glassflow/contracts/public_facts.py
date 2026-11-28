from typing import Literal

from .common import DTO
from .cutting import CutMetrics


class PublicRunFacts(DTO):
    run_id: str
    dataset_id: str
    input_hash: str
    source_hashes: dict[str, str]
    result_refs: dict
    solver_config: dict
    cutting: CutMetrics
    facts_hash: str
    material_value_meaning: Literal["replacement_estimate_not_profit_or_sales"] = "replacement_estimate_not_profit_or_sales"
    official_closed_acceptance: Literal[False] = False
    readme_summary: str
