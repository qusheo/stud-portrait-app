"""Сборка локального индекса из открытых лингвистических ресурсов без загрузки карточек."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path

from ruwordnet import RuWordNet

from studportrait_classifier.construction_grammar import _entries
from studportrait_classifier.language_index import INDEX_PATH
from studportrait_classifier import core
from studportrait_classifier.lexicon import ACTIVITY_PHRASES, CONCEPT_LEMMAS, CONCEPT_SYNSETS, OUTPUT_SYNONYMS, PRODUCT_PHRASES
from studportrait_classifier.russian import RussianResources


def output_names(wn, read):
    for group, (ids, *_) in OUTPUT_SYNONYMS.items():
        for synset_id in ids:
            for entry in wn.get_synset_by_id(synset_id).senses:
                words = entry.lemma.casefold().replace("ё", "е").split()
                if not all(word.isalpha() for word in words):
                    continue
                if len(words) == 1 and len(wn.get_synsets(words[0])) != 1:
                    continue
                yield [read(word).lemma for word in words], group, synset_id


def concept_index(path, read):
    wn = RuWordNet(str(path.resolve()))
    concepts = defaultdict(lambda: defaultdict(set))
    try:
        names = sorted(output_names(wn, read))
        for group, ids in CONCEPT_SYNSETS.items():
            for synset_id in ids:
                synset = wn.get_synset_by_id(synset_id)
                for entry in synset.senses:
                    term = entry.lemma.casefold().replace("ё", "е")
                    if term.isalpha():
                        concepts[term, synset.id[-1]][group].add(synset_id)
    finally:
        wn.session.close()
    return names, [[*key, {group: sorted(ids) for group, ids in groups.items()}]
                   for key, groups in sorted(concepts.items())]


def vocabulary(resources, concepts):
    terms = set(resources.seeds) | set(resources.synonyms) | {(w, pos) for w, pos, _ in concepts}
    for collection in (ACTIVITY_PHRASES, PRODUCT_PHRASES, CONCEPT_LEMMAS):
        for phrases in collection.values():
            for phrase in phrases:
                terms.update(resources.read(w.casefold()).key for w in core.TOKEN.findall(phrase))
    return terms


def projections(model, terms):
    """Нормировка запроса общая для всех значений, поэтому её можно сократить при сравнении."""
    names = model.tfidf.get_feature_names_out()
    idf = model.tfidf.idf_
    for key, indices in sorted(model.indices.items()):
        if key not in terms or len(indices) < 2:
            continue
        rows = model.lexical[indices]
        columns = sorted(set(rows.indices))
        weights = (rows[:, columns].toarray() * idf[columns]).T
        words = [names[i] for i in columns]
        vectors = model.vectors
        context = {}
        dense = model.dense[indices]
        for word, values in zip(words, weights):
            row = vectors.index.get(word)
            similarities = dense @ vectors.matrix[row] if row is not None else [0.] * len(indices)
            context[word] = [values.round(6).tolist(), [round(float(x), 6) for x in similarities]]
        yield [*key, [model.keys[i][1] for i in indices], context]


def build(directory, output):
    resources = RussianResources(directory, with_vectors=True)
    names, concepts = concept_index(directory / "ruwordnet-2021.db", resources.read)
    data = {
        "synonyms": [[*key, [[*pair, sorted(ids)] for pair, ids in sorted(families.items())]]
                     for key, families in sorted(resources.synonyms.items())],
        "concepts": concepts,
        "names": names,
        "constructions": sorted(_entries(directory / "constructicon.csv")),
        "senses": list(projections(resources.senses, vocabulary(resources, concepts))),
    }
    encoded = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    output.write_bytes(gzip.compress(encoded.encode("utf-8"), mtime=0))
    return {key: len(rows) for key, rows in data.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resources", required=True, type=Path)
    parser.add_argument("--output", default=INDEX_PATH, type=Path)
    args = parser.parse_args()
    print(build(args.resources, args.output))
