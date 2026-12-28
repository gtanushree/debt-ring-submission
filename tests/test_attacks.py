"""The four attacks from the README, run the same way a judge runs them."""

import pytest

import attacks
import settle

pytestmark = pytest.mark.trust


@pytest.mark.parametrize("name, gets_through", [("impersonation", False), ("fake-reviews", False), ("bad-work", False), ("bribed-friend", True)])
def test_each_attack_ends_as_the_readme_says(name, gets_through):
    report = attacks.run(name)
    assert report["got_through"] == gets_through and not report["debts_changed"]


def test_the_liar_loses_everything_and_the_one_with_fake_friends_gains_nothing():
    liar, faker = [attacks.run(name)["trust"][0] for name in ("bad-work", "fake-reviews")]
    assert (liar["before"], liar["after"]) == (44_000, 0)
    assert (faker["before"], faker["after"]) == (2_000, 2_000)


def test_the_attack_follows_when_we_change_how_many_shops_fit_in_a_ring(tmp_path, monkeypatch):
    for file in (attacks, settle):
        monkeypatch.setattr(file, "MOST_SHOPS_IN_A_RING", 3)
    town = attacks.open_town(tmp_path)
    _, tried = attacks.fake_reviews(town, how_many=10)
    town.close()
    assert tried[0][0] == "Finished 5 deals of ₹90,000 with shops it made up"
