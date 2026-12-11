"""
Known-answer tests for the drill CSV loader (pfe.data.csv_loader, dossier D4 input contract).
All files are SYNTHETIC and written to a temporary folder.
"""

import pandas as pd
import pytest

from pfe.data import csv_loader as cl


def write(tmp_path, text, name="f.csv", encoding="utf-8"):
    p = tmp_path / name
    p.write_bytes(text.encode(encoding))
    return p


def test_monthly_returns_known_answer(tmp_path):
    p = write(tmp_path, "date,close\n2024-01-31,100\n2024-02-29,110\n2024-03-31,99\n")
    got = cl.monthly_returns(cl.load_price_csv(p, strict=True).levels)["close"]
    assert list(got.index.astype(str)) == ["2024-02", "2024-03"]
    assert got.iloc[0] == pytest.approx(0.10, abs=1e-12)        # 110 / 100 − 1
    assert got.iloc[1] == pytest.approx(-0.10, abs=1e-12)       # 99 / 110 − 1


def test_semicolon_and_decimal_comma_give_the_same_returns(tmp_path):
    a = write(tmp_path, "date,close\n2024-01-31,100.5\n2024-02-29,110.55\n2024-03-31,99.495\n", "a.csv")
    b = write(tmp_path, "Дата;Цена\n31.01.2024;100,5\n29.02.2024;110,55\n31.03.2024;99,495\n", "b.csv")
    ra = cl.monthly_returns(cl.load_price_csv(a, strict=True).levels).iloc[:, 0]
    rb = cl.monthly_returns(cl.load_price_csv(b, strict=True).levels).iloc[:, 0]
    assert ra.to_numpy() == pytest.approx(rb.to_numpy(), abs=1e-12)


def test_cp1251_file_is_read(tmp_path):
    p = write(tmp_path, "Дата;Цена\n31.01.2024;100\n29.02.2024;101\n", encoding="cp1251")
    got = cl.load_price_csv(p)
    assert got.levels.iloc[:, 0].tolist() == [100.0, 101.0]
    assert any("1251" in x["message"] for x in got.problems)


@pytest.mark.parametrize("text,sep,expected", [
    ("1,234", ",", 1234.0), ("1,234.5", ",", 1234.5), ("1.234,5", ";", 1234.5), ("99,5", ",", 99.5),
    ("1 234,56", ";", 1234.56), ("1234,56", ";", 1234.56), ("n/a", ",", None), ("-", ",", None)])
def test_parse_number(text, sep, expected):
    assert cl.parse_number(text, sep) == expected


def test_duplicate_date_with_another_value_stops_strict_mode_with_the_line(tmp_path):
    p = write(tmp_path, "date,close\n2024-01-31,100\n2024-02-29,110\n2024-02-29,111\n2024-03-31,99\n")
    with pytest.raises(ValueError, match="line 4"):
        cl.load_price_csv(p, strict=True)
    got = cl.load_price_csv(p)                                    # not strict: logged, the later line kept
    assert got.levels.loc[pd.Period("2024-02", "M")].iloc[0] == 111.0
    assert [x["line"] for x in got.errors] == [4]


def test_identical_duplicate_is_only_a_warning(tmp_path):
    p = write(tmp_path, "date,close\n2024-01-31,100\n2024-02-29,110\n2024-02-29,110\n")
    got = cl.load_price_csv(p, strict=True)
    assert not got.errors and any(x["severity"] == "warning" for x in got.problems)


def test_non_positive_price_is_an_error(tmp_path):
    p = write(tmp_path, "date,close\n2024-01-31,100\n2024-02-29,-1\n2024-03-31,99\n")
    with pytest.raises(ValueError, match="line 3"):
        cl.load_price_csv(p, strict=True)


def test_quarterly_data_are_refused(tmp_path):
    rows = "\n".join(f"{d},{100 + i}" for i, d in enumerate(["2023-03-31", "2023-06-30", "2023-09-30",
                                                              "2023-12-31", "2024-03-31", "2024-06-30"]))
    p = write(tmp_path, "date,close\n" + rows + "\n")
    got = cl.load_price_csv(p)
    assert got.levels.empty and got.meta["frequency"] == "quarterly" and got.errors


def test_daily_data_use_the_last_observation_of_each_month(tmp_path):
    days = pd.bdate_range("2024-01-01", "2024-03-31")
    body = "\n".join(f"{d:%Y-%m-%d},{100 + i}" for i, d in enumerate(days))
    p = write(tmp_path, "date,close\n" + body + "\n")
    lv = cl.load_price_csv(p, strict=True).levels["close"]
    last = {m: 100 + max(i for i, d in enumerate(days) if d.to_period("M") == m) for m in lv.index}
    assert lv.to_dict() == {m: float(v) for m, v in last.items()}


def test_a_gap_gives_no_two_month_return(tmp_path):
    p = write(tmp_path, "date,close\n2024-01-31,100\n2024-02-29,110\n2024-04-30,121\n2024-05-31,121\n")
    r = cl.monthly_returns(cl.load_price_csv(p).levels)["close"]
    assert pd.isna(r.loc[pd.Period("2024-03", "M")]) and pd.isna(r.loc[pd.Period("2024-04", "M")])
    assert r.loc[pd.Period("2024-05", "M")] == pytest.approx(0.0)


def test_unsorted_rows_are_sorted_and_comments_skipped(tmp_path):
    p = write(tmp_path, "# SYNTHETIC\ndate,close\n2024-03-31,99\n2024-01-31,100\n2024-02-29,110\n")
    got = cl.load_price_csv(p, strict=True)
    assert got.levels["close"].tolist() == [100.0, 110.0, 99.0]


def test_first_is_previous_month_end_shifts_by_one_month(tmp_path):
    p = write(tmp_path, "date,uv\n2024-02-01,100\n2024-03-01,110\n")
    a = cl.load_price_csv(p, first_is_previous_month_end=True, strict=True).levels
    assert list(a.index.astype(str)) == ["2024-01", "2024-02"]
