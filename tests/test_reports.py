import pandas as pd

from skypoints.reports import column_loss, names_with_several_ids, unusual_member_ids


def members(*pairs):
    return pd.DataFrame([{"member_name": n, "member_id": i} for n, i in pairs], dtype=object)


def test_names_used_by_several_ids():
    df = members(("Ravi", "223458"), ("Ravi", "991234"), ("Elena", "223457"))
    assert names_with_several_ids(df) == ["Ravi"]


def test_unusual_member_id_lengths_in_pdf_sample():
    df = members(("Elena", "223457"), ("Ravi", "223458"), ("Mateo", "223459"),
                 ("Nora", "22345"), ("Jacob", "2256"))
    assert unusual_member_ids(df) == ["22345", "2256"]


def test_column_loss_between_raw_and_staging():
    cols = ["member_name", "member_id", "tier_code", "agent_name", "state", "country",
            "post_code", "is_active"]
    raw = pd.DataFrame([dict.fromkeys(cols, "x") for _ in range(5)], dtype=object)
    staged = raw.copy()
    staged.loc[1:, "agent_name"] = None          # what the PDF's staging table shows
    assert column_loss(raw, staged) == {"agent_name": {"raw": 5, "staging": 1}}
    assert column_loss(raw, raw) == {}
