from ebrdb.normalize import clean_address, clean_owner, is_entity
import pandas as pd
from ebrdb.owners import build_owner_table


def test_owner_variants_clean_equal():
    a = clean_owner("Acme Holdings, L.L.C.")
    assert a == clean_owner("THE ACME HOLDINGS LLC") == clean_owner("Acme Holdings LLC.")


def test_owner_ampersand_and_people():
    assert clean_owner("Smith & Sons Inc.") == "SMITH AND SONS INC"
    assert not is_entity(clean_owner("SMITH JOHN A"))
    assert is_entity(clean_owner("River Bend Properties LLC"))


def test_address():
    assert clean_address("1234 Main Street, Suite 200") == "1234 MAIN ST"
    assert clean_address("9765 BARINGER ROAD #5") == "9765 BARINGER RD"
    assert clean_address("4964 Constitution Ave.") == "4964 CONSTITUTION AVE"
    assert clean_address(None) == ""


def test_clustering_merges_variants_but_not_numbered_entities():
    raw = pd.DataFrame({"owner_raw": ["ACME HOLDINGS LLC", "ACME HOLDINGS, L.L.C.", "ACME HOLDINGS 2 LLC",
                                      "ACME HOLDINGS 1 LLC", "ACME HOLDINGS LLC."],
                        "parcel_count": [3, 1, 2, 2, 1]})
    owners, review, _ = build_owner_table(raw)
    ids = dict(zip(owners.owner_raw, owners.owner_cluster_id))
    assert ids["ACME HOLDINGS LLC"] == ids["ACME HOLDINGS, L.L.C."] == ids["ACME HOLDINGS LLC."]
    assert len({ids["ACME HOLDINGS LLC"], ids["ACME HOLDINGS 2 LLC"], ids["ACME HOLDINGS 1 LLC"]}) == 3
