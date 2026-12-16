"""Import, edit and sample a single Workbench combination catalog."""

from io import BytesIO
from itertools import product
from zipfile import ZipFile

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.api.series_catalog import Selection, select_entries, validated_entries
from app.db import database
from app.db.series_catalog import SeriesEntry, SeriesEntryRevision, SeriesImport


BASE = "/api/series/catalog"
IMPORT = BASE + "/import"
ENTRIES = BASE + "/entries"


def _workbook():
    data = BytesIO()
    with ZipFile(data, "w") as book:
        book.writestr("xl/workbook.xml", """
          <workbook xmlns:r="urn:r"><sheets><sheet name="simulator" r:id="s1"/>
          <sheet name="全部組合" r:id="s9"/></sheets></workbook>""")
        book.writestr("xl/_rels/workbook.xml.rels", """
          <Relationships><Relationship Id="s9" Target="worksheets/sheet9.xml"/></Relationships>""")
        book.writestr("xl/sharedStrings.xml", """
          <sst><si><t>prompt</t></si><si><t>walk</t></si><si><t>coat</t></si></sst>""")
        book.writestr("xl/worksheets/sheet9.xml", """
          <worksheet><sheetData>
          <row r="1"><c r="E1" t="s"><v>0</v></c></row>
          <row r="2"><c r="A2" t="s"><v>1</v></c><c r="B2" t="str"><v>full</v></c>
            <c r="C2" t="s"><v>2</v></c><c r="D2" t="inlineStr"><is><t>layer</t></is></c>
            <c r="E2" t="str"><f>anything()</f><v>walk,  coat</v></c></row>
          <row r="3"><c r="E3" t="str"><f>anything()</f></c></row>
          <row r="4"><c r="E4" t="str"><v>walk,  coat</v></c></row>
          </sheetData></worksheet>""")
    return data.getvalue()


def test_import_is_private_cancelable_and_only_one_activation_can_win(client):
    assert client.post(IMPORT, content=b"broken").status_code == 422
    stage = client.post(IMPORT, content=_workbook()).json()
    assert stage["accepted"] == 2 and stage["rows"] == 3
    assert stage["issues"]["missing_result"] == [3]
    assert stage["issues"]["duplicate_prompt"] == [4]
    assert stage["issues"]["missing_label"] == [3, 4]
    assert not client.get(BASE).json()["initialized"]
    assert client.delete(f"{IMPORT}/{stage['id']}").status_code == 204
    assert client.post(f"{IMPORT}/{stage['id']}/activate").status_code == 404
    first, other = [client.post(IMPORT, content=_workbook()).json()["id"] for _ in range(2)]
    for _ in range(2):
        assert client.post(f"{IMPORT}/{first}/activate").json()["initialized"]
    assert client.post(f"{IMPORT}/{other}/activate").status_code == 409
    assert client.delete(f"{IMPORT}/{first}").status_code == 409
    rows = client.get(ENTRIES).json()["items"]
    assert [row["source_row"] for row in rows] == [2, 4]
    assert rows[0]["e"] == "walk,  coat"
    for row in rows:
        assert client.delete(f"{ENTRIES}/{row['id']}?revision=1").json()["deleted"]
    assert client.get(BASE).json()["total"] == 0
    assert client.post(IMPORT, content=_workbook()).status_code == 409


@pytest.fixture
def catalog():
    with database.SessionLocal() as db:
        db.add(SeriesImport(id="book", active=True, sheet="全部組合", sha256="0" * 64, accepted=9))
        db.flush()
        for n, (a, c) in enumerate(product("abc", "xyz"), start=2):
            db.add(SeriesEntry(import_id="book", source_row=n, a=a, b="B", c=c, d="D", e=a+c))
        db.commit()
        yield db


def test_local_edit_and_restore_require_the_current_revision_and_preserve_text(client, catalog):
    values = dict(a="move", b="B", c="coat", d="D", e="  a%_,  coat, ")
    created = client.post(ENTRIES, json=values).json()
    assert created["source_row"] is None
    path = f"{ENTRIES}/{created['id']}"
    edit = dict(values, revision=1, a="jump")
    assert client.put(path, json=edit).json()["e"] == values["e"]
    assert client.put(path, json=edit).status_code == 409
    assert client.delete(path + "?revision=2").json()["deleted"]
    assert client.get(ENTRIES, params={"a": "jump"}).json()["total"] == 0
    assert client.post(path + "/restore?revision=2").status_code == 409
    assert client.post(path + "/restore?revision=3").json()["revision"] == 4
    found = client.get(ENTRIES, params={"a": "jump", "q": "%_", "limit": 1}).json()
    assert found["total"] == 1 and found["items"][0]["e"] == values["e"]
    assert list(catalog.scalars(select(SeriesEntryRevision.revision).order_by(SeriesEntryRevision.revision))) == [1, 2, 3]


@pytest.mark.parametrize("a,c", list(product(("fixed", "vary", "open"), repeat=2)))
def test_modes_sample_existing_rows_and_preserve_locked_positions(catalog, a, c):
    catalog.add(SeriesEntry(import_id="book", a="a", b="other", c="x", d="D", e="another"))
    catalog.commit()
    count = 2 if a == c == "fixed" else 3
    spec = Selection(count=count, action_mode=a, outfit_mode=c, locked={1: 1})
    result = select_entries(catalog, spec)
    assert not result["issues"]
    rows = result["items"]
    assert rows[1]["id"] == 1
    assert validated_entries(catalog, spec, [row["id"] for row in rows]) == rows
    for key, mode in (("a", a), ("c", c)):
        if mode != "open":
            assert len({row[key] for row in rows}) == (count if mode == "vary" else 1)
    if (a, c) == ("vary", "fixed"):
        assert all(row["b"] == "B" for row in rows)


@pytest.mark.parametrize("options", [{}, {"pairing": "distinct"}])
def test_short_preview_never_repeats_a_varying_label_or_substitutes_filtered_rows(catalog, options):
    spec = Selection(action_mode="vary", outfit_mode="vary", outfits=["x", "z"], **options)
    result = select_entries(catalog, spec)
    assert result["matching"] == 6 and len(result["items"]) == 2 and result["issues"]
    assert select_entries(catalog, Selection(b="unavailable"))["matching"] == 0
    with pytest.raises(HTTPException):
        validated_entries(catalog, spec, [1, 4, 9])


def test_cross_draw_covers_seven_by_six_pairs_or_a_requested_subset(client, catalog):
    actions = [f"pose {n}" for n in range(7)]
    outfits = [f"coat {n}" for n in range(6)]
    catalog.add_all(
        SeriesEntry(import_id="book", a=a, b=b, c=c, d="layer", e=f"{a}, {b}, {c}")
        for a, b, c in product(actions, ["red", "blue"], outfits)
    )
    catalog.commit()
    filters = dict(action_mode="vary", outfit_mode="vary", pairing="cross", actions=actions, outfits=outfits)
    assert client.post(BASE + "/pairs", json=filters).json() == {"possible": 42, "available": 42}
    full = select_entries(catalog, Selection(count=42, **filters))
    rows = full["items"]
    assert not full["issues"] and full["matching"] == len(rows) == 42
    assert {(r["a"], r["c"]) for r in rows} == set(product(actions, outfits))
    assert all(r["e"] == f"{r['a']}, {r['b']}, {r['c']}" for r in rows)

    subset = Selection(count=20, locked={12: rows[0]["id"]}, **filters)
    preview = select_entries(catalog, subset)
    chosen = preview["items"]
    assert not preview["issues"] and preview["matching"] == 42
    assert chosen[12] == rows[0] and len({(r["a"], r["c"]) for r in chosen}) == 20
    assert validated_entries(catalog, subset, [r["id"] for r in chosen]) == chosen


def test_cross_availability_excludes_missing_deleted_and_filtered_pairs(client, catalog):
    catalog.get(SeriesEntry, 1).deleted = True
    catalog.get(SeriesEntry, 2).b = "other"
    catalog.get(SeriesEntry, 4).d = "other"
    catalog.commit()
    filters = dict(count=4, action_mode="vary", outfit_mode="vary", pairing="cross",
                   actions=["a", "b"], outfits=["x", "y"], b="B", d="D")
    assert client.post(BASE + "/pairs", json=filters).json() == {"possible": 4, "available": 1}
    result = select_entries(catalog, Selection(**filters))
    assert result["matching"] == 1 and result["issues"]
    assert [row["e"] for row in result["items"]] == ["by"]


def test_cross_locks_and_admission_reject_two_different_entries_for_the_same_pair(catalog):
    alternate = SeriesEntry(import_id="book", a="a", b="other", c="x", d="D", e="second ax")
    catalog.add(alternate)
    catalog.commit()
    filters = dict(count=2, action_mode="vary", outfit_mode="vary", pairing="cross")
    locked = Selection(locked={0: 1, 1: alternate.id}, **filters)
    assert select_entries(catalog, locked)["issues"]
    with pytest.raises(HTTPException):
        validated_entries(catalog, Selection(**filters), [1, alternate.id])


def test_open_draw_counts_rows_but_uses_each_literal_prompt_only_once(catalog):
    catalog.get(SeriesEntry, 2).e = "ax"
    catalog.commit()
    spec = Selection(action_mode="open", outfit_mode="open", actions=["a"], locked={0: 1})
    result = select_entries(catalog, spec)
    assert result["matching"] == 3 and result["issues"]
    assert [row["e"] for row in result["items"]] == ["ax", "az"]
    with pytest.raises(HTTPException):
        validated_entries(catalog, spec, [1, 2, 3])


def test_only_manual_choices_include_missing_labels_and_reject_deleted_source_rows(catalog):
    entry = catalog.get(SeriesEntry, 3)
    entry.a = ""
    catalog.commit()
    assert select_entries(catalog, Selection())["matching"] == 8
    manual = Selection(count=2, entry_ids=[3, 1])
    assert [item["id"] for item in select_entries(catalog, manual)["items"]] == [3, 1]
    entry.deleted = True
    catalog.commit()
    result = select_entries(catalog, Selection(row_start=2, row_end=4))
    assert [row["source_row"] for row in result["items"]] == [2, 3]
    assert "4" in result["issues"][0]
    with pytest.raises(HTTPException):
        validated_entries(catalog, manual, [3, 1])
