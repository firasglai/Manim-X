from __future__ import annotations
import copy
import pytest
from renderer_agent.planning.charters import ROOT,assemble_stage_request,load_manifest,load_valid_artifacts,run_evaluation,validate_manifest
def test_manifest_has_six_hashed_charters_covering_eight_artifacts():
 stages=validate_manifest(); assert len(stages)==6; assert {k for s in stages for k in s["outputArtifactTypes"]}=={"intent-brief","source-pack","knowledge-map","curriculum","math-dossier","style-charter","storyboard","scene-spec"}
def test_stage_request_is_frozen_and_performs_no_model_call():
 request=assemble_stage_request("scene-specification-composer",load_valid_artifacts(),{"educational":"approved"}); assert request["modelCall"] is False; assert len(request["charterHash"])==64; assert not any(request["capabilities"].values())
def test_missing_stale_and_unapproved_inputs_are_rejected():
 artifacts=load_valid_artifacts()
 with pytest.raises(ValueError,match="gate is not approved"): assemble_stage_request("visual-language-director",artifacts,{})
 stale=copy.deepcopy(artifacts); next(a for a in stale if a["artifactType"]=="curriculum")["status"]="stale"
 with pytest.raises(ValueError,match="is stale"): assemble_stage_request("math-symbol-director",stale)
def test_forbidden_manifest_capability_is_rejected():
 manifest=load_manifest();manifest["stages"][0]["capabilities"]["network"]=True
 with pytest.raises(ValueError,match="forbidden capability"):validate_manifest(manifest)
def test_frozen_evaluation_cases_all_pass():
 report=run_evaluation(ROOT/"examples/charter-evaluation/cases.jsonl");assert report["passed"] is True;assert report["modelCalls"]==0;assert report["caseCount"]==12
