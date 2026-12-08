from datetime import date

import pandas as pd

from skypoints.redemptions import flatten, join_members

DOC = {
    "member_id": "223457",
    "feed_date": "20240115",
    "redemptions": [
        {"txn_id": "RX10091", "txn_date": "20240110", "partner": "AeroLink",
         "miles_redeemed": 12000, "status": "COMPLETED"},
        {"txn_id": "RX10092", "txn_date": "20240113", "partner": "SkyPoints",
         "miles_redeemed": 5000, "status": "pending"},
    ],
}


def test_one_row_per_redemption():
    flat, rejects = flatten([DOC])
    assert flat["txn_id"].tolist() == ["RX10091", "RX10092"]
    assert flat["member_id"].unique().tolist() == ["223457"]
    assert flat["feed_date"].iloc[0] == date(2024, 1, 15)
    assert flat["status"].tolist() == ["COMPLETED", "PENDING"]
    assert rejects.empty


def test_rejects_bad_and_duplicate_transactions():
    bad = {"member_id": "1", "feed_date": "20240115", "redemptions": [
        {"txn_id": "RX10091", "txn_date": "20240110", "partner": "A",
         "miles_redeemed": 100, "status": "COMPLETED"},
        {"txn_id": "RX10091", "txn_date": "20240110", "partner": "A",
         "miles_redeemed": 100, "status": "COMPLETED"},
        {"txn_id": "RX2", "txn_date": "20240120", "partner": "A",
         "miles_redeemed": -5, "status": "LOST"},
    ]}
    flat, rejects = flatten([bad])
    assert len(flat) == 1
    assert rejects["errors"].tolist() == [
        "DUPLICATE_TXN_ID",
        "TXN_AFTER_FEED_DATE; INVALID_MILES; INVALID_STATUS",
    ]


def test_left_join_matches_members_and_keeps_unmatched():
    flat, _ = flatten([DOC, {**DOC, "member_id": "999999", "redemptions": [
        {**DOC["redemptions"][0], "txn_id": "RX3"}]}])
    current = pd.DataFrame([{"member_id": "223457", "member_name": "Elena",
                             "country_code": "USA", "tier_code": "GLD"}])
    joined = join_members(flat, current)
    assert len(joined) == 3                                   # nothing dropped
    assert joined["member_found"].tolist() == [True, True, False]
    assert joined["member_name"].tolist()[:2] == ["Elena", "Elena"]


def test_rejects_boolean_miles_and_missing_partner():
    doc = {"member_id": "1", "feed_date": "20240115", "redemptions": [
        {"txn_id": "RX9", "txn_date": "20240110", "partner": "",
         "miles_redeemed": True, "status": "COMPLETED"}]}
    flat, rejects = flatten([doc])
    assert flat.empty
    assert rejects["errors"].tolist() == ["MISSING_PARTNER; INVALID_MILES"]


def test_document_without_a_redemptions_list_is_reported():
    docs = [{"member_id": "1", "feed_date": "20240115", "redemptions": {"txn_id": "RX1"}},
            {"member_id": "2", "feed_date": "20240115"},
            {"member_id": "3", "feed_date": "20240115", "redemptions": ["oops"]}]
    flat, rejects = flatten(docs)
    assert flat.empty
    assert rejects["errors"].tolist() == [
        "REDEMPTIONS_NOT_A_LIST", "REDEMPTIONS_NOT_A_LIST", "REDEMPTION_NOT_AN_OBJECT",
    ]
