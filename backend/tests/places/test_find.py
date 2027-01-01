import pytest

from app.models import Town, ZipCode
from app.places.find import find_positions
from app.places.names import town_search_name

STATE_FIRST = """
OH-SAMPLETON, 1000 SAMPLE DR, STE 300
TX-SAMPLE PRAIRIE, 1000 N HWY 1, STE 200 & 300
IN-SAMPLETON, 100 VIRGINIA AVE
PR-PRUEBA, PLAZA PRUEBA, PRUEBA INDUSTRIAL PARK, STATE ROAD #1, SPACE 110
KY-TESTVILLE, 1000 SAMPLE CROSSING BLVD, STE 202, 204, 300, 302, 304 & 306
GA-TESTVILLE, 100 W SAMPLE ST NW
CO-SAMPLETON, 100 BROADWAY
CA-SAMPLE HILLS, 99999 SAMPLE BLVD
WA-TESTWOOD, 99999 1ST AVE CT SW
VA-TESTMOND, 1000 SAMPLE MILL RD,
PR-SAN PRUEBA, 100 PRUEBA RIVERA AVE, SUITES 1500 & 1600
CT-TESTFORD, 100 SAMPLE RD, 1ST FL
WI-Testesha, N10W99999 Sample Dr., Ste 300
LA-TESTVEY, 1000 SAMPLE BLVD, STE A18-A24 & B4-B17
AZ-TESTLER, 100 S 1ST ST, STE 70
TN-TESTBORO, 1000 MEDICAL CENTER PKWY, STE G
"""

TOWN_FIRST = """
Sample Pass, TX 00017
Sampleton, CA 00031
Sampleton, CA 00032
Sample City, CA 00033
Sample Valley, WA 00034
USA Example Store 0162 Testfield MN
Mcsample, GA 00035
Testville, DC 00036
Rio Sample, NJ 00037
"""

TOWN_ONLY = """
Sampleton, OR
Sampleton, WA
Sample Hills, MI
The Samples, TX
Testville, AK
Vermont, OH
Sample River, WY
"""

NUMBERED_FACILITIES = """
00041 - Sample County Dialysis
00042 - Sample Woods
00043 - Sample Dr Dialysis
00044 - Team Sample North CBO-Sample Way Business Office
00045 - Sampleton HCA Acute
00046 - SNF Dialysis At Sampleview Post Acute-Testville Grdn
00047 - TRC Med-Center Dialysis
00048 - Renal Center of Sampleton
00049 - Tennessee Remote
00050 - Colorado Remote
00051 - Georgia Remote
00052 - Sampleton PD
"""

BUILDINGS = """
Sample Pediatric Specialist Urology (1000 S Sample Rd, Suite 501)
Sample Community Hosp (2000 Sample Dr)
Sample North Colorado Medical Center - Testville Campus (2000 N Sample Ave)
Sample Cancer Center, at Testville (99999 N. Sample Blvd)
Sample Med Grp (99999 W Sample Blvd, Bldg 1)
Sample Health Clinic Testville Medical Pavilion Cardiology (1000 S Sample Rd Suite 310)
Sample Med Group Endocrinology Testville (1000 Sample Tree Dr, Unit B200)
Sample Hospice of Northern Colorado (2000 70th Ave Suite 100)
Sample Health Clinic Primary and Pediatrics (1000 E Sample Rd, Bldg 2, 1st Floor)
"""


@pytest.mark.parametrize(
    "text,town,state",
    [
        ("Vermont, VT", "Vermont", "VT"),
        ("Vermont, Vermont", "Vermont", "VT"),
        ("Hawaii, DC", "Hawaii", "DC"),
        ("Vermont, OH", "Vermont", "OH"),
        ("Hawaii, MO", "Hawaii", "MO"),
        ("Alaska, MD", "Alaska", "MD"),
        ("Vermont City, VT", "Vermont City", "VT"),
        ("North Carolina - Sample Point", "Sample Point", "NC"),
        ("NC-FOXTON, 1000 SAMPLE CREEK BLVD", "Foxton", "NC"),
        ("VT-VERMONT, ONE SAMPLE PLAZA, 35TH & 36TH FL", "Vermont", "VT"),
        ("1 Main St, Suite 5, Romeoton, NC", "Romeoton", "NC"),
        ("Romeoton, NC (Hybrid)", "Romeoton", "NC"),
        ("Hybrid - Romeoton, NC", "Romeoton", "NC"),
        ("Romeoton, NC - On-site", "Romeoton", "NC"),
        ("Romeoton, NC, Sample County", "Romeoton", "NC"),
    ],
)
async def test_town_state_order_and_work_mode(db_session, text, town, state):
    db_session.add(
        Town(name=town, search_name=town_search_name(town), state=state, latitude=1, longitude=2)
    )
    await db_session.flush()
    assert await find_positions(db_session, [text]) == {text: [(1, 2)]}


async def test_alternative_towns_keep_both_positions(db_session):
    for town, latitude in (("Romeoton", 1), ("Foxton", 3)):
        db_session.add(
            Town(
                name=town,
                search_name=town_search_name(town),
                state="NC",
                latitude=latitude,
                longitude=2,
            )
        )
    await db_session.flush()
    text = "Romeoton, NC or Foxton, NC"
    assert await find_positions(db_session, [text]) == {text: [(1, 2), (3, 2)]}


async def test_employer_towns_resolve_without_zip_data(db_session):
    expected = {}
    for text in STATE_FIRST.strip().splitlines():
        state, town = text.split(",", 1)[0].split("-", 1)
        expected[text] = (town, state)
    for text in TOWN_FIRST.strip().splitlines():
        if text.startswith("USA "):
            expected[text] = ("Testfield", "MN")
        else:
            town, region = text.split(", ")
            expected[text] = (town, region[:2])
    for text in TOWN_ONLY.strip().splitlines():
        town, state = text.split(", ")
        expected[f"{text}, United States"] = (town, state)
    stored = {}
    for town, state in expected.values():
        key = (town_search_name(town), state)
        if key not in stored:
            latitude = len(stored) / 10
            stored[key] = (latitude, -40)
            db_session.add(
                Town(name=town, search_name=key[0], state=state, latitude=latitude, longitude=-40)
            )
    await db_session.flush()
    result = await find_positions(db_session, expected)
    for text, (town, state) in expected.items():
        assert result[text] == [stored[(town_search_name(town), state)]], text


async def test_facilities_counts_and_foreign_locations_stay_unknown(db_session):
    texts = NUMBERED_FACILITIES.strip().splitlines() + BUILDINGS.strip().splitlines()
    texts.extend(
        [
            "PR4241 - Puerto Rico - Remote Workers",
            "Sampleton, ON A1A 1A1",
            "Testville, ON B2B 2B2",
            "CAN Home Office Testville ON",
            "OH, United States",
            "Torville, ON",
            "Limaton, United Kingdom",
        ]
    )
    for count in (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 15, 17, 19, 24, 31):
        texts.append(f"{count} Locations")
    codes = set()
    for text in texts:
        number = text.split()[0]
        if number.isdigit() and len(number) == 5 and number not in codes:
            codes.add(number)
            db_session.add(ZipCode(code=number, latitude=1, longitude=2))
    db_session.add(ZipCode(code="00430", latitude=3, longitude=4))
    await db_session.flush()
    result = await find_positions(db_session, texts)
    for text in texts:
        assert result[text] == [], text


async def test_five_digit_street_number_does_not_override_town(db_session):
    db_session.add(
        Town(name="Romeoton", search_name="romeoton", state="NC", latitude=1, longitude=2)
    )
    db_session.add(ZipCode(code="00430", latitude=3, longitude=4))
    await db_session.flush()
    text = "Romeoton, NC, 00430 NW 1ST ST"
    assert await find_positions(db_session, [text]) == {text: [(1, 2)]}
