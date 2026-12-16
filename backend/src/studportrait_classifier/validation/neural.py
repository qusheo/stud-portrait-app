"""Локальные снимки трансформеров. Кеши находятся вне каталога исходных данных."""
from itertools import combinations
import numpy as np

from .corpus import CODES, DATA, GROUPS, SEED, digest, fragments, read

TINY = "rubert-tiny2"
E5 = "multilingual-e5-small"
NLI = "mdeberta"
REVISIONS = {
    TINY: "e8ed3b0c8bbf4fb6984c3de043bf7d2f4e5969ae",
    E5: "614241f622f53c4eeff9890bdc4f31cfecc418b3",
    NLI: "8adb042d524ecd5c26d3e3ba0e3fbcf7e2d0864c",
}
PAIRS_PER_CLASS = 128
PAIR_BATCH = 8
PAIR_TOKENS = 128
LEARNING_RATE = 2e-5
VERIFY_COUNT = 3
PROFILES = read(DATA / "profiles.json")


def local_path(models, model):
    return (models if model == NLI else models / "encoders") / model / REVISIONS[model]


def load(models, model):
    import torch
    from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer

    torch.set_num_threads(4)
    torch.manual_seed(SEED)
    path = local_path(models, model)
    cls = AutoModelForSequenceClassification if model == NLI else AutoModel
    return (AutoTokenizer.from_pretrained(path, local_files_only=True),
            cls.from_pretrained(path, local_files_only=True).eval())


def embed_batch(encoder, tokens, tiny):
    from torch.nn.functional import normalize

    hidden = encoder(**tokens).last_hidden_state
    mask = tokens.attention_mask.unsqueeze(-1)
    output = hidden[:, 0] if tiny else (hidden * mask).sum(1) / mask.sum(1)
    return normalize(output, dim=1)


def embeddings(texts, tokenizer, encoder, tiny=True, limit=512):
    import torch

    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    vectors = []
    with torch.inference_mode():
        for start in range(0, len(texts), 24):
            batch = [texts[i] for i in order[start:start + 24]]
            if not tiny:
                batch = ["query: " + s for s in batch]
            tokens = tokenizer(batch, padding=True, truncation=True, max_length=limit, return_tensors="pt")
            vectors.append(embed_batch(encoder, tokens, tiny).numpy())
    return np.vstack(vectors)[np.argsort(order)]


def cached_vectors(texts, models, model, directory):
    texts = sorted(set(texts))
    keys = [digest(s) for s in texts]
    output = directory / (model + ".npz")
    known = {}
    for path in (models / "encoders" / output.name, output):
        if path.exists():
            with np.load(path) as old:
                if old["revision"].item() == REVISIONS[model]:
                    known.update(zip(old["keys"], old["vectors"], strict=True))
    missing = [s for s, key in zip(texts, keys, strict=True) if key not in known]
    if missing:
        vec = embeddings(missing, *load(models, model), tiny=model == TINY)
        known.update((digest(s), v) for s, v in zip(missing, vec, strict=True))
    vectors = np.stack([known[k] for k in keys])
    if missing or not output.exists():
        np.savez(output, keys=keys, revision=REVISIONS[model], vectors=vectors)
    return dict(zip(texts, vectors, strict=True))


def contrastive_pairs(train, gold):
    """Сходные пары по Жаккару меток и непересекающиеся пары только внутри обучения."""
    rng = np.random.default_rng(SEED)
    groups = {0: [], 1: []}
    for i, j in combinations(map(int, train), 2):
        common = np.count_nonzero(gold[i] & gold[j])
        if not common:
            groups[0].append((i, j, 0))
        elif common >= .4 * np.count_nonzero(gold[i] | gold[j]):
            groups[1].append((i, j, 1))
    pairs = []
    for options in groups.values():
        size = min(PAIRS_PER_CLASS, len(options))
        pairs.extend(options[i] for i in rng.choice(len(options), size, replace=False))
    rng.shuffle(pairs)
    return pairs


def adapt(rows, train, gold, models, directory):
    """Вариант SetFit. Одна эпоха косинусной регрессии, затем отдельная линейная голова."""
    import torch

    texts = [" ".join((p["title"], p.get("desired_product") or "", p["description"]))
             for p in (r["project"] for r in rows)]
    pairs = contrastive_pairs(train, gold)
    key = digest([texts, pairs, REVISIONS[TINY], SEED, LEARNING_RATE, PAIR_TOKENS, PAIR_BATCH])
    saved = directory / f"contrast-{key}.npz"
    if saved.exists():
        with np.load(saved) as data:
            return data["frozen"], data["adapted"]
    tokenizer, encoder = load(models, TINY)
    frozen = embeddings(texts, tokenizer, encoder, limit=PAIR_TOKENS)
    encoder.train()
    optimizer = torch.optim.AdamW(encoder.parameters(), lr=LEARNING_RATE, foreach=False)
    for start in range(0, len(pairs), PAIR_BATCH):
        a, b, targets = zip(*pairs[start:start + PAIR_BATCH])
        tokens = tokenizer([texts[i] for i in a + b], padding=True, truncation=True,
                           max_length=PAIR_TOKENS, return_tensors="pt")
        optimizer.zero_grad(set_to_none=True)
        left, right = embed_batch(encoder, tokens, True).chunk(2)
        loss = ((left.mul(right).sum(1) - torch.tensor(targets)) ** 2).mean()
        loss.backward()
        optimizer.step()
    adapted = embeddings(texts, tokenizer, encoder.eval(), limit=PAIR_TOKENS)
    np.savez(saved, frozen=frozen, adapted=adapted)
    return frozen, adapted


def profile_phrases():
    return [[info["description"], *info["positive_examples"], *info["negative_examples"]]
            for kind, code in CODES for info in (PROFILES[kind][code],)]


def similarities(texts, vectors):
    """Три оценки близости для каждого фрагмента и каждого класса."""
    x = np.stack([vectors[t] for t in texts])
    descriptions, positive, margins = [], [], []
    for (kind, code), phrases in zip(CODES, profile_phrases(), strict=True):
        split = 1 + len(PROFILES[kind][code]["positive_examples"])
        sims = x @ np.stack([vectors[s] for s in phrases]).T
        pos = sims[:, 1:split].max(axis=1)
        descriptions.append(sims[:, 0])
        positive.append(pos)
        margins.append(pos - sims[:, split:].max(axis=1))
    return {key: np.array(values).T for key, values in
            (("description", descriptions), ("positive", positive), ("margin", margins))}


def encode_fragments(rows, models, model, directory):
    texts = [t for row in rows for _, t in fragments(row["project"])]
    phrases = [s for group in profile_phrases() for s in group]
    vectors = cached_vectors(texts + phrases, models, model, directory)
    return similarities(texts, vectors)


def hypotheses(rows, margin):
    """Проверяем три лучших кандидата каждого типа по их собственным фрагментам."""
    start = 0
    for i, row in enumerate(rows):
        texts = [t for _, t in fragments(row["project"])]
        block = margin[start:start + len(texts)]
        start += len(texts)
        scores = block.max(axis=0)
        for group, indexes in GROUPS.items():
            for j in sorted(indexes, key=lambda x: -scores[x])[:VERIFY_COUNT]:
                _, code = CODES[j]
                label = PROFILES[group][code]["description"].lower()
                claim = f"Тема проекта — {label}." if group == "interests" else f"Задача студента — {label}."
                yield i, j, texts[block[:, j].argmax()], claim


def verify(rows, margin, models, directory):
    import torch

    pairs = list(hypotheses(rows, margin))
    path = directory / ("nli-" + digest([REVISIONS[NLI], pairs]) + ".npy")
    if path.exists():
        return np.load(path)
    tokenizer, encoder = load(models, NLI)
    scores = np.full((len(rows), len(CODES)), np.nan, dtype=float)
    ids = encoder.config.label2id
    with torch.inference_mode():
        for start in range(0, len(pairs), 6):
            batch = pairs[start:start + 6]
            a, b, premises, claims = zip(*batch)
            tokens = tokenizer(list(premises), list(claims), padding=True, truncation="only_first",
                               max_length=144, return_tensors="pt")
            probs = encoder(**tokens).logits.softmax(dim=1)
            scores[a, b] = (probs[:, ids["entailment"]] - probs[:, ids["contradiction"]]).numpy()
    np.save(path, scores)
    return scores
