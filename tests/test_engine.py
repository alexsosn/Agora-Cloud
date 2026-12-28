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
