import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harborledger import hulls  # noqa: E402


def H(desc):
    return [h for h, _ in hulls.extract_hulls(desc)]


def test_basic_forms():
    assert H("USS GREEN BAY (LPD 20) FY25 DSRA") == ["LPD-20"]
    assert H("USS SAN DIEGO(LPD-22)FY18 SRA") == ["LPD-22"]
    assert H("CVN 75 EXECUTION") == ["CVN-75"]
    assert H("SUPPORT THE CVN74 REFUEL") == ["CVN-74"]


def test_underscore_prefix_bug_fixed():
    assert H("C460A_USS SAMPSON (DDG_102) SRA") == ["DDG-102"]
    names = hulls.extract_names("C460A_USS SAMPSON (DDG 102) SRA")
    assert names == [("USS", "SAMPSON")]


def test_multi_hull_and_t_prefix():
    assert H("SSN 802 AND 803 LONG LEAD TIME MATERIAL") == ["SSN-802", "SSN-803"]
    assert H("USNS JOHN LEWIS (T-AO 205) PSA") == ["AO-205"]
    # spelled out, it is still the class (JHSV -> EPF); changed 2026-12-01 after blind sample 2039
    assert H("JOINT HIGH SPEED VESSEL 11") == ["EPF-11"]
    assert H("JHSV 11 LONG LEAD") == ["EPF-11"]


def test_class_reference_is_not_a_ship():
    assert H("CONSTRUCTION OF DDG 51 CLASS DESTROYER") == []
    assert H("DDG 51 FLIGHT III") == []


def test_no_false_hits_inside_tokens():
    assert H("N0002417C2100") == []
    assert H("PSC 1905 PROCUREMENT") == []
    assert H("ADDG123") == []


def test_avail_and_fy():
    assert hulls.extract_avail("USS GREEN BAY (LPD 20) FY25 DSRA") == "DSRA"
    assert hulls.extract_avail("USS DONALD COOK (DDG 75) CNO EDSRA") == "EDSRA"
    assert hulls.extract_avail("USNS RICHARD BYRD FEBRUARY 2025 MID-TERM AVAILABLITY") == "MTA"
    assert hulls.extract_fy("USS GREEN BAY (LPD 20) FY25 DSRA") == 2025
    assert hulls.extract_fy("FY2019 SRA") == 2019


def test_gazetteer_resolution():
    g = hulls.Gazetteer()
    g.add("Arleigh Burke", "DDG-51", "wikipedia")
    r = hulls.resolve("USS ARLEIGH BURKE FY23 SIA", g)
    assert [(x["hull"], x["method"]) for x in r] == [("DDG-51", "gazetteer")]
    # explicit hull suppresses a duplicate gazetteer hit
    r = hulls.resolve("USS ARLEIGH BURKE (DDG 51) SRA", g)
    assert [(x["hull"], x["method"]) for x in r] == [("DDG-51", "regex_hull")]


def test_class_lead_program_reference_downweighted():
    r = hulls.resolve("DDG 51, PROP SHAFT", None)
    assert r[0]["method"] == "regex_hull_classlead" and r[0]["confidence"] < hulls.ASSERT_THRESHOLD
    r = hulls.resolve("USS ARLEIGH BURKE (DDG 51) FY23 SIA", None)
    assert r[0]["method"] == "regex_hull" and r[0]["confidence"] >= hulls.ASSERT_THRESHOLD


def test_parenthesised_designator():
    assert H("EXPEDITIONARY FAST TRANSPORT (EPF) 13") == ["EPF-13"]


def test_dry_dock_dd_is_not_a_destroyer():
    assert hulls.extract_hulls("BASE PRICE - DD1 CAISSON REPLACEMENT") == []
    assert hulls.extract_hulls("USNS MERCY (T-AH 19) ROH/DD 16") == [("AH-19", "T-AH 19")]
    assert [h for h, _ in hulls.extract_hulls("USS ROSS (DDG 71) FY19 SRA")] == ["DDG-71"]


def test_name_next_to_hull_is_a_label_not_a_second_ship():
    g = hulls.Gazetteer()
    g.add("SIOUX", "ATF-171", "wikipedia")          # an older ship with a similar name
    g.add("EARL WARREN", "AO-207", "wikipedia")
    r = hulls.resolve("USS SIOUX (LCS 11) PMAV OCONUS", g)
    assert [(x["hull"], x["method"]) for x in r] == [("LCS-11", "regex_hull")]
    # name and written hull disagree within the same class: kept for audit only, never linked
    r = hulls.resolve("USNS EARL WARREN (T-AO 208) POST SHAKEDOWN AVAILABILITY", g)
    assert [(x["hull"], x["confidence"] < hulls.ASSERT_THRESHOLD) for x in r] == [("AO-208", True)]
    # a name with no designator next to it is still looked up
    assert [x["hull"] for x in hulls.resolve("USNS EARL WARREN MTA FY25", g)] == ["AO-207"]


def test_round1_fixes_from_blind_sample_2031():
    g = hulls.Gazetteer()
    for n, h in (("MOUNT WHITNEY", "LCC-20"), ("RAPPAHANNOCK", "AO-204"), ("SPEARHEAD", "EPF-1"),
                 ("WALLY SCHIRRA", "AKE-8"), ("RICHARD E BYRD", "AKE-4"), ("PECOS", "AO-197")):
        g.add(n, h, "wikipedia")
    hs = lambda d: [(x["hull"], x["confidence"] >= hulls.ASSERT_THRESHOLD) for x in hulls.resolve(d, g)]
    # multi-ship, multi-option contracts are class-level
    assert all(not ok for _, ok in hs("SAN DIEGO LPD 4&LSD 41/49 NON-DOCKING MSMO"))
    # a designator inside a document code is not a ship
    assert hs("USS CAPE ST GEORGE (CG-71) SCMAV; SSP: TPPC-CG70-SWRMC18-S") == [("CG-71", True)]
    # short ranges expand; long "ranges" (years, codes) do not
    assert [h for h, _ in hs("SSN 810-811 FWD ASSEMBLY MATERIAL")] == ["SSN-810", "SSN-811"]
    assert [h for h, _ in hs("DDG 105-2019 SUPPORT")] == ["DDG-105"]
    # service craft
    assert hs("YRBM(L)-46 BERTHING BARGE") == [("YRBML-46", True)]
    assert hs("YTT-11 SLEP") == [("YTT-11", True)]
    # names: MT, a full stop, a misspelling, no prefix; an initial still does not end a name
    assert hs("USS MT WHITNEY  ROH - SETTLEMENT") == [("LCC-20", True)]
    assert hs("PERFORM THE ROH/DD ON THE USNS WALLY SCHIRRA. LEGE") == [("AKE-8", True)]
    assert hs("IGF::OT::IGF USNS RAPPAHANNICK MTA") == [("AO-204", True)]
    assert hs("IGF::CT::IGF SPEARHEAD-ROH-SOR-POP") == [("EPF-1", True)]
    assert hs("USNS RICHARD E. BYRD ROH FY24") == [("AKE-4", True)]
    # a bare word that is not a known ship name is not matched
    assert hs("GENERAL SRA SUPPORT SERVICES") == []


def test_round3_fixes_from_blind_sample_2033():
    g = hulls.Gazetteer()
    g.add("HARVEY MILK", "AO-206", "curated")
    g.add("PREVAIL", "AGOS-8", "wikipedia")
    g.add("MCKEE", "AS-41", "curated")
    hs = lambda d: [(x["hull"], x["confidence"] >= hulls.ASSERT_THRESHOLD) for x in hulls.resolve(d, g)]
    assert all(not ok for _, ok in hs("OVERHAUL OF TWO (2) FFG-7 CAT DIESEL ENGINES"))   # class reference
    assert hs("DDG1000/1 CUT, FABRICATE&PREP SHIPMENT MAST") == [("DDG-1000", True), ("DDG-1001", True)]
    assert [h for h, _ in hs("LPD 33, 34, AND 35 DD&CS")] == ["LPD-33", "LPD-34", "LPD-35"]
    assert hs("PLANNED MAINTENANCE LCS 1&3") == [("LCS-1", True), ("LCS-3", True)]
    assert all(not ok for _, ok in hs("GEDMS SHIPSETS FOR DDG 51"))                      # lead hull alone = class
    assert hs("USNS PREVAIL (TSV-1) DOCKING PHASED MAINTENANCE") == [("TSV-1", True)]   # new designator wins
    assert hs("USNS HARVEY MILK POST SHAKEDOWN AVAILABILITY") == [("AO-206", True)]
    assert hs("EX-MCKEE - ARTICLE 520 RELEASE") == [("AS-41", True)]
    assert hs("SERVICES ON YFNB-41") == [("YFNB-41", True)]


def test_lead_hull_alone_stays_a_class_reference():
    hs = lambda d: [(x["hull"], x["confidence"] >= hulls.ASSERT_THRESHOLD) for x in hulls.resolve(d, None)]
    assert hs("DDG 51 POST SHAKEDOWN AVAILABILITY EXECUTION FOR DDG 113 AND 115") == [
        ("DDG-51", False), ("DDG-113", True), ("DDG-115", True)]


def test_round4_fixes_from_blind_sample_2035():
    g = hulls.Gazetteer()
    g.add("HWW", "ESB-4", "curated")
    g.add("ARLEIGH BURKE", "DDG-51", "wikipedia")
    hs = lambda d: [(x["hull"], x["confidence"] >= hulls.ASSERT_THRESHOLD) for x in hulls.resolve(d, g)]
    assert hs("DDG 51 PSA AT PEARL HARBOR AWARD") == [("DDG-51", False)]            # new ship of the class
    assert hs("USS ARLEIGH BURKE (DDG 51) FY22 SRA") == [("DDG-51", True)]          # the ship itself
    assert hs("YD-259 FLOATING CRANE MAINTENANCE") == [("YD-259", True)]
    assert hs("USS HWW MTA FOR MSC AND FDRMC WORK ITEMS") == [("ESB-4", True)]


def test_psa_keeps_newer_lead_ships():
    hs = lambda d: [(x["hull"], x["confidence"] >= hulls.ASSERT_THRESHOLD) for x in hulls.resolve(d, None)]
    assert hs("DDG 1000 PSA-B AVAILABILITY") == [("DDG-1000", True)]
    assert hs("LCS 2 PSA 2 KNOWN SCOPE") == [("LCS-2", True)]


def test_round5_fixes_from_blind_sample_2037():
    g = hulls.Gazetteer()
    g.add("PATUXENT", "AO-201", "wikipedia")
    hs = lambda d: [(x["hull"], x["confidence"] >= hulls.ASSERT_THRESHOLD) for x in hulls.resolve(d, g)]
    assert [h for h, _ in hs("T-AO 214 - 221 DD&C BLOCK BUY")] == [f"AO-{n}" for n in range(214, 222)]
    assert hs("DETAIL DESIGN AND CONSTRUCTION OF LANDING CRAFT, UTILITY (LCU) 1700") in ([], [("LCU-1700", False)])
    assert hs("WORK ITEMS FOR USNS PATUXENT SHIP REPAIR") == [("AO-201", True)]


def test_round6_fixes_from_blind_sample_2039():
    g = hulls.Gazetteer()
    g.add("AMELIA EARHART", "AKE-6", "curated")
    g.add("MTW", "LCC-20", "curated")
    hs = lambda d: [(x["hull"], x["confidence"] >= hulls.ASSERT_THRESHOLD) for x in hulls.resolve(d, g)]
    assert hs("IGF::CL::IGF USNS AMELIA EARHART   CAT A FUNDING") == [("AKE-6", True)]
    assert hs("USS MTW -ROH") == [("LCC-20", True)]
    assert hs("JOINT HIGH SPEED VESSEL 11 LONG LEAD TIME MATERIAL UCA") == [("EPF-11", True)]


def test_round7_fixes_from_blind_sample_2041():
    g = hulls.Gazetteer()
    for n, h in (("CESAR CHAVEZ", "AKE-14"), ("STOUT", "DDG-55"), ("WALTER S DIEHL", "AO-193")):
        g.add(n, h, "wikipedia")
    hs = lambda d: [(x["hull"], x["confidence"] >= hulls.ASSERT_THRESHOLD) for x in hulls.resolve(d, g)]
    assert hs("PERFORM THE ROH//DD ON THE USNS CESAR CHAVEZ IGF::OT") == [("AKE-14", True)]
    assert hs("IGF::CT::IGF USS STOUT EM AVAIL") == [("DDG-55", True)]
    assert hs("N104A1 - PM1 - USNS DIEHL DE-ACTIVATION") == [("AO-193", True)]
    assert hs("IGF::CT::IGF RPRS/ALTS FOR LPD-17 FY-14 PMA") == [("LPD-17", True)]
    assert hs("200412!042697!1700!BZ004 !NAVAL SEA SYSTEMS COMMAND !N0002404C4152 !A!N! !N! !CVN 68 !") == []
