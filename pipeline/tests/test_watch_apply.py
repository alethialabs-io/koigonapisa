# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0

import yaml

from murtvi.watch import apply_hits

RECIPES = """\
recipes:
  aa:
    # comment kept
    base: {idMat: 1, idObj: 1, parliament: null}
    amendments:
      # бр. 1/2020
      - {idMat: 2, idObj: 2, parliament: null, short: ЗИД,
         act: "Закон за изменение"}

    complete: >-
      Evidence.
  bb:
    base: {idMat: 10, idObj: 10, parliament: null}
    amendments:
      - {idMat: 11, idObj: 11, parliament: null}
"""


def _report(slug: str, id_mat: int | None, title: str = "Закон за „X“") -> list[dict[str, object]]:
    hit = {
        "slug": slug,
        "id_obj": 99,
        "id_mat": id_mat,
        "issuer": "НС",
        "title": title,
        "how": "title",
    }
    return [{"id_obj": 99, "pub_date": "2026-12-12", "materials": 5, "hits": [hit], "unread": []}]


def test_hit_is_appended_to_its_act_and_the_yaml_still_reads() -> None:
    text, changed = apply_hits(RECIPES, _report("aa", 50), today="2026-12-12")
    assert changed == ["aa"]
    d = yaml.safe_load(text)["recipes"]
    assert [a["idMat"] for a in d["aa"]["amendments"]] == [2, 50]
    assert d["aa"]["amendments"][-1]["act"] == "Закон за „X“"
    zid = "Закон за изменение и допълнение на Семейния кодекс"
    text2, _ = apply_hits(RECIPES, _report("aa", 51, zid), today="2026-12-12")
    assert yaml.safe_load(text2)["recipes"]["aa"]["amendments"][-1]["short"] == "ЗИД на СК"
    assert d["aa"]["complete"] == "Evidence."
    assert [a["idMat"] for a in d["bb"]["amendments"]] == [11]
    assert "# comment kept" in text and "added by the ДВ watcher on 2026-12-12" in text


def test_last_act_in_the_file_and_quotes_in_titles() -> None:
    text, changed = apply_hits(RECIPES, _report("bb", 60, 'Закон "с кавички"'), today="2026-12-12")
    d = yaml.safe_load(text)["recipes"]
    assert changed == ["bb"]
    assert d["bb"]["amendments"][-1] == {
        "idMat": 60,
        "idObj": 99,
        "parliament": None,
        "short": "ЗК",
        "act": 'Закон "с кавички"',
    }


def test_known_materials_unknown_acts_and_missing_idmat_are_skipped() -> None:
    for rep in (_report("aa", 2), _report("zz", 70), _report("aa", None)):
        text, changed = apply_hits(RECIPES, rep, today="2026-12-12")
        assert changed == [] and text == RECIPES


def test_a_law_already_in_another_acts_recipe_is_still_added() -> None:
    """One law amends several acts (a ЗИД на СК also amends ГПК): bb lists 11, aa does not."""
    text, changed = apply_hits(RECIPES, _report("aa", 11), today="2026-12-12")
    d = yaml.safe_load(text)["recipes"]
    assert changed == ["aa"]
    assert [a["idMat"] for a in d["aa"]["amendments"]] == [2, 11]
