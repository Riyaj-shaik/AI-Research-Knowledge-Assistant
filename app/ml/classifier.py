"""
classifier.py - PyTorch text classification model for document categorization.

Pipeline:
  1. Preprocess text and map words to ids
  2. Average the word embeddings, then classify with a small feed-forward network
  3. Train on a small built-in labeled dataset, holding out one example per category
  4. Save and load the weights (.pt) and vocabulary (tokenizer.json)
"""

import json
import os
import re
from typing import Dict, List, Optional, Tuple

import torch
from torch import nn

from app.core.config import settings
from app.core.logging import logger

PAD_ID = 0
EPOCHS = 30
BATCH_SIZE = 8


# ── Synthetic Training Data ───────────────────────────────────────────────────

TRAINING_DATA: List[Tuple[str, str]] = [
    # Artificial Intelligence
    ("artificial intelligence reasoning knowledge representation expert systems planning", "Artificial Intelligence"),
    ("AI agents autonomous decision making intelligent systems logic inference", "Artificial Intelligence"),
    ("search algorithms heuristics problem solving AI planning knowledge base", "Artificial Intelligence"),
    ("intelligent agents environment perception action reward AI systems", "Artificial Intelligence"),
    ("automated reasoning symbolic AI ontology semantic knowledge graph", "Artificial Intelligence"),
    ("AI ethics fairness bias transparency explainability responsible AI", "Artificial Intelligence"),

    # Machine Learning
    ("machine learning supervised learning classification regression training data", "Machine Learning"),
    ("gradient descent optimization loss function model training neural network", "Machine Learning"),
    ("decision tree random forest ensemble methods boosting bagging", "Machine Learning"),
    ("support vector machine kernel methods feature space classification", "Machine Learning"),
    ("overfitting regularization cross validation hyperparameter tuning", "Machine Learning"),
    ("unsupervised learning clustering dimensionality reduction PCA k-means", "Machine Learning"),
    ("reinforcement learning reward policy agent environment Q-learning", "Machine Learning"),

    # Computer Vision
    ("image recognition convolutional neural network object detection visual", "Computer Vision"),
    ("image segmentation feature extraction CNN deep learning visual recognition", "Computer Vision"),
    ("object detection YOLO bounding box image classification visual features", "Computer Vision"),
    ("face recognition biometric image processing pixel feature map pooling", "Computer Vision"),
    ("medical imaging X-ray MRI scan segmentation diagnostic computer vision", "Computer Vision"),
    ("optical flow tracking video analysis frame temporal visual motion", "Computer Vision"),

    # Natural Language Processing
    ("natural language processing text classification sentiment analysis NLP", "Natural Language Processing"),
    ("transformer attention mechanism BERT GPT language model tokenization", "Natural Language Processing"),
    ("named entity recognition part of speech tagging text parsing NLP", "Natural Language Processing"),
    ("machine translation word embeddings word2vec semantic similarity", "Natural Language Processing"),
    ("question answering reading comprehension text understanding language", "Natural Language Processing"),
    ("text generation language model fine-tuning prompt tokens vocabulary", "Natural Language Processing"),
    ("speech recognition acoustic model phoneme transcription language model", "Natural Language Processing"),

    # Robotics
    ("robotics motion planning kinematics sensors actuators autonomous", "Robotics"),
    ("robot manipulation grasping inverse kinematics control feedback", "Robotics"),
    ("autonomous navigation SLAM localization mapping path planning robot", "Robotics"),
    ("humanoid robot bipedal locomotion balance control dynamics", "Robotics"),
    ("drone UAV aerial navigation obstacle avoidance control system", "Robotics"),
    ("human robot interaction collaborative robot safety perception", "Robotics"),

    # Cyber Security
    ("cybersecurity intrusion detection malware encryption vulnerability", "Cyber Security"),
    ("network security firewall threat detection anomaly authentication", "Cyber Security"),
    ("cryptography public key encryption digital signature hash function", "Cyber Security"),
    ("penetration testing vulnerability assessment exploit security audit", "Cyber Security"),
    ("ransomware phishing social engineering attack defense security", "Cyber Security"),
    ("zero trust security identity access management authentication authorization", "Cyber Security"),

    # Cloud Computing
    ("cloud computing distributed systems scalability microservices AWS", "Cloud Computing"),
    ("kubernetes docker container orchestration deployment cloud native", "Cloud Computing"),
    ("serverless functions lambda cloud architecture scalability", "Cloud Computing"),
    ("cloud storage database replication consistency availability partition", "Cloud Computing"),
    ("DevOps CI CD pipeline infrastructure as code terraform automation", "Cloud Computing"),
    ("edge computing fog computing latency distributed cloud IoT", "Cloud Computing"),
]


class TextClassifier(nn.Module):
    """Mean of word embeddings → Dense(128) → Dense(64) → one score per category."""

    def __init__(self, vocab_size: int, num_classes: int):
        super().__init__()
        # padding_idx leaves padding out of the average, so short texts are not diluted.
        self.embedding = nn.EmbeddingBag(vocab_size, 64, mode="mean", padding_idx=PAD_ID)
        self.layers = nn.Sequential(
            nn.Linear(64, 128), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(128, 64), nn.ReLU(), nn.Dropout(0.2),
            nn.Linear(64, num_classes),
        )

    def forward(self, token_ids: torch.Tensor) -> torch.Tensor:
        # Raw scores: CrossEntropyLoss applies softmax itself during training.
        return self.layers(self.embedding(token_ids))


def split_by_category(data: List[Tuple[str, str]]) -> Tuple[List[Tuple[str, str]], List[Tuple[str, str]]]:
    """Hold out the last example of every category, so each one is both trained and validated."""
    last = {label: i for i, (_, label) in enumerate(data)}
    held_out = set(last.values())
    train = [row for i, row in enumerate(data) if i not in held_out]
    val = [row for i, row in enumerate(data) if i in held_out]
    return train, val


class DocumentClassifier:

    def __init__(self):
        self.model: Optional[TextClassifier] = None
        self.categories = settings.CATEGORIES
        self.word_index: Dict[str, int] = {}
        self._load()

    # ── Preprocessing ─────────────────────────────────────────────────────────

    def preprocess_text(self, text: str) -> str:
        text = re.sub(r"[^a-z0-9\s]", " ", text.lower())
        return re.sub(r"\s+", " ", text).strip()

    def build_vocabulary(self, texts: List[str]) -> Dict[str, int]:
        word_counts: Dict[str, int] = {}
        for text in texts:
            for word in text.split():
                word_counts[word] = word_counts.get(word, 0) + 1
        most_common = sorted(word_counts, key=word_counts.get, reverse=True)
        words = most_common[:settings.MAX_VOCAB_SIZE - 1]
        return {"<PAD>": PAD_ID, **{word: i for i, word in enumerate(words, start=1)}}

    def encode(self, texts: List[str], word_index: Dict[str, int]) -> torch.Tensor:
        """Texts → padded tensor of word ids. Words outside the vocabulary are skipped."""
        rows = [
            [word_index[w] for w in self.preprocess_text(text).split() if w in word_index]
            [:settings.MAX_SEQUENCE_LENGTH]
            for text in texts
        ]
        width = max(1, max(len(row) for row in rows))
        return torch.tensor([row + [PAD_ID] * (width - len(row)) for row in rows], dtype=torch.long)

    # ── Training ──────────────────────────────────────────────────────────────

    def train(self) -> Dict[str, float]:
        logger.info("Starting PyTorch classifier training...")
        torch.manual_seed(42)

        train_rows, val_rows = split_by_category(TRAINING_DATA)
        # The vocabulary comes from training rows only, so validation stays unseen.
        word_index = self.build_vocabulary([self.preprocess_text(t) for t, _ in train_rows])
        X_train = self.encode([t for t, _ in train_rows], word_index)
        X_val = self.encode([t for t, _ in val_rows], word_index)
        y_train = torch.tensor([self.categories.index(label) for _, label in train_rows])
        y_val = torch.tensor([self.categories.index(label) for _, label in val_rows])

        model = TextClassifier(len(word_index), len(self.categories))
        optimizer = torch.optim.Adam(model.parameters(), lr=0.005)
        loss_fn = nn.CrossEntropyLoss()

        model.train()
        for _ in range(EPOCHS):
            for batch in torch.randperm(len(X_train)).split(BATCH_SIZE):
                optimizer.zero_grad()
                loss = loss_fn(model(X_train[batch]), y_train[batch])
                loss.backward()
                optimizer.step()

        model.eval()
        with torch.inference_mode():
            train_acc = (model(X_train).argmax(dim=1) == y_train).float().mean().item()
            val_acc = (model(X_val).argmax(dim=1) == y_val).float().mean().item()
        logger.info(f"Training complete — Accuracy: {train_acc:.3f} | Val Accuracy: {val_acc:.3f}")

        # Swap in the finished model only now, so requests never see a half-trained one.
        self.word_index, self.model = word_index, model
        self._save()
        return {"train_accuracy": train_acc, "val_accuracy": val_acc}

    # ── Persistence ───────────────────────────────────────────────────────────

    def _save(self):
        os.makedirs(os.path.dirname(settings.ML_MODEL_FILE), exist_ok=True)
        torch.save(self.model.state_dict(), settings.ML_MODEL_FILE)
        with open(settings.TOKENIZER_FILE, "w", encoding="utf-8") as f:
            json.dump(self.word_index, f)
        logger.info(f"Model saved to {settings.ML_MODEL_FILE}")

    def _load(self):
        if not (os.path.exists(settings.ML_MODEL_FILE) and os.path.exists(settings.TOKENIZER_FILE)):
            return
        try:
            with open(settings.TOKENIZER_FILE, "r", encoding="utf-8") as f:
                word_index = json.load(f)
            model = TextClassifier(len(word_index), len(self.categories))
            # weights_only stops a tampered file from running code when it is loaded.
            model.load_state_dict(torch.load(settings.ML_MODEL_FILE, weights_only=True))
            model.eval()
            self.word_index, self.model = word_index, model
            logger.info("Classifier model loaded from disk.")
        except Exception as e:
            logger.warning(f"Could not load classifier model: {e}")

    def is_trained(self) -> bool:
        return self.model is not None

    # ── Prediction ────────────────────────────────────────────────────────────

    def predict(self, text: str) -> Dict:
        if not self.is_trained():
            raise RuntimeError("Model not trained yet. Call /ml/train first.")

        with torch.inference_mode():
            scores = self.model(self.encode([text[:3000]], self.word_index))[0]
            probs = torch.softmax(scores, dim=0).tolist()

        best = max(range(len(probs)), key=probs.__getitem__)
        category = self.categories[best]
        logger.info(f"Classification: {category} ({probs[best]:.3f})")
        return {
            "category": category,
            "confidence": round(probs[best], 4),
            "all_scores": {cat: round(p, 4) for cat, p in zip(self.categories, probs)},
        }


# Singleton
document_classifier = DocumentClassifier()
