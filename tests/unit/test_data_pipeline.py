from data_pipeline.schemas import SourceHierarchyLevel


def test_source_hierarchy_levels_order() -> None:
    assert SourceHierarchyLevel.NORMA_VIGENTE < SourceHierarchyLevel.INFORME_OFICIO_SUNAT
    assert SourceHierarchyLevel.OTRAS_RTF_CASACIONES < SourceHierarchyLevel.SENAL_ESPECIALISTA_NO_CITABLE
