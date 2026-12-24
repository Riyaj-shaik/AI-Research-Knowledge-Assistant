"""Tests for the PyTorch document classifier. Training takes about a second."""

import pytest

from app.ml import classifier as module


@pytest.fixture
def paths(monkeypatch, tmp_path):
    monkeypatch.setattr(module.settings, "ML_MODEL_FILE", str(tmp_path / "classifier.pt"))
    monkeypatch.setattr(module.settings, "TOKENIZER_FILE", str(tmp_path / "tokenizer.json"))


def test_split_covers_every_category():
    train, val = module.split_by_category(module.TRAINING_DATA)
    categories = set(module.settings.CATEGORIES)
    assert {label for _, label in train} == categories
    assert sorted(label for _, label in val) == sorted(categories)
    assert not set(train) & set(val)


def test_learns_every_category_and_reloads_the_same_model(paths):
    trained = module.DocumentClassifier()
    assert not trained.is_trained()
    trained.train()

    train_rows, _ = module.split_by_category(module.TRAINING_DATA)
    predicted = {trained.predict(text)["category"] for text, _ in train_rows}
    assert predicted == set(module.settings.CATEGORIES)

    text = "kubernetes and docker deployment on cloud infrastructure"
    result = trained.predict(text)
    assert result["category"] == "Cloud Computing"
    assert sum(result["all_scores"].values()) == pytest.approx(1, abs=0.001)
    assert module.DocumentClassifier().predict(text) == result


def test_handles_text_with_no_known_words(paths):
    classifier = module.DocumentClassifier()
    classifier.train()
    assert classifier.predict("zzz ???")["category"] in module.settings.CATEGORIES
