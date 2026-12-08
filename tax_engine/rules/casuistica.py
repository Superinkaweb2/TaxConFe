from enum import Enum
from pydantic import BaseModel
from tax_engine.rules.base import RuleFinding


class CasuisticaCode(str, Enum):
    V_01 = "V-01"
    V_02 = "V-02"
    V_03 = "V-03"
    V_04 = "V-04"
    V_05 = "V-05"
    V_06 = "V-06"
    V_07 = "V-07"
    V_08 = "V-08"
    V_09 = "V-09"
    V_10 = "V-10"
    V_11 = "V-11"
    V_12 = "V-12"
    V_13 = "V-13"
    V_14 = "V-14"
    C_01 = "C-01"
    C_02 = "C-02"
    C_03 = "C-03"
    C_04 = "C-04"
    C_05 = "C-05"
    C_06 = "C-06"
    C_07 = "C-07"
    C_08 = "C-08"
    C_09 = "C-09"
    C_10 = "C-10"
    C_11 = "C-11"
    C_12 = "C-12"
    C_13 = "C-13"
    C_14 = "C-14"
    C_15 = "C-15"
    C_16 = "C-16"
    C_17 = "C-17"
    C_18 = "C-18"
    C_19 = "C-19"
    C_20 = "C-20"
    C_21 = "C-21"
    S_01 = "S-01"
    S_02 = "S-02"
    S_03 = "S-03"
    S_04 = "S-04"
    S_05 = "S-05"
    S_06 = "S-06"
    S_07 = "S-07"
    S_08 = "S-08"
    S_09 = "S-09"
    R_01 = "R-01"
    R_02 = "R-02"
    R_03 = "R-03"
    R_04 = "R-04"
    R_05 = "R-05"
    R_06 = "R-06"
    R_07 = "R-07"
    R_08 = "R-08"
    R_09 = "R-09"
    N_01 = "N-01"
    N_02 = "N-02"
    N_03 = "N-03"
    N_04 = "N-04"
    N_05 = "N-05"
    N_06 = "N-06"
    N_07 = "N-07"
    N_08 = "N-08"
    N_09 = "N-09"
    N_10 = "N-10"
    N_11 = "N-11"
    N_12 = "N-12"


class CasuisticaOutcome(BaseModel):
    code: CasuisticaCode
    passed: bool
    target_boxes: list[str]
    findings: list[RuleFinding]


class CasuisticaEvaluator:
    def evaluate_block(self, block_prefix: str, context: dict) -> list[CasuisticaOutcome]:
        raise NotImplementedError
