from engine import concordance, passage, frequency

def test_gothic():
    result = concordance("gothic", "frijon", 2)
    assert result["total"] == 84
    assert len(result["hits"]) == 2
    assert passage("gothic", "JOHN", 16, 27)["found"]
    assert frequency("gothic", "frijon")["total"] == 84

def test_morphology_and_collocations():
    from engine import search_tokens, collocations, describe
    assert "morph_Tense" in describe("gothic")["loaded_node_features"]
    assert search_tokens("gothic", lemma="frijon")["total"] == 84
    past = search_tokens("gothic", lemma="frijon", feature="morph_Tense", value="Past")
    assert 0 < past["total"] < 84
    result = collocations("gothic", "frijon")
    assert result["anchors"] == 84
    assert result["collocations"]


def test_parallels():
    from engine import similar, verse_index, latent_vectors
    def project(corpus, revision):
        return latent_vectors(verse_index(corpus)[-1], "cpu"), "cpu"
    result = similar("gothic", "MARK", 1, 3, 5, "hybrid", project)
    assert result["source"]["revision"]
    assert result["hits"][0]["reference"] == ["LUKE", 3, 4]
    assert "wopjan" in result["hits"][0]["shared_lemmas"]
    assert all(hit["reference"] != result["reference"] for hit in result["hits"])
    assert similar("gothic", "MARK", 1, 3, 1, "lexical", None)["hits"][0]["latent"] is None
    assert not similar("gothic", "MARK", 999, 3, 1, "hybrid", None)["found"]


def test_gpu_unavailable(monkeypatch):
    import app
    import json
    def unavailable(matrix):
        raise app.gr.Error("ZeroGPU quota exceeded")
    monkeypatch.setattr(app, "project_on_device", unavailable)
    app.projection.cache_clear()
    try:
        result = json.loads(app.similar_passages("MARK", 1, 3))
        assert result["projection_device"] == "cpu_fallback"
        assert result["hits"][0]["reference"] == ["LUKE", 3, 4]
    finally:
        app.projection.cache_clear()
