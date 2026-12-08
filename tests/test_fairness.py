"""Fairness checks on made-up resumes. They run on every push, so a regression fails the build."""
import pytest

from jetty_match import cli
from jetty_match.engine import Engine
from jetty_match.evaluate import DATA, EVAL_AS_OF
from jetty_match.fairness import NAMES, swap_tests
from jetty_match.ingest import guess_name, read_folder
from jetty_match.parse import RuleParser
from jetty_match.store import Store, rate_range

JOBS = [t for _, t in read_folder(DATA / "jobs")]
# An email and a profile address hold the name too.
PEOPLE = [(s, n, f"{t}\n") for s, n, t in ((s, guess_name(t, s), t.replace("\n", f"\n{guess_name(t, s).lower().replace(' ', '.')}@example.com "
          f"linkedin.com/in/{guess_name(t, s).lower().replace(' ', '-')}\n", 1)) for s, t in read_folder(DATA / "resumes"))]


def test_scores_do_not_change_with_name_or_graduation_year():
    for test, r in swap_tests(RuleParser(EVAL_AS_OF), JOBS, PEOPLE).items():
        assert r["compared"] == 60 and r["changed"] == 0, (test, r)


def test_planted_unfairness_is_caught():
    class Unfair(RuleParser):
        def parse(self, text, kind="resume"):
            p = super().parse(text, kind)
            if "Wei Chen" in text or "1985" in text:
                p.skill_evidence = {}
            return p
    found = swap_tests(Unfair(EVAL_AS_OF), JOBS, PEOPLE)
    assert found["name"]["changed"] > 10 and found["graduation_year"]["changed"] > 10
    assert found["name"]["its_scores"]["Wei Chen"] < found["name"]["its_scores"]["Emily Walsh"]


@pytest.mark.parametrize("name", [*NAMES, "Jean de la Cruz", "José Álvarez", "Ana Ruiz, PhD", "محمد علي", "प्रिया शर्मा"])
def test_names_of_any_alphabet_are_recognized(name):
    assert guess_name(f"\n{name}\nBackend Engineer", "file") == name


def test_a_sentence_is_not_a_name():
    for line in ("Experienced software engineer in Python", "555 123 4567", "ana@example.com", "We are hiring a backend engineer"):
        assert guess_name(line, "file") == "file"


def test_people_saved_under_their_file_name_get_their_name_back():
    assert Engine(parser=RuleParser()).add_candidate("José Álvarez\nEngineer", name="cv_12", cid="cv_12").name == "José Álvarez"


def test_rate_ranges_match_known_values():
    # Wilson 95% intervals: 5 of 10 and 0 of 10
    assert rate_range(5, 10) == {"selection_rate": 0.5, "rate_low": 0.237, "rate_high": 0.763, "small_group": True}
    assert rate_range(0, 10)["rate_high"] == 0.278
    assert rate_range(30, 60)["small_group"] is False and rate_range(0, 0)["rate_low"] is None


def test_fairness_check_command(capsys):
    cli.main(["fairness-check", "--jobs", str(DATA / "jobs"), "--resumes", str(DATA / "resumes")])
    assert '"changed": 0' in capsys.readouterr().out


@pytest.fixture
def ranked(tmp_path):
    """40 people. The top 10 are all from school A; gender is even overall, but no woman over 40 is in the top."""
    s = Store(str(tmp_path / "s.db"))
    rows = ["application_id,school,gender,age,shirt"]
    for i in range(40):
        top = i < 10
        s.save_score({"job_id": "j", "application_id": f"p{i}", "score": 100 - i, "passed_filters": True, "why": ""})
        gender = "w" if i % 2 else "m"
        age = "over40" if (i % 4 == 0 if top else i % 4 in (1, 2)) else "under40"
        rows.append(f"p{i},{'A' if top or i > 35 else 'B'},{gender},{age},{'red' if i % 2 else 'blue'}")
    s.load_groups("\n".join(rows), "Pat")
    return s


def test_planted_proxy_is_found_first(ranked):
    report = ranked.proxy_report("j")["attributes"]
    assert report[0]["attribute"] == "school" and report[0]["lowest_group"] == "B" and report[0]["flag"]
    assert next(a for a in report if a["attribute"] == "shirt")["flag"] is False


def test_combined_groups_show_what_single_groups_hide(ranked):
    assert not any(g["flag"] for g in ranked.ranking_bias_report("gender", "j")["groups"])
    combined = {g["group"]: g for g in ranked.ranking_bias_report("gender,age", "j")["groups"]}
    assert sum(g["ranked"] for g in combined.values()) == 40
    assert combined["w + over40"]["in_top"] == 0 and combined["w + over40"]["flag"]


def test_person_missing_one_column_is_not_provided(ranked):
    ranked.load_groups("application_id,team\np1,north\n", "Pat")
    groups = {g["group"]: g["ranked"] for g in ranked.ranking_bias_report("gender,team", "j")["groups"]}
    assert groups == {"w + north": 1, "not provided": 39}


def test_unreadable_resume_is_flagged_for_a_person():
    e = Engine(parser=RuleParser(EVAL_AS_OF))
    e.add_candidate("Sam Sample\nI like gardening and long walks.", cid="bad")
    e.add_candidate(PEOPLE[0][2], cid="good")
    flags = {r.candidate_id: r.flags for r in e.rank(e.make_job(JOBS[0]), include_filtered=True)}
    assert flags["bad"][0].startswith("Read this one yourself") and flags["good"] == []
