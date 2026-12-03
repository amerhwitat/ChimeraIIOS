from tools.cognition.chimera_hardware_recommender import recommend

def test_online_metadata_is_attached_as_provenance_not_installable_code():
    catalog={"sources":[{"repository":"torvalds/linux","commit":"abc123","path":"drivers/net/ethernet/realtek/r8169_main.c","blob_sha":"a"*40,"html_url":"https://github.com/torvalds/linux/blob/abc/r8169_main.c","license_policy":"per-file SPDX review","status":"metadata-only-review-required"}]}
    inventory={"host":{"arch":"x86_64"},"devices":[{"raw":"Realtek RTL8111"}]}
    result=recommend(inventory,catalog)
    realtek=next(x for x in result["recommendations"] if x["vendor_family"]=="Realtek" and x["class"]=="network")
    assert realtek["upstream_sources"][0]["repository"]=="torvalds/linux"
    assert realtek["automatic_install"] is False
    assert realtek["evidence_grade"]=="E1-source-metadata-only"

def test_recommender_does_not_claim_trained_llm():
    result=recommend({"host":{},"devices":[]},{})
    assert result["model"]["trained"] is False
    assert result["model"]["llm_inference"]=="not-configured"
