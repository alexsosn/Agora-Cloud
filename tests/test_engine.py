from engine import concordance, passage, frequency

def test_gothic():
    result = concordance("gothic", "frijon", 2)
    assert result["total"] == 84
    assert len(result["hits"]) == 2
    assert passage("gothic", "JOHN", 16, 27)["found"]
    assert frequency("gothic", "frijon")["total"] == 84
