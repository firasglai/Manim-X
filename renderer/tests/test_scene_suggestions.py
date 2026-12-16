from __future__ import annotations

import copy
import json

import pytest

from renderer_agent.planning.latex_retrieval import LatexRetrievalFailure, canonical_json, chunk_latex, document_outline, prepare_latex_retrieval, sha256
from renderer_agent.planning.scene_suggestions import validate_project_suggestions
from renderer_agent.planning.sol import PROJECT_PLAN_PROMPT_VERSION, build_checkpoint_prompt
from test_latex_retrieval import write_project
from test_sol_planning import params


def fixture():
    section={"sectionId":"section_0123456789abcdef","citationId":"SRC_LATEX","sectionPath":["Definition"],"startLine":2,"endLine":9}
    content={"acts":[{"actNumber":1}],"suggestedScenes":[{"id":"scene_definition","title":"Definition","objective":"Understand the definition","estimatedSeconds":17,"curriculumActs":[1],"sourceSections":[section]},
    {"id":"scene_example","title":"Example","objective":"Use it","estimatedSeconds":14,"curriculumActs":[1],"sourceSections":[]}],"omittedSections":[]}
    request={"durationSeconds":31,"frozenRetrievalEvidence":{"documentOutline":{"totalSections":1,"truncated":False,"sections":[copy.deepcopy(section)]},"orderedChunks":[],"modelContext":""}}
    return content,request


def test_suggestions_exact_runtime_act_lineage_and_application_owned_coverage():
    content,request=fixture()
    content["sourceCoverage"]={"coveredSections":999}
    limitations=validate_project_suggestions(content,request)
    assert content["sourceCoverage"]=={"totalSections":1,"coveredSections":1,"omittedSections":0,"truncated":False,"outlineOnlySections":1}
    assert limitations[0].startswith("SOURCE_DETAIL_NOT_RETRIEVED")


@pytest.mark.parametrize("corruption",["missing","duration","unknown-act","uncovered-act","unknown-section","wrong-citation","wrong-lines","missing-section","covered-and-omitted","duplicate-id"])
def test_suggestions_reject_inconsistent_or_untrusted_provenance(corruption):
    content,request=fixture()
    scene=content["suggestedScenes"][0]
    if corruption=="missing": del content["suggestedScenes"]
    elif corruption=="duration": scene["estimatedSeconds"]=20
    elif corruption=="unknown-act": scene["curriculumActs"]=[2]
    elif corruption=="uncovered-act": content["acts"].append({"actNumber":2})
    elif corruption=="unknown-section": scene["sourceSections"][0]["sectionId"]="section_ffffffffffffffff"
    elif corruption=="wrong-citation": scene["sourceSections"][0]["citationId"]="SRC_OTHER"
    elif corruption=="wrong-lines": scene["sourceSections"][0]["endLine"]=999
    elif corruption=="missing-section": scene["sourceSections"]=[]
    elif corruption=="covered-and-omitted": content["omittedSections"]=[{"sectionId":scene["sourceSections"][0]["sectionId"],"reason":"Skip"}]
    else: content["suggestedScenes"][1]["id"]=scene["id"]
    with pytest.raises(ValueError): validate_project_suggestions(content,request)


def test_explicit_omissions_and_truncation_remain_visible():
    content,request=fixture()
    section=content["suggestedScenes"][0]["sourceSections"].pop()
    content["omittedSections"]=[{"sectionId":section["sectionId"],"reason":"Insufficient runtime for this advanced section."}]
    request["frozenRetrievalEvidence"]["documentOutline"].update(totalSections=20,truncated=True)
    limitations=validate_project_suggestions(content,request)
    assert content["sourceCoverage"]["omittedSections"]==20
    assert content["omittedSections"][0]["sectionPath"]==["Definition"]
    assert any(item.startswith("SOURCE_COVERAGE_INCOMPLETE") for item in limitations)


def test_outline_tracks_repeated_heading_occurrences_and_sibling_paths():
    text="\\section{First}\nIntro\n\\subsection{Example}\nOne\n\\subsection{Other}\nOther\n\\subsection{Example}\nTwo\n\\section{Second}\nEnd\n"
    checksum=sha256(text)
    outline=document_outline(chunk_latex(text,checksum),checksum,"SRC_LATEX",text)
    repeated=[item for item in outline["sections"] if item["sectionPath"]==["First","Example"]]
    assert len(repeated)==2 and repeated[0]["sectionId"]!=repeated[1]["sectionId"]
    assert repeated[0]["endLine"]<repeated[1]["startLine"]
    assert outline["sections"][-1]["sectionPath"]==["Second"]


def test_whole_document_outline_and_excerpts_share_one_context_budget(tmp_path):
    text="\n".join(f"\\section{{Topic {index}}}\nDefinition {index}. " + "detail "*220 for index in range(90))
    _,request=write_project(tmp_path,text)
    result=prepare_latex_retrieval(request)
    outline=result["evidence"]["documentOutline"]
    assert outline["totalSections"]==90
    assert outline["truncated"]
    assert len(canonical_json(outline).decode())+len(result["modelContext"])<=24_000
    prompt_request=params()
    prompt_request.update(planScope="project",frozenRetrievalEvidence={"documentOutline":outline,"orderedChunks":result["evidence"]["orderedChunks"],"modelContext":result["modelContext"]})
    payload=json.loads(build_checkpoint_prompt(prompt_request,"educational"))
    assert payload["promptTemplateVersion"]==PROJECT_PLAN_PROMPT_VERSION
    assert "orderedChunks" not in payload["frozenRetrievalEvidence"]


def test_requested_section_occurrence_limits_retrieval_despite_opposing_query(tmp_path):
    text="\\section{First}\nIntro\n\\subsection{Example}\nApple apple apple.\n\\subsection{Other}\nOther.\n\\subsection{Example}\nBanana explanation.\n"
    _,request=write_project(tmp_path,text)
    request["query"]="apple"
    initial=prepare_latex_retrieval(request)
    selected=[item for item in initial["evidence"]["documentOutline"]["sections"] if item["sectionPath"]==["First","Example"]][-1]
    request["requestedSections"]=[selected]
    focused=prepare_latex_retrieval(request)
    assert focused["evidence"]["orderedChunks"]
    assert all(chunk["locator"]["startLine"]>=selected["startLine"] for chunk in focused["evidence"]["orderedChunks"])
    assert "Banana" in focused["modelContext"] and "Apple apple" not in focused["modelContext"]
    request["requestedSections"][0]["endLine"]=999
    with pytest.raises(LatexRetrievalFailure) as error:
        prepare_latex_retrieval(request)
    assert error.value.code=="SOURCE_SECTION_INVALID"
